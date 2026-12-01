"""Recorded-grid tests for the Infoblox connector."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from ipaddress import IPv4Address

from sqlalchemy import inspect

from infoblox.client import WapiClient, WapiError
from infoblox.config import ConfigError, load_connection, open_chart_session
from infoblox.mapper import ChartMapper
from main import build_parser, main
from models import (
    DnsServer,
    DnsView,
    IPAddress,
    ViewIPAddress,
    ViewNetwork,
    Zone,
    ZoneIPAddress,
)

PASSWORD = "s3cret-grid-password"


def _documents():
    """Return a small grid used by every mapping test.

    Returns
    -------
    dict
        Recorded ``member``, ``member:dns``, ``view``, ``nsgroup``,
        ``zone_auth``, and ``zone_forward`` documents.
    """
    return {
        "member": [
            {
                "host_name": "dns1.example.com",
                "vip_setting": {
                    "address": "10.1.0.1",
                    "gateway": "10.1.0.254",
                    "subnet_mask": "255.255.255.0",
                },
                "ipv6_setting": {
                    "enabled": True,
                    "virtual_ip": "2001:db8::1",
                    "gateway": "2001:db8::ff",
                },
                "additional_ip_list": [
                    {
                        "ipv4_network_setting": {
                            "address": "10.1.0.2",
                            "gateway": "10.1.0.254",
                        }
                    }
                ],
            },
            {
                "host_name": "dns2.example.com",
                "vip_setting": {"address": "10.2.0.1"},
            },
            {
                "host_name": "dns3.example.com",
                "vip_setting": {"address": "10.3.0.1"},
            },
            {
                "host_name": "dns4.example.com",
            },
            {
                "host_name": "",
                "vip_setting": {"address": "10.9.0.1"},
            },
        ],
        "member:dns": [
            {
                "host_name": "dns1.example.com",
                "enable_dns": True,
                "ipv4addr": "10.1.0.1",
                "views": ["default", "internal"],
                "use_forwarders": True,
                "forwarders": ["198.51.100.50"],
                "forward_only": True,
            },
            {
                "host_name": "dns2.example.com",
                "enable_dns": True,
                "ipv4addr": "10.2.0.1",
                "views": ["default"],
            },
            {
                "host_name": "dns3.example.com",
                "enable_dns": False,
                "ipv4addr": "10.3.0.1",
                "views": ["default"],
            },
        ],
        "view": [
            {
                "name": "default",
                "disable": False,
                "use_forwarders": True,
                "forwarders": ["192.0.2.53"],
                "match_clients": [
                    {"address": "192.0.2.10", "permission": "ALLOW"},
                    {"address": "192.0.2.0/24", "permission": "ALLOW"},
                    {
                        "address": "192.0.2.99",
                        "permission": "DENY",
                        "tsig_key": "do-not-store",
                    },
                ],
                "match_destinations": [
                    {"address": "192.0.2.1", "permission": "ALLOW"}
                ],
                "use_root_name_server": False,
                "root_name_server_type": "CUSTOM",
                "custom_root_name_servers": [
                    {
                        "name": "ignored.example",
                        "address": "203.0.113.1",
                        "tsig_key": "do-not-store",
                    }
                ],
            },
            {
                "name": "internal",
                "use_forwarders": False,
                "forwarders": [],
                "use_root_name_server": True,
                "root_name_server_type": "CUSTOM",
                "custom_root_name_servers": [
                    {
                        "name": "ns1.internal.example",
                        "address": "198.51.100.53",
                        "tsig_key": "do-not-store",
                    },
                    {
                        "name": "ns2.internal.example",
                        "address": "2001:db8::53",
                    },
                ],
            },
            {"name": "orphan", "use_forwarders": False},
        ],
        "nsgroup": [
            {
                "name": "group-a",
                "grid_primary": [{"name": "dns1.example.com"}],
                "grid_secondaries": [{"name": "dns2.example.com"}],
                "external_primaries": [
                    {"address": "203.0.113.9", "tsig_key": "do-not-store"}
                ],
            }
        ],
        "zone_auth": [
            {
                "fqdn": "example.com",
                "view": "default",
                "zone_format": "FORWARD",
                "grid_primary": [{"name": "dns1.example.com"}],
                "grid_secondaries": [{"name": "dns2.example.com"}],
                "external_primaries": [
                    {
                        "address": "203.0.113.5",
                        "tsig_key": "do-not-store",
                    }
                ],
            },
            {
                "fqdn": "10.0.0.0/24",
                "view": "default",
                "zone_format": "IPV4",
                "grid_primary": [{"name": "dns1.example.com"}],
                "grid_secondaries": [],
            },
            {
                "fqdn": "shared.example",
                "view": "internal",
                "zone_format": "FORWARD",
                "grid_primary": [{"name": "dns1.example.com"}],
            },
            {
                "fqdn": "other.com",
                "view": "missing",
                "zone_format": "FORWARD",
                "grid_primary": [{"name": "dns1.example.com"}],
            },
            {
                "fqdn": "ns-only.com",
                "view": "default",
                "zone_format": "FORWARD",
                "grid_primary": [],
                "grid_secondaries": [],
                "ns_group": "group-a",
            },
            {
                "fqdn": "missing-group.com",
                "view": "default",
                "zone_format": "FORWARD",
                "grid_primary": [],
                "grid_secondaries": [],
                "ns_group": "missing-group",
            },
        ],
        "zone_forward": [
            {
                "fqdn": "corp.example",
                "view": "default",
                "zone_format": "FORWARD",
                "forwarding_servers": [],
                "forward_to": [
                    {"address": "198.51.100.1", "tsig_key": "do-not-store"},
                    {"address": "198.51.100.2"},
                ],
            },
            {
                "fqdn": "onlydns1.example",
                "view": "default",
                "zone_format": "FORWARD",
                "forwarding_servers": [{"name": "dns1.example.com"}],
                "forward_to": [{"address": "198.51.100.9"}],
            },
            {
                "fqdn": "empty.example",
                "view": "default",
                "zone_format": "FORWARD",
                "forwarding_servers": [],
                "forward_to": [],
            },
        ],
    }


class RecordedGrid:
    """Grid client that replays recorded documents."""

    def __init__(self, documents, fail_prove=False, fail_object=None):
        self.documents = documents
        self.fail_prove = fail_prove
        self.fail_object = fail_object
        self.proved = False

    def prove(self):
        """Accept the opening read unless this fixture rejects it."""
        if self.fail_prove:
            raise WapiError("grid connection failed: HTTP 401")
        self.proved = True

    def pages(self, object_name):
        """Yield one page of recorded objects."""
        if not self.proved:
            raise WapiError("grid connection was not opened")
        if object_name == self.fail_object:
            raise WapiError("grid read failed: HTTP 500")
        yield list(self.documents.get(object_name, []))


def _enum(value):
    """Return the stored enum value or the raw column value."""
    return getattr(value, "value", value)


class InfobloxMappingTest(unittest.TestCase):
    """Map a recorded grid into a temporary SQLite chart."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.url = "sqlite:///" + os.path.join(self.tmp.name, "chart.db")
        self.session = open_chart_session(self.url)
        self.documents = _documents()

    def tearDown(self):
        self.session.close()
        self.tmp.cleanup()

    def load(self, client=None):
        """Load the fixture into the temporary chart."""
        mapper = ChartMapper(self.session)
        stats = mapper.load(client or RecordedGrid(self.documents))
        return mapper, stats

    def server(self, name):
        """Return one server row."""
        return (
            self.session.query(DnsServer).filter(DnsServer.name == name).one()
        )

    def view(self, server_name, view_name):
        """Return one view row."""
        server = self.server(server_name)
        return (
            self.session.query(DnsView)
            .filter(
                DnsView.server_id == server.id,
                DnsView.name == view_name,
            )
            .one()
        )

    def test_zone_format_column_exists(self):
        columns = {
            col["name"]
            for col in inspect(self.session.bind).get_columns("zone")
        }
        self.assertIn("zone_format", columns)

    def test_members_and_views(self):
        _mapper, stats = self.load()
        self.assertEqual(
            sorted(row.name for row in self.session.query(DnsServer)),
            [
                "dns1.example.com",
                "dns2.example.com",
                "dns3.example.com",
                "dns4.example.com",
            ],
        )
        dns1 = self.server("dns1.example.com")
        addresses = {
            (row.address, row.address_int)
            for row in self.session.query(IPAddress).filter(
                IPAddress.server_id == dns1.id
            )
        }
        self.assertEqual(
            addresses,
            {
                ("10.1.0.1", int(IPv4Address("10.1.0.1"))),
                ("2001:db8::1", 0),
                ("10.1.0.2", int(IPv4Address("10.1.0.2"))),
            },
        )
        self.assertEqual(
            self.session.query(IPAddress)
            .filter(IPAddress.server_id == self.server("dns4.example.com").id)
            .count(),
            0,
        )
        self.assertEqual(
            self.session.query(DnsView)
            .filter(DnsView.server_id == self.server("dns3.example.com").id)
            .count(),
            0,
        )
        self.assertEqual(
            self.session.query(DnsView)
            .filter(DnsView.name == "default")
            .count(),
            2,
        )
        self.assertIsNone(
            self.session.query(DnsView)
            .filter(DnsView.name == "orphan")
            .one_or_none()
        )
        self.assertEqual(stats.unassigned, 1)
        self.assertGreaterEqual(stats.skipped, 1)
        default = self.view("dns1.example.com", "default")
        clients = {
            row.address
            for row in self.session.query(ViewIPAddress).filter(
                ViewIPAddress.view_id == default.id,
                ViewIPAddress.address_type == "client",
            )
        }
        self.assertEqual(clients, {"192.0.2.10"})
        network = (
            self.session.query(ViewNetwork)
            .filter(ViewNetwork.view_id == default.id)
            .one()
        )
        self.assertEqual(network.address, "192.0.2.0/24")
        self.assertEqual(network.network_start, int(IPv4Address("192.0.2.0")))
        self.assertEqual(network.network_end, int(IPv4Address("192.0.2.255")))
        destinations = {
            row.address
            for row in self.session.query(ViewIPAddress).filter(
                ViewIPAddress.view_id == default.id,
                ViewIPAddress.address_type == "destination",
            )
        }
        self.assertEqual(destinations, {"192.0.2.1"})
        forwarders = {
            row.address
            for row in self.session.query(ViewIPAddress).filter(
                ViewIPAddress.view_id == default.id,
                ViewIPAddress.address_type == "forwarder",
            )
        }
        self.assertEqual(forwarders, {"192.0.2.53"})
        self.assertFalse(bool(default.forward_only))
        internal = self.view("dns1.example.com", "internal")
        self.assertTrue(bool(internal.forward_only))
        member_forwarders = {
            row.address
            for row in self.session.query(ViewIPAddress).filter(
                ViewIPAddress.view_id == internal.id,
                ViewIPAddress.address_type == "forwarder",
            )
        }
        self.assertEqual(member_forwarders, {"198.51.100.50"})
        self.assertNotIn("198.51.100.50", forwarders)
        self.assertIsNone(default.root_name_servers)
        self.assertEqual(
            internal.root_name_servers,
            "ns1.internal.example 198.51.100.53, "
            "ns2.internal.example 2001:db8::53",
        )
        self.assertNotIn("do-not-store", internal.root_name_servers)
        stored_addresses = [
            row.address for row in self.session.query(ViewIPAddress)
        ]
        self.assertNotIn("do-not-store", stored_addresses)
        self.assertNotIn("192.0.2.99", stored_addresses)
        stored_roots = [
            row.root_name_servers or ""
            for row in self.session.query(DnsView)
        ]
        self.assertNotIn("ignored.example", " ".join(stored_roots))
        self.assertNotIn("do-not-store", " ".join(stored_roots))

    def test_root_name_servers_follow_the_view_setting(self):
        """A later load stores Internet roots and clears a dropped override."""
        self.load()
        for view in self.documents["view"]:
            if view["name"] == "default":
                view["use_root_name_server"] = True
                view["root_name_server_type"] = "INTERNET"
            if view["name"] == "internal":
                view["use_root_name_server"] = False
        self.load()
        self.assertEqual(
            self.view("dns1.example.com", "default").root_name_servers,
            "INTERNET",
        )
        self.assertEqual(
            self.view("dns2.example.com", "default").root_name_servers,
            "INTERNET",
        )
        self.assertIsNone(
            self.view("dns1.example.com", "internal").root_name_servers
        )

    def test_authoritative_and_forward_zones(self):
        _mapper, stats = self.load()
        primary = self._zone("dns1.example.com", "default", "example.com")
        secondary = self._zone("dns2.example.com", "default", "example.com")
        self.assertEqual(_enum(primary.zone_type), "master")
        self.assertEqual(primary.zone_format, "FORWARD")
        self.assertEqual(_enum(secondary.zone_type), "slave")
        self.assertEqual(
            self._zone_addresses(primary),
            {"10.1.0.1", "2001:db8::1", "10.1.0.2"},
        )
        self.assertEqual(
            self._zone_addresses(secondary),
            {"10.1.0.1", "2001:db8::1", "10.1.0.2", "203.0.113.5"},
        )
        reverse = self._zone("dns1.example.com", "default", "10.0.0.0/24")
        self.assertEqual(reverse.zone_format, "IPV4")
        self.assertEqual(_enum(reverse.zone_type), "master")
        self.assertIsNone(
            self._zone_or_none("dns2.example.com", "default", "10.0.0.0/24")
        )
        shared = self._zone("dns1.example.com", "internal", "shared.example")
        self.assertEqual(_enum(shared.zone_type), "master")
        self.assertIsNone(
            self._zone_or_none("dns2.example.com", "default", "shared.example")
        )
        self.assertIsNone(
            self.session.query(Zone).filter(Zone.name == "other.com").one_or_none()
        )
        ns_primary = self._zone("dns1.example.com", "default", "ns-only.com")
        ns_secondary = self._zone("dns2.example.com", "default", "ns-only.com")
        self.assertEqual(_enum(ns_primary.zone_type), "master")
        self.assertEqual(
            self._zone_addresses(ns_primary),
            {"10.1.0.1", "2001:db8::1", "10.1.0.2"},
        )
        self.assertEqual(_enum(ns_secondary.zone_type), "slave")
        self.assertEqual(
            self._zone_addresses(ns_secondary),
            {"10.1.0.1", "2001:db8::1", "10.1.0.2", "203.0.113.9"},
        )
        self.assertIsNone(
            self.session.query(Zone)
            .filter(Zone.name == "missing-group.com")
            .one_or_none()
        )
        forwarded = self._zone("dns1.example.com", "default", "corp.example")
        self.assertEqual(_enum(forwarded.zone_type), "forward")
        self.assertEqual(
            self._zone_addresses(forwarded),
            {"198.51.100.1", "198.51.100.2"},
        )
        self.assertEqual(
            self._zone_addresses(
                self._zone("dns2.example.com", "default", "corp.example")
            ),
            {"198.51.100.1", "198.51.100.2"},
        )
        self.assertIsNotNone(
            self._zone("dns1.example.com", "default", "onlydns1.example")
        )
        self.assertIsNone(
            self._zone_or_none("dns2.example.com", "default", "onlydns1.example")
        )
        empty = self._zone("dns1.example.com", "default", "empty.example")
        self.assertEqual(self._zone_addresses(empty), set())
        self.assertGreaterEqual(stats.skipped, 1)
        self.assertNotIn(PASSWORD, stats.summary())

    def test_second_load_does_not_duplicate(self):
        self.load()
        before = self._counts()
        self.load()
        self.assertEqual(self._counts(), before)

    def test_added_forwarder_keeps_the_old_address(self):
        self.load()
        self.documents["zone_forward"][0]["forward_to"].append(
            {"address": "198.51.100.3"}
        )
        before = self._counts()
        self.load()
        self.assertEqual(self._counts(), before)
        forwarded = self._zone("dns1.example.com", "default", "corp.example")
        self.assertEqual(
            self._zone_addresses(forwarded),
            {"198.51.100.1", "198.51.100.2", "198.51.100.3"},
        )

    def test_failed_opening_read_writes_nothing(self):
        self.session.add(DnsServer(name="already-there"))
        self.session.commit()
        mapper = ChartMapper(self.session)
        with self.assertRaises(WapiError):
            mapper.load(RecordedGrid(self.documents, fail_prove=True))
        self.assertFalse(mapper.changed)
        self.assertEqual(self.session.query(DnsServer).count(), 1)
        self.assertEqual(self.session.query(DnsView).count(), 0)
        self.assertEqual(self.session.query(Zone).count(), 0)

    def test_later_page_failure_keeps_earlier_rows(self):
        mapper = ChartMapper(self.session)
        with self.assertRaises(WapiError) as caught:
            mapper.load(RecordedGrid(self.documents, fail_object="zone_auth"))
        self.assertTrue(caught.exception.partial or mapper.changed)
        self.assertTrue(mapper.changed)
        self.assertGreater(self.session.query(DnsServer).count(), 0)
        self.assertEqual(self.session.query(Zone).count(), 0)

    def _counts(self):
        return (
            self.session.query(DnsServer).count(),
            self.session.query(DnsView).count(),
            self.session.query(Zone).count(),
        )

    def _zone(self, server_name, view_name, zone_name):
        view = self.view(server_name, view_name)
        return (
            self.session.query(Zone)
            .filter(Zone.dns_view_id == view.id, Zone.name == zone_name)
            .one()
        )

    def _zone_or_none(self, server_name, view_name, zone_name):
        view = self.view(server_name, view_name)
        return (
            self.session.query(Zone)
            .filter(Zone.dns_view_id == view.id, Zone.name == zone_name)
            .one_or_none()
        )

    def _zone_addresses(self, zone):
        rows = (
            self.session.query(ZoneIPAddress)
            .filter(ZoneIPAddress.zone_id == zone.id)
            .all()
        )
        self.assertTrue(all(_enum(row.type) in {"master", "forwarder"} for row in rows))
        joined = " ".join(row.address for row in rows)
        self.assertNotIn("do-not-store", joined)
        return {row.address for row in rows}


