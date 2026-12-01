"""Map Infoblox grid objects onto the resolution chart.

Rows are inserted when their lookup key is missing. A later load does not
delete a server, view, zone, or address that this run did not see.
"""
from __future__ import annotations

import ipaddress
import logging
from dataclasses import dataclass

from models import (
    DnsServer,
    DnsView,
    IPAddress,
    IPType,
    ViewIPAddress,
    ViewNetwork,
    Zone,
    ZoneIPAddress,
    ZoneType,
)

_ZONE_FORMATS = {"FORWARD", "IPV4", "IPV6"}


@dataclass
class LoadStats:
    """Counts from one load.

    Attributes
    ----------
    servers : int
        Members stored as servers.
    views : int
        Views stored on those servers.
    zones : int
        Authoritative and forward zones stored on those views.
    skipped : int
        Objects and match entries that were not stored. Unassigned views
        are included.
    unassigned : int
        Views that no DNS-enabled member serves.
    """

    servers: int = 0
    views: int = 0
    zones: int = 0
    skipped: int = 0
    unassigned: int = 0

    def summary(self) -> str:
        """Return the operator summary line."""
        return (
            f"servers={self.servers} views={self.views} "
            f"zones={self.zones} skipped={self.skipped} "
            f"unassigned={self.unassigned}"
        )


