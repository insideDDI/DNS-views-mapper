"""Map DNS service endpoints relationships to graph."""
import argparse
import glob
import ipaddress
import json
import logging
import os
import pathlib
import string
import sys
from typing import Any

import fqdn
from insights.contrib.ipaddress import IPv4Interface, IPv6Interface
from insights.parsers.ip import IpAddr, Route
from insights.tests import context_wrap
from pydantic import BaseModel
from sqlalchemy.orm import Query
from reports.excel_wrapper import ExcelWrapper

import logger
from models import (
    DnsServer,
    IPAddress,
    ViewIPAddress,
    ViewNetwork,
    DnsView,
    ZoneType,
    Zone,
    session,
    IPType,
    ZoneIPAddress,
)

logger.configure()


class Acl(BaseModel):
    """DNS view ACL mapping."""

    name: str
    network: list[ipaddress.IPv4Network]


class ViewIP(BaseModel):
    """DNS View IP Address mapping."""

    destination: list[ipaddress.IPv4Address] = []
    client: list[ipaddress.IPv4Address] = []
    destination_net: list[ipaddress.IPv4Network] = []
    client_net: list[ipaddress.IPv4Network] = []


class ConfigLoader:
    """Class LoadConfig to load configuration into database."""

    acls: dict[str, Acl]
    hostname: fqdn.FQDN

    def __init__(
        self,
        server_ip: list[ipaddress.IPv4Address],
        server_name: str,
        json_config: str,
    ):
        """Load configuration from file for specified servers."""
        self.server_ip = server_ip
        self.json = json_config
        self.server_name = server_name
        # Attempt to load data from source
        self.data = json.loads(self.json)

    @classmethod
    def from_config_dir(cls, directory: str):
        ipv4: list[ipaddress.IPv4Address] = []
        ipv6: list[ipaddress.IPv6Address] = []
        bind_data: str = ""
        path = pathlib.Path(directory)
        if path.exists():
            _ip_raw_json = pathlib.Path(path, "ipconfig.json").read_text()
            _ip_raw_text = pathlib.Path(path, "ipaddr.txt").read_text()
            _hostname_raw = pathlib.Path(path, "hostname.txt").read_text()
            _config_raw = pathlib.Path(
                path, "config_dump.txt-named.json"
            ).read_text()
            _iproute_raw_txt = pathlib.Path(path, "iproute.txt").read_text()
            _iproute_raw_json = pathlib.Path(path, "iproute.json").read_text()
        else:
            raise ValueError(f"Directory not found: {directory}")

        server_ip_addresses = cls.ip_addresses_txt(_ip_raw_text)
        hostname = cls.load_hostname(_hostname_raw)

        return cls(server_ip_addresses, hostname, _config_raw)

    @staticmethod
    def ip_addresses_txt(addr_txt: str) -> list[IPv4Interface, IPv6Interface]:
        ipaddr = IpAddr(context_wrap(addr_txt))
        addresses: list[IPv4Interface, IPv6Interface] = []
        for interface in ipaddr.data.values():
            for address in interface.addresses:
                if address.is_loopback:
                    logging.info(f"Discarding loopback: {address}")
                else:
                    addresses.append(ipaddress.ip_address(address.ip))
        return addresses

    @staticmethod
    def load_hostname(host_str: str) -> str:
        """Extract hostname

        Parameters
        ----------
        host_str: Result of hostname -A command

        Returns
        -------
        Single hostname string, preference of FQDN
        """
        hostnames: list[fqdn.FQDN] = []
        hostnames_short: list[fqdn.FQDN] = []
        for host in host_str.split(" "):
            hostname_fqdn = fqdn.FQDN(host)
            if hostname_fqdn.is_valid and hostname_fqdn not in hostnames:
                hostnames.append(hostname_fqdn)
            elif not hostname_fqdn.is_valid and host not in hostnames_short:
                # Check for alnum only hosts
                alnum: bool = True
                for char in host:
                    if char not in string.ascii_letters + string.digits:
                        alnum = False
                        break
                if alnum:
                    hostnames_short.append(host)
        if len(hostnames) > 1:
            logging.error("Too many hostnames")
            return hostnames[0].relative
        elif len(hostnames) == 1:
            return hostnames[0].relative
        elif len(hostnames) == 0 and len(hostnames_short) > 0:
            return hostnames_short[0]
        else:
            raise ValueError(f"Error processing hostnames: {host_str}")

    @staticmethod
    def load_routes(ip_route: str):
        data = context_wrap(ip_route)
        iproute = Route(data)
        return iproute

    def map_view_acl(self, acls: list[dict[str, Any]]) -> dict[str, Acl]:
        """Convert ACL dictionary to object representation.

        Parameters
        ----------
        acls: DNS View ACLs returned in bind 9 parser format

        Returns
        -------
        ACL definitions
        """
        results: dict[str, Acl] = {}
        if acls is not None:
            for acl in acls:
                rec = Acl(name=acl["acl_name"], network=[])
                for addr in acl["aml_series"][0]["aml"]:
                    if addr.get("ip4_addr"):
                        addr_str = f"{addr['ip4_addr']}/{addr['prefix']}"
                    rec.network.append(ipaddress.IPv4Network(addr_str))
                results[rec.name] = rec
        self.acls = results

    def view_ip_dict_to_mapping(self, view: dict[str, Any]) -> ViewIP:
        """Map DNS View IP Addresses lists to object representation.

        Parameters
        ----------
        view: DNS View dictionary from bind9 parser

        Returns
        -------
        DNS View IP Mappings with ACLs resolved
        """
        view_ip_mapping = ViewIP()
        # Get view IP Addresses
        if view.get("match_destinations") is not None:
            ips_values = view["match_destinations"]["aml"]
        else:
            ips_values = []

        for apl in ips_values:
            if "ip4_addr" in apl.keys():
                # By IP Addresses
                view_ip_mapping.destination.append(
                    ipaddress.IPv4Address(apl["ip4_addr"])
                )
            elif "acl_name" in apl.keys():
                # By ACLs - get ACL by name
                acl = self.acls.get(apl["acl_name"])
                view_ip_mapping.destination_net += acl.network
        return view_ip_mapping

    def view_add_or_update(self, view):
        """Add view to database if it does not exists.

        Parameters
        ----------
        view: bind9-parser DNS view

        Returns
        -------
        DNS View ID from database
        """
        view_name = view["view_name"].strip('"')
        # Check if the view exists in database
        query = Query(DnsView, session=session).filter(
            (DnsView.server_id == self.server_db.id)
            & (DnsView.name == view_name)
        )
        view_db = query.one_or_none()
        if not view_db:
            view_db = DnsView(name=view_name, server_id=self.server_db.id)
            session.add(view_db)
            session.commit()
            logging.info(f"Added DNS View: {view_db}")
        else:
            logging.debug(f"Found DNS Vew: {view_db}")

        view_id = view_db.id
        return view_id

    def view_map_ip_addresses(self, view_id: int, view_ip: ViewIP):
        """Map DNS view IP Addresses from address lists and ACLs."""
        # Destination IPs
        for ipv4 in view_ip.destination:
            # Check if IP Exists in database:
            query = Query(ViewIPAddress, session=session).filter(
                ViewIPAddress.view_id == view_id,
                ViewIPAddress.address_type == IPType.destination,
                ViewIPAddress.address == str(ipv4),
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewIPAddress(
                    view_id=view_id,
                    address_type=IPType.destination,
                    address=str(ipv4),
                )
                logging.info(f"Adding destination IP: {view_ip_db}")
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

        # Client IP s
        for ipv4 in view_ip.client:
            # Check if IP Exists in database:
            query = Query(ViewIPAddress, session=session).filter(
                ViewIPAddress.view_id == view_id,
                ViewIPAddress.address_type == IPType.client,
                ViewIPAddress.address == str(ipv4),
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewIPAddress(
                    view_id=view_id,
                    address_type=IPType.client,
                    address=str(ipv4),
                )
                logging.info(f"Adding client IP: {view_ip_db}")
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

        # Destination networks
        for ipv4 in view_ip.destination_net:
            # Check if IP Exists in database:
            query = Query(ViewNetwork, session=session).filter(
                ViewNetwork.view_id == view_id,
                ViewNetwork.address_type == IPType.destination,
                ViewNetwork.address == str(ipv4),
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewNetwork(
                    view_id=view_id,
                    address_type=IPType.destination,
                    address=str(ipv4),
                    network_start=int(ipv4.network_address),
                    network_end=int(ipv4.broadcast_address),
                )
                logging.info(f"Adding destination Network: {view_ip_db}")
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

        # Client networks
        for ipv4 in view_ip.client_net:
            # Check if IP Exists in database:
            query = Query(ViewNetwork, session=session).filter(
                ViewNetwork.view_id == view_id,
                ViewNetwork.address_type == IPType.client,
                ViewNetwork.address == str(ipv4),
            )
            ip_db = query.one_or_none()
            if not ip_db:
                view_ip_db = ViewNetwork(
                    view_id=view_id,
                    address_type=IPType.client,
                    address=str(ipv4),
                    network_start=int(ipv4.network_address),
                    network_end=int(ipv4.broadcast_address),
                )
                logging.info(f"Adding client Network: {view_ip_db}")
                session.add(view_ip_db)
                session.commit()
                ip_db = view_ip_db
            logging.debug(ip_db)

    def process(self):
        """Orchestrate data processing."""
        config = self.data

        self.server_db = self.create_or_update_server(
            self.server_ip, self.server_name
        )
        self.map_view_acl(config.get("acl"))

        # If DNS view does not exist, create "default" virtual DNS view
        if "views" not in config.keys():
            config["views"] = [
                {"zones": config["zones"], "view_name": "default_dns_view"}
            ]

        for view in config["views"]:
            logging.debug(f'Processing DNS View: {view["view_name"]}')
            view_ip = self.view_ip_dict_to_mapping(view)
            logging.debug(f"Destination ips: {view_ip}")
            view_id = self.view_add_or_update(view)

            # Map IP Addresses to DNS View in database
            self.view_map_ip_addresses(view_id, view_ip)

            # Process DNS zones per view
            view_zones = view["zones"]
            for zone in view_zones:
                zone_name = zone["zone_name"]
                zone_type_str = zone["type"]
                try:
                    zone_type = getattr(ZoneType, zone_type_str)
                except Exception as e:
                    msg = (
                        f"Undefined zone type: {zone_type_str} returned "
                        f"error {e}"
                        f", zone data: {zone}"
                    )
                    logging.error(msg)
                    raise ValueError(msg)

                # Create zone if it does not exist
                zone_db = self.create_or_update_zone(
                    zone_name, zone_type, view_id
                )
                self.update_zone_ip_addresses(zone_db.id, zone_type, zone)

    def update_zone_ip_addresses(
        self, zone_id: int, zone_type: ZoneType, zone_data: dict[str, Any]
    ):
        """

        Parameters
        ----------
        zone_id: DNS Zone Database id
        zone_type: DNS Zone type
        zone_data: bind9 parser zone data
        """
        # Each zone contains information on servers
        # Create missing servers and IPs based on zone
        # parsing results
        if zone_type == ZoneType.forward:
            # Get forwarders
            forwarders = zone_data["forwarders"]
            if isinstance(forwarders, dict):
                forwarders_ips = forwarders["forwarder"]
            else:
                forwarders_ips = []
            for f_ip in forwarders_ips:
                # Create servers if they don't exists
                self.update_zone_servers(zone_id, f_ip["ip_addr"])
        elif zone_type == ZoneType.master:
            for master_ip in self.server_ip:
                self.update_zone_servers(
                    zone_id, str(master_ip), IPType.master
                )
        elif zone_type == ZoneType.slave:
            masters = zone_data["primaries"]["remote_servers"]
            if masters:
                for master_ip in masters:
                    self.update_zone_servers(
                        zone_id,
                        master_ip["remote_server"]["ip4_addr"],
                        IPType.master,
                    )
        elif zone_type == ZoneType.hint:
            pass
        else:
            raise ValueError(f"Unsupported DNS zone type {zone_type}")

    def create_or_update_server(
        self,
        server_ip: list[ipaddress.IPv4Address | ipaddress.IPv6Address],
        name: str,
    ):
        """Create or update server in database."""
        # Search for server by IP
        server_db = (
            Query(DnsServer, session=session)
            .filter(DnsServer.name == name)
            .first()
        )
        logging.info(f"Server in db: {server_db}")

        if not server_db:
            server = DnsServer(
                name=name,
                ip_addresses=[
                    IPAddress(
                        address=str(v),
                        address_int=int(v) if v.version == 4 else 0,
                    )
                    for v in server_ip
                ],
            )

            session.add(server)
            session.commit()
            logging.info(f"Added {server} to db")
            server_db = (
                Query(DnsServer, session=session)
                .filter(DnsServer.name == name)
                .first()
            )
            logging.info(server_db)
        return server_db

    def create_or_update_zone(
        self, name: str, zone_type: ZoneType, dns_view_id: int
    ):
        """Create or update zone."""
        query = Query(Zone, session=session).filter(
            (Zone.dns_view_id == dns_view_id)
            & (Zone.zone_type == zone_type.value)
            & (Zone.name == name)
        )
        zone_db = query.one_or_none()
        if not zone_db:
            zone = Zone(
                dns_view_id=dns_view_id, zone_type=zone_type.value, name=name
            )
            session.add(zone)
            session.commit()
            zone_db = zone
        logging.info(f"Zone: {zone_db}")
        return zone_db

    def update_zone_servers(
        self, zone_id: int, server_ip: str, ip_type=IPType.forwarder
    ):
        """For given zone_id, add forwarder IPs."""
        # zone_db = Query(Zone, session=session).get(zone_id)
        f_ip_db = (
            Query(ZoneIPAddress, session=session)
            .filter(
                (ZoneIPAddress.zone_id == zone_id)
                & (ZoneIPAddress.address == server_ip)
            )
            .one_or_none()
        )
        if not f_ip_db:
            f_ip = ZoneIPAddress(
                address=server_ip, zone_id=zone_id, type=ip_type
            )
            session.add(f_ip)
            session.commit()
            f_ip_db = f_ip
            logging.info(f"Added forwarder IP: {f_ip_db}")
        else:
            logging.info(f"Found forwarder IP: {f_ip_db}")
        return f_ip_db


class MSConfigLoader:
    def __init__(
        self,
        server_ip: list[ipaddress.IPv4Address],
        server_name: str,
        json_config: dict[str, Any],
    ):
        """Load configuration from file for specified servers."""
        self.server_ip = server_ip
        self.server_name = server_name
        # Attempt to load data from source
        self.data = json_config
        self.view_forwarder_ip: ipaddress.IPv4Address = []

    @classmethod
    def from_config_dir(cls, directory: str):
        ipv4: list[ipaddress.IPv4Address] = []
        ipv6: list[ipaddress.IPv6Address] = []
        bind_data: str = ""
        path = pathlib.Path(directory)
        if path.exists():
            encoding = "utf-16 LE"
            _ip_raw_json = pathlib.Path(
                path, "Get-NetIPAddress.json"
            ).read_text(encoding=encoding)

            _hostname_raw = pathlib.Path(path, "hostname.json").read_text(
                encoding="utf-16"
            )
            _config_forwarders = pathlib.Path(
                path, "Get-DnsServerForwarder.json"
            ).read_text(encoding=encoding)
            _config_zones = pathlib.Path(
                path, "Get-DnsServerZone.json"
            ).read_text(encoding=encoding)
            _config_dns = pathlib.Path(path, "Get-DnsServer.json").read_text(
                encoding=encoding
            )
            config: dict[str, Any] = dict(
                forwarders=json.loads(_config_forwarders.encode("utf-8")),
                zones=json.loads(_config_zones.encode("utf-8")),
                dnsconfig=json.loads(_config_dns.encode("utf-8")),
            )
        else:
            raise ValueError(f"Directory not found: {directory}")

        server_ip_addresses = cls.ip_addresses_txt(_ip_raw_json)
        hostname = cls.load_hostname(_hostname_raw)

        return cls(server_ip_addresses, hostname, config)

    @staticmethod
    def ip_addresses_txt(ip_raw_text) -> list[ipaddress.IPv4Address]:
        data = json.loads(ip_raw_text.encode("utf-8"))
        addresses: ipaddress.IPv4Address = []
        for apl in data:
            ip = apl.get("IPv4Address")
            if ip:
                addresses.append(ipaddress.IPv4Address(ip))
        return addresses

    def process(self):
        self.server_db = self.create_or_update_server()
        self.dns_view_db = self.create_or_update_view()
        self.map_view_forwarders()
        self.map_authoritative_zones()

    def map_view_forwarders(self):
        try:
            forwarders = self.data["forwarders"]["IPAddress"].get("value")
        except AttributeError:
            forwarders = []
            data = self.data["forwarders"]["IPAddress"]
            logging.error(f"No forwarders found: {data}")
        if forwarders:
            fwd_int: int  # Integer - Windows IP Addr representation
            for fwd_int in forwarders:
                try:
                    fwd_ip_reverse = ipaddress.ip_address(fwd_int["Address"])
                    ip_str = fwd_ip_reverse.reverse_pointer.strip(
                        ".in-addr.arpa"
                    )
                    ip_addr = ipaddress.IPv4Address(ip_str)
                    self.view_forwarder_ip.append(ip_addr)
                except ValueError as e:
                    logging.error(f"Error processing forwarder: {e}")

        for forwarder in self.view_forwarder_ip:
            query = Query(ViewIPAddress, session=session).filter(
                (ViewIPAddress.view_id == self.dns_view_db.id)
                & (ViewIPAddress.address_type == IPType.forwarder)
                & (ViewIPAddress.address == str(forwarder))
            )
            z = query.one_or_none()
            if z is None:
                z = ViewIPAddress(
                    address=str(forwarder),
                    address_type=IPType.forwarder,
                    view_id=self.dns_view_db.id,
                )
                session.add(z)
                session.commit()
            logging.info(z)

    def create_or_update_zone(
        self, name: str, zone_type: ZoneType, dns_view_id: int
    ):
        """Create or update zone."""
        query = Query(Zone, session=session).filter(
            (Zone.dns_view_id == dns_view_id)
            & (Zone.zone_type == zone_type.value)
            & (Zone.name == name)
        )
        zone_db = query.one_or_none()
        if not zone_db:
            zone = Zone(
                dns_view_id=dns_view_id, zone_type=zone_type.value, name=name
            )
            session.add(zone)
            session.commit()
            zone_db = zone
        logging.info(f"Zone: {zone_db}")
        return zone_db

    def update_zone_ip_addresses(
        self,
        zone_id: int,
        zone_type: ZoneType,
        zone_ips: list[str],
    ):
        """

        Parameters
        ----------
        zone_id: DNS Zone Database id
        zone_type: DNS Zone type
        zone_ips: list of IP addresses
        """
        # Each zone contains information on servers
        # Create missing servers and IPs based on zone
        # parsing results
        if zone_type == ZoneType.forward:
            # Get forwarders
            for f_ip in zone_ips:
                # Create servers if they don't exists
                self.update_zone_servers(zone_id, f_ip)
        elif zone_type == ZoneType.master:
            for master_ip in self.server_ip:
                self.update_zone_servers(
                    zone_id, str(master_ip), IPType.master
                )
        elif zone_type == ZoneType.slave:
            masters = zone_ips
            if masters:
                for master_ip in masters:
                    self.update_zone_servers(
                        zone_id,
                        master_ip,
                        IPType.master,
                    )
        elif zone_type == ZoneType.hint:
            pass
        else:
            raise ValueError(f"Unsupported DNS zone type {zone_type}")

    def update_zone_servers(
        self, zone_id: int, server_ip: str, ip_type=IPType.forwarder
    ):
        """For given zone_id, add forwarder IPs."""
        # zone_db = Query(Zone, session=session).get(zone_id)
        f_ip_db = (
            Query(ZoneIPAddress, session=session)
            .filter(
                (ZoneIPAddress.zone_id == zone_id)
                & (ZoneIPAddress.address == server_ip)
            )
            .one_or_none()
        )
        if not f_ip_db:
            f_ip = ZoneIPAddress(
                address=server_ip, zone_id=zone_id, type=ip_type
            )
            session.add(f_ip)
            session.commit()
            f_ip_db = f_ip
            logging.info(f"Added forwarder IP: {f_ip_db}")
        else:
            logging.info(f"Found forwarder IP: {f_ip_db}")
        return f_ip_db

    def map_authoritative_zones(self):
        """Map authoritative zones."""
        for zone in self.data["zones"]:
            if zone["ZoneType"] == "Primary":
                # Primary zone
                zone_type = ZoneType.master
                zone_ips = []
            elif zone["ZoneType"] == "Secondary":
                # Secondary zone
                zone_type = ZoneType.slave
                zone_ips = []
            elif zone["ZoneType"] == "Stub":
                # Stub zone

                zone_type = ZoneType.forward
                zone_ips = []
            elif zone["ZoneType"] == "Forwarder":
                # Forwarder zone
                zone_type = ZoneType.forward
                if "value" in zone["MasterServers"].keys():
                    zone_ips = zone["MasterServers"]["value"]
                elif "IPAddressToString" in zone["MasterServers"].keys():
                    zone_ips = [zone["MasterServers"]["IPAddressToString"]]
                else:
                    zone_ips = []
            else:
                raise ValueError(f"Unsupported zone type: {zone['ZoneType']}")
            zone_name = zone["ZoneName"]

            # Create zone if it does not exist
            zone_db = self.create_or_update_zone(
                zone_name, zone_type, self.dns_view_db.id
            )
            self.update_zone_ip_addresses(
                zone_db.id,
                zone_type,
                zone_ips,
            )

    def create_or_update_server(self):
        """Create or update server in database."""
        # Search for server by hostname
        server_db = (
            Query(DnsServer, session=session)
            .filter(DnsServer.name == self.server_name)
            .first()
        )

        logging.info(f"Server in db: {server_db}")

        if not server_db:
            server = DnsServer(
                name=self.server_name,
                ip_addresses=[
                    IPAddress(
                        address=str(v),
                        address_int=int(v) if v.version == 4 else 0,
                    )
                    for v in self.server_ip
                ],
            )

            session.add(server)
            session.commit()
            logging.info(f"Added {server} to db")
            server_db = (
                Query(DnsServer, session=session)
                .filter(DnsServer.name == self.server_name)
                .first()
            )
            logging.info(server_db)
        return server_db

    def create_or_update_view(self):
        view_name = "default_dns_view"
        """Add view to database if it does not exists.

        Returns
        -------
        DNS View ID from database
        """
        # Check if the view exists in database
        query = Query(DnsView, session=session).filter(
            (DnsView.server_id == self.server_db.id)
            & (DnsView.name == view_name)
        )
        view_db = query.one_or_none()
        if not view_db:
            view_db = DnsView(name=view_name, server_id=self.server_db.id)
            session.add(view_db)
            session.commit()
            logging.info(f"Added DNS View: {view_db}")
        else:
            logging.debug(f"Found DNS Vew: {view_db}")

        return view_db

    @staticmethod
    def load_hostname(hostname_txt: str) -> str:
        return hostname_txt.strip().strip('"')


def build_parser() -> argparse.ArgumentParser:
    """Build the mapper command line parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser for bind, ms, and infoblox loads.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("-directory", help="Config directory")
    parser.add_argument(
        "--server_type",
        choices=["ms", "bind", "infoblox"],
        default="bind",
    )
    parser.add_argument(
        "--config",
        default="infoblox.local.yaml",
        help="Infoblox connection file",
    )
    return parser


def run_directory_load(args: argparse.Namespace) -> int:
    """Load BIND or Windows dumps from a directory.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed arguments with ``server_type`` and ``directory``.

    Returns
    -------
    int
        Zero after the directories have been processed.
    """
    # files_list = glob.glob(os.path.join(directory_path, '*.json'))
    # config = ConfigLoader(args.server_ip, args.server_name, args.file)
    # The configuration directory contains multiple dumps - iterate over them
    parent_dir_path = pathlib.Path(args.directory)
    if args.server_type == "ms":
        directories = [
            d
            for d in parent_dir_path.iterdir()
            if d.is_dir() and d.name.startswith("dns-config-export")
        ]
    elif args.server_type == "bind":
        directories = glob.glob(os.path.join(args.directory, "config_dump_*"))
    else:
        directories = []
    for directory in directories:
        logging.info(f"Processing directory: {directory}")
        # skip non-directoreis
        if not pathlib.Path(directory).is_dir():
            continue

        if args.server_type == "bind":
            dpath = pathlib.Path(directory)
            cnf = ConfigLoader.from_config_dir(dpath)
        elif args.server_type == "ms":
            dpath = pathlib.Path(directory) / "dns-config-export"
            cnf = MSConfigLoader.from_config_dir(dpath)
        cnf.process()

    logging.error("completed")
    return 0


def run_infoblox(config_path: str) -> int:
    """Load one Infoblox grid from a local connection file.

    Parameters
    ----------
    config_path : str
        Path of the connection file.

    Returns
    -------
    int
        Zero when the load finishes. Non-zero when the file or the grid
        rejects the load. The password is not printed.
    """
    from infoblox.client import WapiClient, WapiError, redact
    from infoblox.config import ConfigError, load_connection, open_chart_session
    from infoblox.mapper import ChartMapper

    try:
        connection = load_connection(config_path)
    except ConfigError as exc:
        print(exc, file=sys.stderr)
        return 1
    client = WapiClient(connection)
    try:
        client.prove()
    except WapiError as exc:
        print(redact(str(exc), connection.password), file=sys.stderr)
        return 1
    session = open_chart_session(connection.database_url)
    mapper = ChartMapper(session)
    try:
        try:
            stats = mapper.load(client, proved=True)
        except WapiError as exc:
            message = redact(str(exc), connection.password)
            if mapper.changed:
                message = f"load stopped after a partial write: {message}"
            print(message, file=sys.stderr)
            return 1
        print(stats.summary())
        return 0
    finally:
        session.close()


def main(argv: list[str] | None = None) -> int:
    """Run the mapper for the selected server type.

    Parameters
    ----------
    argv : list of str, optional
        Arguments without the program name. Defaults to the process arguments.

    Returns
    -------
    int
        Process status code.
    """
    args = build_parser().parse_args(argv)
    if args.server_type == "infoblox":
        return run_infoblox(args.config)
    return run_directory_load(args)


if __name__ == "__main__":
    sys.exit(main())