class InfobloxConnectionTest(unittest.TestCase):
    """Reject incomplete files and failed opening reads."""

    def test_missing_password_names_the_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.yaml")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(
                    "host: grid.example.com\nusername: mapper\npassword:\n"
                )
            with self.assertRaises(ConfigError) as caught:
                load_connection(path)
            self.assertIn("password", str(caught.exception))
            self.assertNotIn(PASSWORD, str(caught.exception))

    def test_scheme_in_host_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.yaml")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(
                    "host: https://grid.example.com\n"
                    "username: mapper\n"
                    f"password: {PASSWORD}\n"
                )
            with self.assertRaises(ConfigError) as caught:
                load_connection(path)
            self.assertNotIn(PASSWORD, str(caught.exception))

    def test_missing_file_does_not_write_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "chart.db")
            session = open_chart_session("sqlite:///" + db)
            session.add(DnsServer(name="already-there"))
            session.commit()
            before = session.query(DnsServer).count()
            session.close()
            config = os.path.join(tmp, "missing.yaml")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(
                    ["--server_type", "infoblox", "--config", config]
                )
            session = open_chart_session("sqlite:///" + db)
            self.assertEqual(code, 1)
            self.assertIn("not found", stderr.getvalue())
            self.assertEqual(session.query(DnsServer).count(), before)
            session.close()

    def test_rejected_grid_leaves_the_chart_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "chart.db")
            session = open_chart_session("sqlite:///" + db)
            session.add(DnsServer(name="already-there"))
            session.commit()
            session.close()
            config = os.path.join(tmp, "infoblox.local.yaml")
            with open(config, "w", encoding="utf-8") as handle:
                handle.write(
                    "host: 127.0.0.1\n"
                    "username: mapper\n"
                    f"password: {PASSWORD}\n"
                    "verify_ssl: false\n"
                    f"database_url: sqlite:///{db}\n"
                )
            stderr = io.StringIO()
            stdout = io.StringIO()
            with redirect_stderr(stderr), redirect_stdout(stdout):
                code = main(["--server_type", "infoblox", "--config", config])
            session = open_chart_session("sqlite:///" + db)
            text = stderr.getvalue() + stdout.getvalue()
            self.assertEqual(code, 1)
            self.assertNotIn(PASSWORD, text)
            self.assertIn("grid connection failed", text)
            self.assertEqual(session.query(DnsServer).count(), 1)
            self.assertEqual(session.query(Zone).count(), 0)
            session.close()

    def test_password_is_redacted_from_transport_errors(self):
        connection = load_connection_from_text(
            "host: grid.example.com\n"
            "username: mapper\n"
            f"password: {PASSWORD}\n"
        )

        def transport(_url, _headers):
            raise RuntimeError(f"socket failed for {PASSWORD}")

        client = WapiClient(connection, transport=transport)
        with self.assertRaises(WapiError) as caught:
            client.prove()
        self.assertNotIn(PASSWORD, str(caught.exception))
        self.assertIn("<redacted>", str(caught.exception))

    def test_opening_read_uses_one_member_result(self):
        seen = []

        def transport(url, headers):
            seen.append((url, headers["Authorization"]))
            return 200, {}, b'{"result":[]}'

        connection = load_connection_from_text(
            "host: grid.example.com\n"
            "username: mapper\n"
            f"password: {PASSWORD}\n"
        )
        client = WapiClient(connection, transport=transport)
        client.prove()
        self.assertIn("/wapi/2.15/member?", seen[0][0])
        self.assertIn("_max_results=1", seen[0][0])
        self.assertTrue(seen[0][1].startswith("Basic "))
        self.assertNotIn(PASSWORD, seen[0][0])

    def test_paging_follows_page_id(self):
        def transport(url, _headers):
            if "_page_id=" not in url:
                body = json.dumps(
                    {"result": [{"host_name": "a"}], "next_page_id": "page-2"}
                ).encode()
                return 200, {}, body
            self.assertIn("page-2", url)
            body = json.dumps({"result": [{"host_name": "b"}]}).encode()
            return 200, {}, body

        connection = load_connection_from_text(
            "host: grid.example.com\n"
            "username: mapper\n"
            f"password: {PASSWORD}\n"
        )
        client = WapiClient(connection, transport=transport)
        pages = list(client.pages("member"))
        self.assertEqual(
            [row["host_name"] for page in pages for row in page],
            ["a", "b"],
        )


class InfobloxCliTest(unittest.TestCase):
    """Keep the existing server types available."""

    def test_bind_and_ms_still_parse(self):
        bind = build_parser().parse_args(
            ["--server_type", "bind", "-directory", "/tmp/bind-dumps"]
        )
        ms = build_parser().parse_args(
            ["--server_type", "ms", "-directory", "/tmp/ms-dumps"]
        )
        self.assertEqual(bind.server_type, "bind")
        self.assertEqual(bind.directory, "/tmp/bind-dumps")
        self.assertEqual(ms.server_type, "ms")
        self.assertEqual(ms.directory, "/tmp/ms-dumps")
        infoblox = build_parser().parse_args(
            ["--server_type", "infoblox", "--config", "local.yaml"]
        )
        self.assertEqual(infoblox.server_type, "infoblox")
        self.assertEqual(infoblox.config, "local.yaml")


def load_connection_from_text(text):
    """Write text to a temporary file and load it."""
    handle = tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False)
    try:
        handle.write(text)
        handle.close()
        return load_connection(handle.name)
    finally:
        os.unlink(handle.name)