class ChartMapper:
    """Write one grid read into a chart session.

    Parameters
    ----------
    session : sqlalchemy.orm.Session
        Chart session. The caller owns its lifetime.
    """

    def __init__(self, session):
        """Store the chart session.

        Parameters
        ----------
        session : sqlalchemy.orm.Session
            Open chart session. The caller closes it.
        """
        self.session = session
        self.stats = LoadStats()
        self.changed = False
        self._mutated = False
        self.server_ids: dict[str, int] = {}
        self.addresses: dict[str, list[str]] = {}
        self.hosts_for_view: dict[str, list[str]] = {}
        self.assigned_names: set[str] = set()
        self.seen_view_names: set[str] = set()
        self.view_ids: dict[tuple[str, str], int] = {}
        self.ns_groups: dict[str, dict[str, list[str]]] = {}
        self.member_forwarding: dict[str, tuple[list[str], bool]] = {}
        self._counted_servers: set[str] = set()
        self._counted_views: set[tuple[str, str]] = set()
        self._counted_zones: set[tuple[int, str, str]] = set()

    def load(self, client, proved: bool = False) -> LoadStats:
        """Read the grid and upsert chart rows.

        Parameters
        ----------
        client : WapiClient
            Opened reader. ``pages`` yields each collection.
        proved : bool
            When false, the opening read runs here before any write.

        Returns
        -------
        LoadStats
            Counts for this run.

        Raises
        ------
        WapiError
            A page failed after the opening read. Rows already committed
            remain.
        """
        if not proved:
            client.prove()
        self._consume(client, "member", self._store_member)
        self._consume(client, "member:dns", self._store_member_dns)
        self._consume(client, "view", self._store_view)
        self._finish_views()
        self._consume(client, "nsgroup", self._store_nsgroup)
        self._consume(client, "zone_auth", self._store_zone_auth)
        self._consume(client, "zone_forward", self._store_zone_forward)
        self.session.commit()
        return self.stats

    def _consume(self, client, object_name: str, store) -> None:
        """Store each page and commit it before the next page is requested."""
        for page in client.pages(object_name):
            for item in page:
                store(item)
            self._commit_page()

    def _commit_page(self) -> None:
        """Commit one page. A later failure keeps these rows."""
        self.session.commit()
        if self._mutated:
            self.changed = True
        self._mutated = False

    def _store_member(self, member: dict) -> None:
        """Upsert one member and its service addresses."""
        host = _text(member.get("host_name"))
        if not host:
            self.stats.skipped += 1
            logging.info("skipped member with an empty host name")
            return
        addresses = _member_addresses(member)
        server = (
            self.session.query(DnsServer).filter(DnsServer.name == host).first()
        )
        if server is None:
            server = DnsServer(name=host)
            self.session.add(server)
            self.session.flush()
            self._mutated = True
        self.server_ids[host] = server.id
        self._add_server_addresses(server.id, host, addresses)
        if host not in self._counted_servers:
            self._counted_servers.add(host)
            self.stats.servers += 1
        if _is_true(member.get("disable")):
            logging.info("importing disabled member %s", host)

    def _store_member_dns(self, row: dict) -> None:
        """Add DNS listener addresses and remember which views this member serves."""
        host = _text(row.get("host_name"))
        if not host or host not in self.server_ids:
            self.stats.skipped += 1
            logging.info("skipped member:dns without an imported member")
            return
        extra = []
        if _text(row.get("ipv4addr")):
            extra.append(_text(row.get("ipv4addr")))
        if _text(row.get("ipv6addr")):
            extra.append(_text(row.get("ipv6addr")))
        for item in _as_list(row.get("additional_ip_list")):
            if isinstance(item, str) and item.strip():
                extra.append(item.strip())
        self._add_server_addresses(self.server_ids[host], host, extra)
        if not _is_true(row.get("enable_dns")):
            return
        if _is_true(row.get("use_forwarders")):
            addresses = [
                _address_of(item) for item in _as_list(row.get("forwarders"))
            ]
            self.member_forwarding[host] = (
                _unique(addresses),
                _is_true(row.get("forward_only")),
            )
        for view_name in _as_list(row.get("views")):
            name = _text(view_name)
            if not name:
                continue
            self.assigned_names.add(name)
            hosts = self.hosts_for_view.setdefault(name, [])
            if host not in hosts:
                hosts.append(host)

    def _store_view(self, view: dict) -> None:
        """Upsert a view on each DNS member that lists it."""
        name = _text(view.get("name"))
        if not name:
            self.stats.skipped += 1
            logging.info("skipped view with an empty name")
            return
        self.seen_view_names.add(name)
        if _is_true(view.get("disable")):
            logging.info("importing disabled view %s", name)
        for host in self.hosts_for_view.get(name, []):
            self._upsert_view(host, name, view)

    def _finish_views(self) -> None:
        """Count views that no DNS member serves."""
        for name in sorted(self.seen_view_names):
            if name not in self.assigned_names:
                self.stats.unassigned += 1
                self.stats.skipped += 1
                logging.info("unassigned view %s", name)
        for name in sorted(self.assigned_names):
            if name not in self.seen_view_names:
                self.stats.skipped += 1
                logging.info(
                    "skipped view %s listed by a member but not returned",
                    name,
                )

    def _upsert_view(self, host: str, name: str, view: dict) -> None:
        """Insert a view row and its match lists when they are missing."""
        server_id = self.server_ids[host]
        row = (
            self.session.query(DnsView)
            .filter(DnsView.server_id == server_id, DnsView.name == name)
            .first()
        )
        if row is None:
            row = DnsView(name=name, server_id=server_id)
            self.session.add(row)
            self.session.flush()
            self._mutated = True
        self.view_ids[(host, name)] = row.id
        self._map_match(row.id, view.get("match_clients"), IPType.client)
        self._map_match(
            row.id, view.get("match_destinations"), IPType.destination
        )
        if _is_true(view.get("use_forwarders")):
            for item in _as_list(view.get("forwarders")):
                address = _address_of(item)
                if address:
                    self._ensure_view_ip(row.id, address, IPType.forwarder)
            self._set_forward_only(row, _is_true(view.get("forward_only")))
        elif host in self.member_forwarding:
            addresses, forward_all = self.member_forwarding[host]
            for address in addresses:
                self._ensure_view_ip(row.id, address, IPType.forwarder)
            self._set_forward_only(row, forward_all)
        else:
            self._set_forward_only(row, False)
        self._set_root_name_servers(row, _root_name_servers(view))
        key = (host, name)
        if key not in self._counted_views:
            self._counted_views.add(key)
            self.stats.views += 1

    def _set_forward_only(self, row: DnsView, enabled: bool) -> None:
        """Store whether this view forwards every query."""
        if bool(row.forward_only) == enabled:
            return
        row.forward_only = enabled
        self._mutated = True

    def _set_root_name_servers(self, row: DnsView, value: str | None) -> None:
        """Store this view's root name servers, or clear them."""
        if row.root_name_servers == value:
            return
        row.root_name_servers = value
        self._mutated = True

    def _store_nsgroup(self, group: dict) -> None:
        """Remember an authoritative name-server group's members."""
        name = _text(group.get("name"))
        if not name:
            self.stats.skipped += 1
            logging.info("skipped ns group with an empty name")
            return
        self.ns_groups[_fold(name)] = {
            "primary": _names(group.get("grid_primary")),
            "secondary": _names(group.get("grid_secondaries")),
            "external": _external_addresses(group.get("external_primaries")),
        }

    def _store_zone_auth(self, zone: dict) -> None:
        """Place an authoritative zone on primary and secondary members.

        A zone name-server group is resolved to that group's grid primary
        and grid secondary members. A primary member is stored as master.
        A secondary member is stored as slave.
        """
        fqdn = _text(zone.get("fqdn"))
        view_name = _text(zone.get("view"))
        if not fqdn or not view_name:
            self.stats.skipped += 1
            logging.info("skipped authoritative zone with missing name or view")
            return
        if _is_true(zone.get("disable")):
            logging.info("importing disabled zone %s", fqdn)
        zone_format = _zone_format(zone.get("zone_format"))
        hosts = self.hosts_for_view.get(view_name, [])
        if not hosts:
            self.stats.skipped += 1
            logging.info(
                "skipped authoritative zone %s because view %s was not imported",
                fqdn,
                view_name,
            )
            return
        primary_names, secondary_names, external = self._zone_roles(zone)
        primary = {_fold(name) for name in primary_names}
        secondary = {_fold(name) for name in secondary_names}
        placed = False
        for host in hosts:
            folded = _fold(host)
            if folded in primary:
                self._store_zone(
                    host,
                    view_name,
                    fqdn,
                    ZoneType.master,
                    zone_format,
                    list(self.addresses.get(host, [])),
                    IPType.master,
                )
                placed = True
            elif folded in secondary:
                masters: list[str] = []
                for primary_name in primary_names:
                    masters.extend(self._addresses_for_name(primary_name))
                masters.extend(external)
                self._store_zone(
                    host,
                    view_name,
                    fqdn,
                    ZoneType.slave,
                    zone_format,
                    _unique(masters),
                    IPType.master,
                )
                placed = True
        if not placed:
            self.stats.skipped += 1
            logging.info(
                "skipped authoritative zone %s with no primary or secondary",
                fqdn,
            )

    def _zone_roles(self, zone: dict) -> tuple[list[str], list[str], list[str]]:
        """Return primary names, secondary names, and external primary addresses.

        Names on the zone are combined with the members of its ``ns_group``.
        """
        primary_names = _names(zone.get("grid_primary"))
        secondary_names = _names(zone.get("grid_secondaries"))
        external = _external_addresses(zone.get("external_primaries"))
        group_name = _text(zone.get("ns_group"))
        if not group_name:
            return primary_names, secondary_names, external
        group = self.ns_groups.get(_fold(group_name))
        if group is None:
            logging.info(
                "ns group %s for zone %s was not imported",
                group_name,
                _text(zone.get("fqdn")),
            )
            return primary_names, secondary_names, external
        return (
            _unique(primary_names + group["primary"]),
            _unique(secondary_names + group["secondary"]),
            _unique(external + group["external"]),
        )

    def _store_zone_forward(self, zone: dict) -> None:
        """Place a forward zone on the members that forward it."""
        fqdn = _text(zone.get("fqdn"))
        view_name = _text(zone.get("view"))
        if not fqdn or not view_name:
            self.stats.skipped += 1
            logging.info("skipped forward zone with missing name or view")
            return
        if _is_true(zone.get("disable")):
            logging.info("importing disabled forward zone %s", fqdn)
        hosts = self._forward_hosts(zone, view_name)
        if not hosts:
            self.stats.skipped += 1
            logging.info(
                "skipped forward zone %s because view %s was not imported",
                fqdn,
                view_name,
            )
            return
        forwarders = _unique(_external_addresses(zone.get("forward_to")))
        zone_format = _zone_format(zone.get("zone_format"))
        for host in hosts:
            self._store_zone(
                host,
                view_name,
                fqdn,
                ZoneType.forward,
                zone_format,
                forwarders,
                IPType.forwarder,
            )

    def _forward_hosts(self, zone: dict, view_name: str) -> list[str]:
        """Return members that both serve the view and forward the zone."""
        serving = self.hosts_for_view.get(view_name, [])
        named = _names(zone.get("forwarding_servers"))
        if not named:
            return list(serving)
        wanted = {_fold(name) for name in named}
        return [host for host in serving if _fold(host) in wanted]

    def _store_zone(
        self,
        host: str,
        view_name: str,
        fqdn: str,
        zone_type: ZoneType,
        zone_format: str | None,
        addresses: list[str],
        ip_type: IPType,
    ) -> None:
        """Upsert one zone and add any addresses that are not stored yet."""
        view_id = self.view_ids.get((host, view_name))
        if view_id is None:
            self.stats.skipped += 1
            return
        row = (
            self.session.query(Zone)
            .filter(
                Zone.dns_view_id == view_id,
                Zone.zone_type == zone_type.value,
                Zone.name == fqdn,
            )
            .first()
        )
        if row is None:
            row = Zone(
                dns_view_id=view_id,
                zone_type=zone_type.value,
                name=fqdn,
                zone_format=zone_format,
            )
            self.session.add(row)
            self.session.flush()
            self._mutated = True
        elif zone_format and row.zone_format != zone_format:
            row.zone_format = zone_format
            self._mutated = True
        for address in addresses:
            self._ensure_zone_ip(row.id, address, ip_type)
        key = (view_id, zone_type.value, fqdn)
        if key not in self._counted_zones:
            self._counted_zones.add(key)
            self.stats.zones += 1

    def _add_server_addresses(
        self, server_id: int, host: str, addresses: list[str]
    ) -> None:
        """Insert service addresses that this server does not already have."""
        known = self.addresses.setdefault(host, [])
        for address in _unique(addresses):
            if not address or address in known:
                continue
            existing = (
                self.session.query(IPAddress)
                .filter(
                    IPAddress.server_id == server_id,
                    IPAddress.address == address,
                )
                .first()
            )
            if existing is None:
                self.session.add(
                    IPAddress(
                        address=address,
                        address_int=_address_int(address),
                        server_id=server_id,
                    )
                )
                self._mutated = True
            known.append(address)

    def _addresses_for_name(self, host_name: str) -> list[str]:
        """Return service addresses collected for a member host name."""
        folded = _fold(host_name)
        for host, addresses in self.addresses.items():
            if _fold(host) == folded:
                return list(addresses)
        return []

    def _map_match(self, view_id: int, entries, address_type: IPType) -> None:
        """Store allow match entries. Other permissions are counted and skipped."""
        for entry in _as_list(entries):
            if isinstance(entry, dict):
                permission = _text(entry.get("permission")) or ""
                address = _address_of(entry)
            else:
                permission = "allow"
                address = _text(entry)
            if permission.casefold() != "allow":
                self.stats.skipped += 1
                continue
            if not address:
                self.stats.skipped += 1
                continue
            if "/" in address:
                bounds = _network_bounds(address)
                if bounds is None:
                    self.stats.skipped += 1
                    logging.info("skipped unparsable network on view %s", view_id)
                    continue
                start, end = bounds
                self._ensure_view_network(
                    view_id, address, address_type, start, end
                )
            else:
                self._ensure_view_ip(view_id, address, address_type)

    def _ensure_view_ip(
        self, view_id: int, address: str, address_type: IPType
    ) -> None:
        """Insert a view address when that address and role are missing."""
        found = (
            self.session.query(ViewIPAddress)
            .filter(
                ViewIPAddress.view_id == view_id,
                ViewIPAddress.address_type == address_type,
                ViewIPAddress.address == address,
            )
            .first()
        )
        if found is None:
            self.session.add(
                ViewIPAddress(
                    view_id=view_id,
                    address_type=address_type,
                    address=address,
                )
            )
            self._mutated = True

    def _ensure_view_network(
        self,
        view_id: int,
        address: str,
        address_type: IPType,
        network_start: int,
        network_end: int,
    ) -> None:
        """Insert a view network when that network and role are missing."""
        found = (
            self.session.query(ViewNetwork)
            .filter(
                ViewNetwork.view_id == view_id,
                ViewNetwork.address_type == address_type,
                ViewNetwork.address == address,
            )
            .first()
        )
        if found is None:
            self.session.add(
                ViewNetwork(
                    view_id=view_id,
                    address_type=address_type,
                    address=address,
                    network_start=network_start,
                    network_end=network_end,
                )
            )
            self._mutated = True

    def _ensure_zone_ip(
        self, zone_id: int, address: str, ip_type: IPType
    ) -> None:
        """Insert a zone address when that address is missing.

        An address already stored for the zone keeps its current type.
        """
        found = (
            self.session.query(ZoneIPAddress)
            .filter(
                ZoneIPAddress.zone_id == zone_id,
                ZoneIPAddress.address == address,
            )
            .first()
        )
        if found is None:
            self.session.add(
                ZoneIPAddress(address=address, zone_id=zone_id, type=ip_type)
            )
            self._mutated = True


