"""Graph testing."""

from unittest import TestCase
import logging
from ipaddress import IPv4Address

from graph import (
    Graph,
    Edge,
    Node,
    NodeType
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
        import os; print(os.path.abspath(os.curdir))
        rendered = self.graph.render()
        logging.info(rendered)
