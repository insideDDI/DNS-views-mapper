"""Graph representation of objects."""
import argparse
import sys
from enum import Enum
from ipaddress import IPv4Address, ip_address
from typing import Optional

import graphviz
from jinja2 import Environment, FileSystemLoader
from pydantic import BaseModel
from sqlalchemy import select

from models import (
    DnsServer,
    IPAddress,
    DnsView,
    ZoneType,
    Zone,
    session,
    ZoneIPAddress,
    ViewIPAddress,
    IPType,
)


class NodeType(str, Enum):
    """Node types definitions."""

    server = "server"
    zone = "zone"
    helper = "helper"
    view = "view"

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
        _j_env = Environment(loader=FileSystemLoader("templates"))
        template = Renderer._template = _j_env.get_template("base.html")
        return template.render(results=rendered)


class GraphvizRenderer(Renderer):
    format = "graphviz"

    @staticmethod
    def render_graph(g, filename="results.gv"):
        """Render graph."""
        graph = graphviz.Digraph(
            "unix",
            filename=filename,
            node_attr={"color": "lightblue2", "style": "filled"},
        )
        graph.graph_attr["rankdir"] = "LR"
        graph.graph_attr[""]
        for node in g.nodes:
            graph.node(
                f"{node.id}",
                label=node.name,
            )

        for edge in g.edges:
            graph.edge(edge.source, edge.destination)
        graph.view()
        return "complete"