def _member_addresses(member: dict) -> list[str]:
    """Collect VIP, enabled IPv6 VIP, and additional interface addresses."""
    addresses = []
    vip = member.get("vip_setting") or {}
    if isinstance(vip, dict) and _text(vip.get("address")):
        addresses.append(_text(vip.get("address")))
    ipv6 = member.get("ipv6_setting") or {}
    if (
        isinstance(ipv6, dict)
        and _is_true(ipv6.get("enabled"))
        and _text(ipv6.get("virtual_ip"))
    ):
        addresses.append(_text(ipv6.get("virtual_ip")))
    for entry in _as_list(member.get("additional_ip_list")):
        if isinstance(entry, str) and entry.strip():
            addresses.append(entry.strip())
            continue
        if not isinstance(entry, dict):
            continue
        v4 = entry.get("ipv4_network_setting") or {}
        if isinstance(v4, dict) and _text(v4.get("address")):
            addresses.append(_text(v4.get("address")))
        v6 = entry.get("ipv6_network_setting") or {}
        if (
            isinstance(v6, dict)
            and _is_true(v6.get("enabled"))
            and _text(v6.get("virtual_ip"))
        ):
            addresses.append(_text(v6.get("virtual_ip")))
    return addresses


def _zone_format(value) -> str | None:
    """Return a known zone format, or None when the grid value is unusable."""
    text = _text(value)
    if not text:
        return None
    normalized = text.upper()
    if normalized not in _ZONE_FORMATS:
        logging.warning("ignored unknown zone_format %s", normalized)
        return None
    return normalized


