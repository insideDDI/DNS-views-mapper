"""Graph representation of objects."""

from typing import Optional
from enum import Enum

from ipaddress import IPv4Address
from pydantic import BaseModel
from sqlalchemy.orm import Query
from sqlalchemy import select
from jinja2 import (
    Template,
    Environment,
    FileSystemLoader
)

from models import (
    DnsServer,
    IPAddress, 
    ViewIPAddress,
    DnsView,
    ZoneType,
    Zone,
    session,
    IPType,
    ZoneIPAddress
)

session=session

class NodeType(str, Enum):
    """Node types definitions."""

    server = 'server'
    zone = 'zone'
    helper = 'helper'
    view = 'view'

    def __str__(self) -> str:
        """Represention as string."""
        return self.value

    def __repr__(self) -> str:
        """Representation."""
        return str(self)


class Edge(BaseModel):
    """Graph edge representation."""

    source: str
    destination: str
    label: Optional[str]
    etype: str
    weight: int


class Node(BaseModel):
    """Graph node representation."""

    name: str
    id: str
    address: list[IPv4Address]
    node_type: NodeType = NodeType.server

    def __repr__(self) -> str:
        """Representation."""
        return self.name


class Renderer:
    """Renderer interface."""

    format: str = "undefined"

    @staticmethod
    def render_graph():
        """Render graph."""
        pass


class MermaidRenderer(Renderer):
    """Render graph to mermaid."""

    format: str = "mermaid"
    template: str = "mermaid."
    
    @staticmethod
    def render_graph(g):
        """Render graph."""
        rendered = []
        for node in g.nodes:
            r_text = f"{node.id}[{node.name}]"
            rendered.append(r_text)
        
        edge: Edge
        for edge in g.edges:
            r_items = [edge.source]
            if edge.label:
                r_items.append(f"-- {edge.label}")
            r_items.append(edge.etype)
            r_items.append(edge.destination)
            
            r_text = " ".join(r_items)
            rendered.append(r_text)
        return MermaidRenderer._text(rendered)
    
    @staticmethod
    def _text(rendered: list[str]):
        """Render list using template.

        Parameters
        ----------
        rendered
            List of items

        Returns
        -------
            Ready text
        """
        _j_env = Environment(loader=FileSystemLoader('templates'))
        template = Renderer._template = _j_env.get_template('base.html')
        return template.render(results=rendered)


class Graph:
    """Graph representation of DNS servers."""

    graph: dict[str, Node]
    edges: list[Edge]
    rendered_graph: str

    class renderers:
        """Renderers."""

    def __init__(self) -> None:
        """Initialize empty graph."""
        self.graph = dict()
        self.edges = list()
        self.rendered_graph = ""
        setattr(self.renderers, 'MermaidRenderer', MermaidRenderer())

    def register_renderer(self, renderer: Renderer):
        """Add renderer in runtime."""
        setattr(self.renderers, renderer.format, renderer)

    def __repr__(self) -> str:
        """Represent graph as text.

        Returns
        -------
            Graph representation
        """
        size = len(self.graph.keys())
        return f"{self.__class__.__name__}: {size} elements"

    def add_edge(self, edge: Edge):
        """Add edge to graph.

        Parameters
        ----------
        edge: Edge in the graph
        """
        if edge not in self.edges:
            self.edges.append(edge)

    def add_node(self, node: Node):
        """Add node to the graph.

        Parameters
        ----------
        node:
            New node
        """
        if node.id not in self.graph.keys():
            self.graph[node.id] = node

    def render(self, format='MermaidRenderer'):
        """Render graph.

        Parameters
        ----------
        format, optional
            Output format, by default 'MermaidRenderer'

        Returns
        -------
            Graph rendered with specified format
        """
        renderer = getattr(self.renderers, format)
        self.rendered_graph = renderer.render_graph(self)
        return self.rendered_graph

    def save(self, filename: str = "output.html"):
        with open(filename, 'w') as outf:
            outf.write(self.rendered_graph)

    @property
    def nodes(self):
        """Return all graph nodes.

        Returns
        -------
            Nodes
        """
        return [node for _, node in self.graph.items()]


class GraphBuilder:
    """Build graph from database."""

    def __init__(self) -> None:
        self.db = session
        self.graph = Graph()
        self.servers = Query(DnsServer, session=self.db).all()
 
    def add_server(self, server_id):
        """Build graph from database models."""
        
        server = self.db.get(DnsServer, server_id)
        if server.ip_addresses:
            ipv4addr = [IPv4Address(ip.address) for ip in server.ip_addresses]
        
        s_node = Node(
            name=server.name, 
            id=f'dns_server_{server.id}',
            node_type=NodeType.server,
            address=ipv4addr
        )
        self.graph.add_node(s_node)
    
    def add_view(self, view_id):
        """Add DNS views to graph."""
        view = self.db.get(DnsView, view_id)
        node = Node(
            id=f'dns_view_{view_id}',
            name=view.name,
            node_type=NodeType.view,
            address=[]
        )
        self.graph.add_node(node)
        # Add edge from server to view
        self.add_edge(
            f'dns_server_{view.server_id}',
            node.id)
    
    def add_edge(self, source: str, destination: str):
        """_summary_

        Parameters
        ----------
        source
            ID of the edge source node
        destination
            ID of the edge dest node
        """
        edge = Edge(
            source=source,
            destination=destination,
            label='Local view',
            etype="-->",
            weight=1
        )
        self.graph.add_edge(edge)


if __name__ == "__main__":
    g = GraphBuilder()