class DotRenderer(Renderer):
    """Render the graph as Graphviz DOT source."""

    format = "dot"

    _shapes = {
        NodeType.server: "rectangle",
        NodeType.view: "rectangle",
        NodeType.zone: "rectangle",
        NodeType.helper: "rectangle",
    }

    @staticmethod
    def render_graph(g):
        """Return a DOT document for every node and edge.

        Parameters
        ----------
        g
            Graph of servers, views, and the edges between them.

        Returns
        -------
            Graphviz DOT source. Nothing is drawn or opened.
        """
        graph = graphviz.Digraph(name="servers_views")
        graph.graph_attr.update(
            layout="dot",
            rankdir="LR",
            splines="line",
            ranksep="1.4",
        )
        # rank=source is the left side when rankdir is LR. Views share the
        # next column. Zones share the column to the right of the views.
        ranks = {
            NodeType.server: "source",
            NodeType.view: "same",
            NodeType.zone: "same",
            NodeType.helper: "same",
        }
        for node_type, nodes in DotRenderer._columns(g):
            with graph.subgraph() as column:
                column.attr(rank=ranks[node_type])
                for node in nodes:
                    column.node(
                        node.id,
                        label=node.name,
                        shape=DotRenderer._shapes.get(node.node_type, "box"),
                    )
        for edge in g.edges:
            if edge.label:
                graph.edge(edge.source, edge.destination, label=edge.label)
            else:
                graph.edge(edge.source, edge.destination)
        return graph.source

    @staticmethod
    def _columns(g):
        """Return server, view, and zone columns that contain nodes.

        Servers are the left column. Views are the next column to the right.
        Zones are the next column. Forward-target addresses are on the right.
        """
        grouped = {
            NodeType.server: [],
            NodeType.view: [],
            NodeType.zone: [],
            NodeType.helper: [],
        }
        for node in g.nodes:
            grouped.setdefault(node.node_type, []).append(node)
        order = (
            NodeType.server,
            NodeType.view,
            NodeType.zone,
            NodeType.helper,
        )
        return [
            (node_type, grouped[node_type])
            for node_type in order
            if grouped[node_type]
        ]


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
        setattr(self.renderers, "MermaidRenderer", MermaidRenderer())
        setattr(self.renderers, "graphviz", GraphvizRenderer())
        setattr(self.renderers, "dot", DotRenderer())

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

    def render(self, renderer_format="MermaidRenderer"):
        """Render graph.

        Parameters
        ----------
        format, optional
            Output format, by default 'MermaidRenderer'

        Returns
        -------
            Graph rendered with specified format
        """
        renderer = getattr(self.renderers, renderer_format)
        self.rendered_graph = renderer.render_graph(self)
        return self.rendered_graph

    def save(self, filename: str = "output.html"):
        """Save output to html file.

        Parameters
        ----------
            filename : name of the output file.

        """
        with open(filename, "w") as outf:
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

    def __init__(self, server_ids: list[int] = [], filename="graph") -> None:
        """Instantiate the object."""
        self.db = session
        self.graph = graphviz.Digraph(
            node_attr={"color": "lightblue2", "style": "filled"}
        )
        self.graph.graph_attr["rankdir"] = "LR"

        if server_ids:
            query = DnsServer.id.in_(server_ids)
            self.filename = filename + "_".join([str(k) for k in server_ids])
            self.servers = self.db.scalars(
                select(DnsServer).filter(query)
            ).all()

        else:
            self.filename = filename
            self.servers = self.db.scalars(select(DnsServer)).all()

    def add_minimal(self):
        for server in self.servers:
            self.add_server(server.id)
            self.add_server_views(server.id)
            views = session.scalars(
                select(DnsView).filter(DnsView.server_id == server.id)
            ).all()
            for view in views:
                self.add_view_forwarders(view.id)

        self.graph.save(f"{self.filename}.gv")
        self.graph.save(f"{self.filename}.pdf")
        self.graph.view()

    def add_complete(self):
        for server in self.servers:
            self.add_server(server.id)
            self.add_server_views(server.id)
            views = session.scalars(
                select(DnsView).filter(DnsView.server_id == server.id)
            ).all()
            for view in views:
                self.add_view_zones(view.id)

        self.graph.save(f"{self.filename}-complete.gv")
        self.graph.save(f"{self.filename}-complete")
        self.graph.view()

    def generate_identifier(self, obj_class: str, obj_id: int | str):
        """Generate identifier for object."""
        return f"{obj_class}_{obj_id}"

    def add_server(self, server_id):
        """Build graph from database models."""

        server = self.db.get(DnsServer, server_id)
        if server.ip_addresses:
            ipv4addr = []
            for ip in server.ip_addresses:
                if ip_address(ip.address).version == 4:
                    ipv4addr.append(str(IPv4Address(ip.address)))
                else:
                    continue
        ipaddr_str = "\n".join(ipv4addr)
        self.graph.node(
            f"dns_server_{server_id}", label=f"{server.name}\n{ipaddr_str}"
        )

    def add_view(self, view_id: int):
        """Add DNS views to graph."""
        view = self.db.get(DnsView, view_id)
        self.graph.node(f"dns_view_{view_id}", label=view.name)
        self.graph.edge(f"dns_server_{view.server_id}", f"dns_view_{view_id}")

    def add_server_views(self, server_id: int):
        """Map DNS view to server.

        Parameters
        ----------
        server_id
        """
        query = select(DnsView).filter(DnsView.server_id == server_id)
        views = self.db.scalars(query).all()
        for view in views:
            self.add_view(view.id)

    def add_zone(self, zone_id: int):
        """Add DNS Zone to graph.

        Parameters
        ----------
        zone_id
            DNS Zone Database id.
        """
        zone = self.db.get(Zone, zone_id)
        print(zone)
        self.graph.node(
            f"dns_zone_{zone_id}", f"{zone.zone_type.value}: {zone.name}"
        )

        if zone.zone_type == ZoneType.forward:
            self.graph.edge(
                f"dns_view_{zone.dns_view_id}", f"dns_zone_{zone_id}"
            )
            # Add forwarder to graph
            for forwarder in zone.forwarders:
                # Check if forwarder exists in database
                query = select(
                    IPAddress.address_int == int(ip_address(forwarder.address))
                )
                server_ip = self.db.scalar(query)
                fwd_addr = forwarder.address.replace(".", "_")
                if server_ip:
                    # Server is in database
                    server_identifier = f"dns_server_{server_ip.server.id}"

                else:
                    # Server not in db, generate identifier based on IP
                    server_identifier = f"dns_server_{fwd_addr}"
                    self.graph.node(
                        server_identifier, label=f"UF: {forwarder.address}"
                    )

                self.graph.edge(f"dns_zone_{zone_id}", server_identifier)
        elif zone.zone_type == ZoneType.master:
            self.graph.edge(
                f"dns_view_{zone.dns_view_id}", f"dns_zone_{zone_id}"
            )
        elif zone.zone_type == ZoneType.slave:
            self.graph.edge(
                f"dns_view_{zone.dns_view_id}", f"dns_zone_{zone_id}"
            )
            query = (
                select(Zone, ZoneIPAddress, DnsServer, IPAddress)
                .join(
                    IPAddress,
                    IPAddress.address == ZoneIPAddress.address,
                    isouter=True,
                )
                .join(
                    DnsServer,
                    DnsServer.id == IPAddress.server_id,
                    isouter=True,
                )
                .filter(ZoneIPAddress.zone_id == Zone.id)
                .filter(ZoneIPAddress.type == IPType.master)
                .filter(Zone.id == zone_id)
            )

            zone_ips = self.db.execute(query).all()
            for zone_ip in zone_ips:
                if zone_ip.DnsServer:
                    self.graph.node(
                        f"dns_server_{zone_ip.DnsServer.id}",
                        label=f"M: {zone_ip.DnsServer.name}\n",
                    )
                    self.graph.edge(
                        f"dns_zone_{zone_id}",
                        f"dns_server_{zone_ip.DnsServer.id}",
                    )
                else:
                    self.graph.node(
                        f"dns_server_"
                        f'{zone_ip.ZoneIPAddress.address.replace(".", "_")}',
                        label=f"UM: {zone_ip.ZoneIPAddress.address}",
                    )
                    self.graph.edge(
                        f"dns_zone_{zone_id}",
                        f"dns_server_"
                        f'{zone_ip.ZoneIPAddress.address.replace(".", "_")}',
                    )

    def add_view_zones(self, view_id: int):
        """Add all DNS Zones.

        Parameters
        ----------
        view_id
            DNS View Database id.
        """
        query = select(Zone).filter(Zone.dns_view_id == view_id)
        zones = self.db.scalars(query).all()

        for zone in zones:
            self.add_zone(zone.id)

    def add_view_forwarders(self, view_id: int):
        """Map DNS forwarders to view.

        Parameters
        ----------
        view_id: DNS View id
        """
        view_addr = f"dns_view_{view_id}"
        # Get all unique fowarder IPs per view
        # JOIN Servers by their IPs
        # GROUP BY unique forwarder address
        query = (
            select(ZoneIPAddress, DnsServer)
            .join(
                IPAddress,
                IPAddress.address == ZoneIPAddress.address,
                isouter=True,
            )
            .join(DnsServer, DnsServer.id == IPAddress.server_id, isouter=True)
            .filter(
                (Zone.dns_view_id == view_id)
                & (Zone.zone_type == ZoneType.forward)
                & (ZoneIPAddress.zone_id == Zone.id)
            )
            .group_by(ZoneIPAddress.address)
        )

        # Tuples of (ZoneIPAddress, DnsServer)
        forwarders = self.db.execute(query).all()

        for forwarder, server in forwarders:
            if server is None:
                # Option 1 - server does not exist in DB
                fwd_addr = forwarder.address.replace(".", "_")
                fwd_id = f"dns_server_{fwd_addr}"
                self.graph.node(fwd_id, f"UF: {forwarder.address}")
                self.graph.edge(view_addr, fwd_id)
            else:
                # Forwarder server exists in DB
                server_id = server.id
                fwd_addr = f"dns_server_{server_id}"
                label = server.name
                self.graph.node(fwd_addr, label=label)
                self.graph.edge(view_addr, fwd_addr)

        # Add default forwarders
        query = (
            select(DnsView, ViewIPAddress, DnsServer)
            .join(
                IPAddress,
                IPAddress.address == ViewIPAddress.address,
                isouter=True,
            )
            .join(DnsServer, DnsServer.id == IPAddress.server_id, isouter=True)
            .filter(
                (DnsView.id == 1)
                & (ViewIPAddress.address_type == IPType.forwarder)
                & (ViewIPAddress.view_id == DnsView.id)
            )
        )

        view_forwarders = self.db.execute(query).all()
        for forwarder in view_forwarders:
            raise NotImplementedError("View forwarders not implemented")

    def add_edge(self, source: str, destination: str):
        """Edge adding helper.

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
            label=None,
            etype="-->",
            weight=1,
        )
        self.graph.add_edge(edge)


def _server_label(server: DnsServer) -> str:
    """Label a server with its name and service addresses."""
    name = server.name or f"dns_server_{server.id}"
    addresses = [ip.address for ip in server.ip_addresses if ip.address]
    if not addresses:
        return name
    return name + "\n" + "\n".join(addresses)


def _zone_role(zone: Zone) -> str:
    """Return the stored zone role, such as master or slave."""
    zone_type = zone.zone_type
    if hasattr(zone_type, "value"):
        return zone_type.value
    return str(zone_type)


def _add_zones(
    chart: Graph,
    database,
    view_node_id: str,
    view_id: int,
    *,
    authoritative_only: bool,
) -> None:
    """Add zones that belong to one view.

    Parameters
    ----------
    authoritative_only
        When true, include only master and slave zones. When false, include
        every zone stored on the view.
    """
    query = select(Zone).filter(Zone.dns_view_id == view_id)
    if authoritative_only:
        query = query.filter(
            Zone.zone_type.in_((ZoneType.master, ZoneType.slave))
        )
    zones = database.scalars(query).all()
    for zone in zones:
        destination = f"dns_zone_{zone.id}"
        role = _zone_role(zone)
        chart.add_node(
            Node(
                name=f"{role}\n{zone.name or destination}",
                id=destination,
                address=[],
                node_type=NodeType.zone,
            )
        )
        chart.add_edge(
            Edge(
                source=view_node_id,
                destination=destination,
                label=role,
                etype="-->",
                weight=1,
            )
        )
        if role == "forward":
            _add_forward_targets(chart, database, destination, zone.id)


def _add_forward_targets(
    chart: Graph, database, zone_node_id: str, zone_id: int
) -> None:
    """Add one node per forward-target address and an edge from the zone.

    The node id and the label are the address.
    """
    rows = database.scalars(
        select(ZoneIPAddress).filter(ZoneIPAddress.zone_id == zone_id)
    ).all()
    for row in rows:
        address = (row.address or "").strip()
        if not address:
            continue
        chart.add_node(
            Node(
                name=address,
                id=address,
                address=[],
                node_type=NodeType.helper,
            )
        )
        chart.add_edge(
            Edge(
                source=zone_node_id,
                destination=address,
                label=None,
                etype="-->",
                weight=1,
            )
        )


def _add_root_name_servers(chart: Graph, view_node_id: str, view: DnsView) -> None:
    """Draw root name servers when the view sets them."""
    raw = (view.root_name_servers or "").strip()
    if not raw:
        return
    group = f"root_name_servers_{view.id}"
    if raw == "INTERNET":
        chart.add_node(
            Node(
                name="Internet root name servers",
                id=group,
                address=[],
                node_type=NodeType.zone,
            )
        )
        chart.add_edge(
            Edge(
                source=view_node_id,
                destination=group,
                label="root name servers",
                etype="-->",
                weight=1,
            )
        )
        return
    chart.add_node(
        Node(
            name="root name servers",
            id=group,
            address=[],
            node_type=NodeType.zone,
        )
    )
    chart.add_edge(
        Edge(
            source=view_node_id,
            destination=group,
            label="root name servers",
            etype="-->",
            weight=1,
        )
    )
    for index, item in enumerate(raw.split(", ")):
        label = item.strip()
        if not label:
            continue
        name, separator, address = label.partition(" ")
        if separator and address:
            label = f"{name}\n{address}"
        chart.add_node(
            Node(
                name=label,
                id=f"root_ns_{view.id}_{index}",
                address=[],
                node_type=NodeType.helper,
            )
        )
        chart.add_edge(
            Edge(
                source=group,
                destination=f"root_ns_{view.id}_{index}",
                label=None,
                etype="-->",
                weight=1,
            )
        )


def _add_member_forwarding(
    chart: Graph, database, view_node_id: str, view: DnsView
) -> None:
    """Draw member or view default forwarders, and forward-all when set."""
    rows = database.scalars(
        select(ViewIPAddress).filter(
            ViewIPAddress.view_id == view.id,
            ViewIPAddress.address_type == IPType.forwarder,
        )
    ).all()
    addresses = []
    for row in rows:
        address = (row.address or "").strip()
        if address and address not in addresses:
            addresses.append(address)
    source = view_node_id
    if view.forward_only:
        source = f"forward_all_{view.id}"
        chart.add_node(
            Node(
                name="forward all",
                id=source,
                address=[],
                node_type=NodeType.zone,
            )
        )
        chart.add_edge(
            Edge(
                source=view_node_id,
                destination=source,
                label="forward all",
                etype="-->",
                weight=1,
            )
        )
    for address in addresses:
        chart.add_node(
            Node(
                name=address,
                id=address,
                address=[],
                node_type=NodeType.helper,
            )
        )
        chart.add_edge(
            Edge(
                source=source,
                destination=address,
                label=None,
                etype="-->",
                weight=1,
            )
        )


def publish_servers_and_views(
    path: str = "servers-views.dot",
    server_id: Optional[int] = None,
    db=None,
    complete: bool = False,
) -> str:
    """Write one left-to-right DOT graph of servers, views, and zones.

    Parameters
    ----------
    path
        Destination file. The default is ``servers-views.dot``.
    server_id
        When set, only that server and its views are included.
    db
        SQLAlchemy session. The default is the mapper database session.
    complete
        When true, every zone on those views is included. When false, only
        master and slave zones are included.

    Returns
    -------
        The DOT document written to ``path``.
    """
    database = session if db is None else db
    chart = Graph()
    query = select(DnsServer)
    if server_id is not None:
        query = query.filter(DnsServer.id == server_id)
    servers = database.scalars(query).all()
    for server in servers:
        source = f"dns_server_{server.id}"
        chart.add_node(
            Node(
                name=_server_label(server),
                id=source,
                address=[],
                node_type=NodeType.server,
            )
        )
        views = database.scalars(
            select(DnsView).filter(DnsView.server_id == server.id)
        ).all()
        for view in views:
            destination = f"dns_view_{view.id}"
            chart.add_node(
                Node(
                    name=view.name or destination,
                    id=destination,
                    address=[],
                    node_type=NodeType.view,
                )
            )
            chart.add_edge(
                Edge(
                    source=source,
                    destination=destination,
                    label=None,
                    etype="-->",
                    weight=1,
                )
            )
            _add_member_forwarding(chart, database, destination, view)
            _add_root_name_servers(chart, destination, view)
            _add_zones(
                chart,
                database,
                destination,
                view.id,
                authoritative_only=not complete,
            )
    if server_id is None:
        orphans = database.scalars(
            select(DnsView).filter(DnsView.server_id.is_(None))
        ).all()
        for view in orphans:
            destination = f"dns_view_{view.id}"
            chart.add_node(
                Node(
                    name=view.name or destination,
                    id=destination,
                    address=[],
                    node_type=NodeType.view,
                )
            )
            _add_member_forwarding(chart, database, destination, view)
            _add_root_name_servers(chart, destination, view)
            _add_zones(
                chart,
                database,
                destination,
                view.id,
                authoritative_only=not complete,
            )
    chart.render("dot")
    chart.save(path)
    return chart.rendered_graph


def main(argv: Optional[list[str]] = None) -> int:
    """Publish a left-to-right DOT graph of DNS servers and views.

    ``--server_id`` writes the complete graph for one server: every view it
    serves and every zone on those views.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Publish a left-to-right Graphviz DOT graph. "
            "Servers are on the left and views are to their right."
        )
    )
    parser.add_argument(
        "--output",
        default=None,
        help=(
            "DOT file to write "
            "(default: servers-views.dot, or server-<id>.dot)"
        ),
    )
    parser.add_argument(
        "--server_id",
        type=int,
        help=(
            "Write one server, all of its views, and all zones on those views"
        ),
    )
    args = parser.parse_args(argv)
    if args.output:
        path = args.output
    elif args.server_id is not None:
        path = f"server-{args.server_id}.dot"
    else:
        path = "servers-views.dot"
    publish_servers_and_views(
        path,
        args.server_id,
        complete=args.server_id is not None,
    )
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