def _network_bounds(cidr: str) -> tuple[int, int] | None:
    """Return integer bounds for an IPv4 network.

    IPv6 networks are accepted and stored with bounds of 0, matching the
    chart rule that IPv6 integers are not the address itself.
    """
    try:
        network = ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return None
    if network.version != 4:
        return 0, 0
    return int(network.network_address), int(network.broadcast_address)


def _address_int(address: str) -> int:
    """Return the IPv4 integer, or 0 for IPv6 and unparsable text."""
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return 0
    if parsed.version == 4:
        return int(parsed)
    return 0


def _external_addresses(items) -> list[str]:
    """Return addresses from forward-to or external-primary entries.

    TSIG fields on those entries are ignored.
    """
    found = []
    for item in _as_list(items):
        address = _address_of(item)
        if address:
            found.append(address)
    return found


def _address_of(item) -> str:
    """Return the address string of a scalar or an object."""
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        return _text(item.get("address"))
    return ""


def _names(items) -> list[str]:
    """Return host names from a list of strings or ``name`` objects."""
    found = []
    for item in _as_list(items):
        if isinstance(item, str):
            text = item.strip()
        elif isinstance(item, dict):
            text = _text(item.get("name"))
        else:
            text = ""
        if text:
            found.append(text)
    return found


