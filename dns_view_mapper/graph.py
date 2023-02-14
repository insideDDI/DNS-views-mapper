"""Graph representation of objects."""

from pydantic import BaseModel

class Edge(BaseModel):
    """
    Graph edge representation.
    """
    source: str
    destination: str
    label: str
    etype: str
    weight: int

class Node(BaseModel):
    name: str
    id: str

class Renderer:
    """
    Renderer interface
    """

    def render_graph(self):
        """Render graph."""
        pass


class MermaidRenderer(Renderer):
    """
    Render graph to mermaid.
    """

    def render_graph(self):
        """Render graph."""


class Graph:
    """Graph representation of DNS servers relationships.
    """
    # vertice ID, Edge list
    graph: dict[str, Node] 
    edges: list[Edge]
    
    def __init__(self) -> None:
        self.graph = dict()
        self.edges = list()

    def __repr__(self) -> str:
        size = len(self.graph.keys())
        return f"{__class__.__name__}: {size} elements"

    def add_edge(self, edge: Edge):
        if edge not in self.edges:
            edges.append(edge)
    def add_node(self, node: Node): 
        if node.id not in self.graph.keys():
            self.graph[node.id] = Node
    