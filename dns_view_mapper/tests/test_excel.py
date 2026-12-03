"""Excel export columns."""

import tempfile
from pathlib import Path
from unittest import TestCase

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    Base,
    DnsServer,
    DnsView,
    IPType,
    Zone,
    ZoneIPAddress,
    ZoneType,
)
from reports.excel_wrapper import ExcelWrapper


class ExcelExportTest(TestCase):
    """Forward-all and root name servers are columns on each zone row."""

    def test_export_includes_view_forward_all_and_root_name_servers(self):
        """A set view writes the values, and an unset view leaves them blank."""
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        db = Session(engine)
        server = DnsServer(name="dns1")
        db.add(server)
        db.flush()
        internal = DnsView(
            name="internal",
            server_id=server.id,
            forward_only=True,
            root_name_servers="ns1.example 192.0.2.53",
        )
        default = DnsView(
            name="default",
            server_id=server.id,
        )
        db.add(internal)
        db.add(default)
        db.flush()
        internal_zone = Zone(
            name="example.com",
            dns_view_id=internal.id,
            zone_type=ZoneType.master,
        )
        default_zone = Zone(
            name="other.example",
            dns_view_id=default.id,
            zone_type=ZoneType.forward,
        )
        db.add(internal_zone)
        db.add(default_zone)
        db.flush()
        db.add(ZoneIPAddress(
            address="192.0.2.10",
            zone_id=internal_zone.id,
            type=IPType.master,
        ))
        db.add(ZoneIPAddress(
            address="198.51.100.1",
            zone_id=default_zone.id,
            type=IPType.forwarder,
        ))
        db.commit()
        frame = ExcelWrapper(server.id, db=db).export()
        db.close()
        internal_row = frame[frame["DnsView.name"] == "internal"].iloc[0]
        default_row = frame[frame["DnsView.name"] == "default"].iloc[0]
        self.assertEqual(internal_row["forward all"], "yes")
        self.assertEqual(
            internal_row["root name servers"],
            "ns1.example 192.0.2.53",
        )
        self.assertEqual(default_row["forward all"], "")
        self.assertEqual(default_row["root name servers"], "")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "server.xlsx"
            frame.to_excel(path, index=False)
            stored = pd.read_excel(path)
        exported = stored[stored["DnsView.name"] == "internal"].iloc[0]
        self.assertEqual(exported["forward all"], "yes")
        self.assertEqual(
            exported["root name servers"],
            "ns1.example 192.0.2.53",
        )