def _as_list(value) -> list:
    """Return a list, treating one object as a single-item list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _unique(values: list[str]) -> list[str]:
    """Drop empty and repeated addresses, keeping the first occurrence."""
    seen = set()
    result = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _text(value) -> str:
    """Return stripped text, or an empty string."""
    if value is None:
        return ""
    return str(value).strip()


def _fold(value: str) -> str:
    """Compare host names without case differences."""
    return value.casefold()


def _root_name_servers(view: dict) -> str | None:
    """Return the view root name server setting, or None when unset.

    The view must set ``use_root_name_server``. ``INTERNET`` means the
    Internet root servers. A custom list is ``name address`` pairs joined
    by ``", "``. TSIG material is dropped.
    """
    if not _is_true(view.get("use_root_name_server")):
        return None
    kind = _text(view.get("root_name_server_type")).upper()
    if kind == "INTERNET":
        return "INTERNET"
    servers = []
    for item in _as_list(view.get("custom_root_name_servers")):
        label = _root_server_label(item)
        if label and label not in servers:
            servers.append(label)
    if servers:
        return ", ".join(servers)
    if kind == "CUSTOM":
        return None
    return "INTERNET"


def _root_server_label(item) -> str:
    """Return ``name address`` for one custom root name server."""
    if isinstance(item, str):
        return item.strip()
    if not isinstance(item, dict):
        return ""
    name = _text(item.get("name"))
    address = _text(item.get("address"))
    if name and address:
        return f"{name} {address}"
    return name or address


def _is_true(value) -> bool:
    """Return whether a WAPI flag is enabled."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return False
