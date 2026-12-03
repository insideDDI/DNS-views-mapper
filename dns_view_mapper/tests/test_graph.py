"""Graph testing."""

from unittest import TestCase
import logging
import subprocess
import tempfile
from ipaddress import IPv4Address
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from graph import (
    Graph,
    Edge,
    Node,
    NodeType,
    publish_servers_and_views,
    )
from models import (
    Base,
    DnsServer,
    DnsView,
    IPAddress,
    IPType,
    ViewIPAddress,
    Zone,
    ZoneIPAddress,
    ZoneType,
)
import logger

logger.configure()


class NodeTest(TestCase):
    def test_node_init(self):
        """Test node creation."""
        node = Node(
            id='server1',
            name='dns server 1',
            address=[])
        assert node.id == 'server1'
        assert node.name == 'dns server 1'
        logging.info("Node creation OK")

    def node_test_full(self):
        """Test node creation."""
        node = Node(
            id='node1',
            name='node 1 label',
            address=[IPv4Address('10.0.0.2')],
            node_type=NodeType.server
        )
        assert node.node_type == NodeType.server


class EdgeTest(TestCase):
    def test_edge_init(self):
        """Init edge."""
        edge = Edge(
            source="A",
            destination="B",
            label="C",
            etype="D",
            weight=5
        )
        assert isinstance(edge, Edge)


class GraphTest(TestCase):
    def __init__(self, *args, **kwargs):
        """Save graph state for tests."""
        TestCase.__init__(self, *args, **kwargs)

        self.graph = Graph()
        node = Node(
            id='node1',
            name='node 1 label',
            address=[IPv4Address('10.0.0.2')],
            node_type=NodeType.server)
        self.graph.add_node(node)

    def test_graph_init(self):
        """Test graph initialization."""
        print(self.graph)
        assert isinstance(self.graph, Graph)

    def test_nodes_property(self):
        """Test if nodes are registered"""
        logging.info(self.graph.nodes)

        assert len(self.graph.nodes) > 0

    def test_nodes_addition(self):
        count = len(self.graph.nodes)
        node = Node(
            id='123x',
            name='123x',
            address=[IPv4Address('10.0.0.2')])
        self.graph.add_node(node)
        assert len(self.graph.nodes) == count + 1
        print(self.graph.nodes)
        assert self.graph.nodes.pop() == node

    def test_renderer(self):
        rendered = self.graph.render()
        logging.info(rendered)


