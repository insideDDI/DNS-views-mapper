"""Graph representation of objects."""

from typing import Optional
from enum import Enum

from pydantic import BaseModel


class NodeType(str, Enum):
    """Node types definitions."""

    server = 'server'
    zone = 'zone'
    helper = 'helper'

    def __str__(self) -> str:
        """Representat as string."""
        return self.value

    def __repr__(self) -> str:
        """Representation."""
        return str(self)


class Edge(BaseModel):
    """Graph edge representation."""

    source: str
    destination: str
    label: str
    etype: str
    weight: int


class Node(BaseModel):
    """Graph node representation."""

    name: str
    id: str
    address: Optional[int]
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

    @staticmethod
    def render_graph(g):
        """Render graph."""
        rendered = []
        for node in g.nodes:
            r_text = f"{g.id}[]"
            rendered.append(r_text)
        return rendered


class Graph:
    """Graph representation of DNS servers."""

    graph: dict[str, Node]
    edges: list[Edge]

    class renderers:
        """Renderers."""

    def __init__(self) -> None:
        """Initialize empty graph."""
        self.graph = dict()
        self.edges = list()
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
        return renderer.render_graph(self)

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