class DotRendererTest(TestCase):
    """DOT renderer publishes servers and views without drawing them."""

    def test_render_quotes_labels_and_edges(self):
        """A server and a view become one DOT edge."""
        chart = Graph()
        chart.add_node(Node(
            id='dns_server_1',
            name='dns "one"\n192.0.2.10',
            address=[],
            node_type=NodeType.server,
        ))
        chart.add_node(Node(
            id='dns_view_2',
            name='internal',
            address=[],
            node_type=NodeType.view,
        ))
        chart.add_edge(Edge(
            source='dns_server_1',
            destination='dns_view_2',
            label=None,
            etype='-->',
            weight=1,
        ))
        rendered = chart.render('dot')
        self.assertIn('digraph servers_views', rendered)
        self.assertIn('layout=dot', rendered)
        self.assertIn('rankdir=LR', rendered)
        self.assertIn('splines=line', rendered)
        self.assertIn('shape=rectangle', rendered)
        self.assertNotIn('shape=ellipse', rendered)
        self.assertIn('rank=source', rendered)
        self.assertIn('rank=same', rendered)
        self.assertIn('dns_server_1', rendered)
        self.assertIn('dns_view_2', rendered)
        self.assertIn('dns_server_1 -> dns_view_2', rendered)
        self.assertIn('internal', rendered)
        self.assertIn('\\"', rendered)
        self.assertNotIn('output.html', rendered)
        plain = subprocess.run(
            ['dot', '-Kdot', '-Tplain'],
            input=rendered,
            text=True,
            capture_output=True,
            check=True,
        )
        positions = {}
        for line in plain.stdout.splitlines():
            parts = line.split()
            if parts and parts[0] == 'node' and parts[1].startswith('dns_'):
                positions[parts[1]] = float(parts[2])
        self.assertLess(positions['dns_server_1'], positions['dns_view_2'])

    def test_publish_writes_every_server_and_view(self):
        """The published file lists every server, its views, and orphans."""
        engine = create_engine('sqlite://')
        Base.metadata.create_all(engine)
        db = Session(engine)
        server = DnsServer(name='dns1')
        server.ip_addresses.append(
            IPAddress(address='192.0.2.10', address_int=0)
        )
        other = DnsServer(name='dns2')
        db.add(server)
        db.add(other)
        db.flush()
        internal = DnsView(name='internal', server_id=server.id)
        external = DnsView(name='external', server_id=other.id)
        db.add(internal)
        db.add(external)
        db.add(DnsView(name='orphan'))
        db.flush()
        db.add(Zone(
            name='example.com',
            dns_view_id=internal.id,
            zone_type=ZoneType.master,
        ))
        db.add(Zone(
            name='corp.example',
            dns_view_id=internal.id,
            zone_type=ZoneType.forward,
        ))
        db.add(Zone(
            name='example.com',
            dns_view_id=external.id,
            zone_type=ZoneType.slave,
        ))
        db.commit()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'servers-views.dot'
            rendered = publish_servers_and_views(str(path), db=db)
            text = path.read_text()
        db.close()
        self.assertEqual(rendered, text)
        self.assertIn('dns1', text)
        self.assertIn('192.0.2.10', text)
        self.assertIn('dns2', text)
        self.assertIn('internal', text)
        self.assertIn('external', text)
        self.assertIn('orphan', text)
        self.assertIn('example.com', text)
        self.assertIn('[label=master]', text)
        self.assertIn('[label=slave]', text)
        self.assertNotIn('shape=folder', text)
        self.assertNotIn('shape=ellipse', text)
        self.assertIn('shape=rectangle', text)
        self.assertIn('splines=line', text)
        self.assertIn('rankdir=LR', text)
        self.assertIn('rank=same', text)
        self.assertNotIn('corp.example', text)
        self.assertNotIn('root name servers', text)
        self.assertIn('->', text)

    def test_server_graph_includes_every_zone(self):
        """A server id exports that server, its views, and every zone."""
        engine = create_engine('sqlite://')
        Base.metadata.create_all(engine)
        db = Session(engine)
        server = DnsServer(name='dns1')
        other = DnsServer(name='dns2')
        db.add(server)
        db.add(other)
        db.flush()
        internal = DnsView(name='internal', server_id=server.id)
        external = DnsView(name='external', server_id=other.id)
        db.add(internal)
        db.add(external)
        db.flush()
        db.add(Zone(
            name='example.com',
            dns_view_id=internal.id,
            zone_type=ZoneType.master,
        ))
        forward = Zone(
            name='corp.example',
            dns_view_id=internal.id,
            zone_type=ZoneType.forward,
        )
        db.add(forward)
        db.flush()
        db.add(ZoneIPAddress(
            address='198.51.100.1',
            zone_id=forward.id,
            type=IPType.forwarder,
        ))
        db.add(Zone(
            name='other.example',
            dns_view_id=external.id,
            zone_type=ZoneType.forward,
        ))
        db.commit()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'server.dot'
            publish_servers_and_views(
                str(path), server_id=server.id, db=db, complete=True
            )
            text = path.read_text()
        db.close()
        self.assertIn('dns1', text)
        self.assertIn('internal', text)
        self.assertIn('example.com', text)
        self.assertIn('corp.example', text)
        self.assertIn('[label=forward]', text)
        self.assertIn('198.51.100.1', text)
        self.assertIn('-> "198.51.100.1"', text)
        self.assertIn('shape=rectangle', text)
        self.assertNotIn('dns2', text)
        self.assertNotIn('other.example', text)
        self.assertIn('rankdir=LR', text)

    def test_forward_all_draws_target_addresses(self):
        """A member forward-all flag draws that node and its forwarder."""
        engine = create_engine('sqlite://')
        Base.metadata.create_all(engine)
        db = Session(engine)
        server = DnsServer(name='dns1')
        db.add(server)
        db.flush()
        view = DnsView(
            name='default', server_id=server.id, forward_only=True
        )
        db.add(view)
        db.flush()
        db.add(ViewIPAddress(
            address='198.51.100.50',
            view_id=view.id,
            address_type=IPType.forwarder,
        ))
        db.commit()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'servers-views.dot'
            text = publish_servers_and_views(str(path), db=db)
        db.close()
        self.assertIn('forward all', text)
        self.assertIn('198.51.100.50', text)
        self.assertIn('[label="forward all"]', text)
        self.assertIn('shape=rectangle', text)

    def test_root_name_servers_are_drawn_when_set(self):
        """A view root name server list is drawn, and an unset view is not."""
        engine = create_engine('sqlite://')
        Base.metadata.create_all(engine)
        db = Session(engine)
        server = DnsServer(name='dns1')
        db.add(server)
        db.flush()
        custom = DnsView(
            name='internal',
            server_id=server.id,
            root_name_servers=(
                'ns1.internal.example 198.51.100.53, '
                'ns2.internal.example 2001:db8::53'
            ),
        )
        internet = DnsView(
            name='external',
            server_id=server.id,
            root_name_servers='INTERNET',
        )
        plain = DnsView(name='default', server_id=server.id)
        db.add(custom)
        db.add(internet)
        db.add(plain)
        db.commit()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'servers-views.dot'
            text = publish_servers_and_views(str(path), db=db)
        db.close()
        self.assertIn('root name servers', text)
        self.assertIn('[label="root name servers"]', text)
        self.assertIn('ns1.internal.example', text)
        self.assertIn('198.51.100.53', text)
        self.assertIn('ns2.internal.example', text)
        self.assertIn('2001:db8::53', text)
        self.assertIn('Internet root name servers', text)
        self.assertEqual(text.count('[label="root name servers"]'), 2)
