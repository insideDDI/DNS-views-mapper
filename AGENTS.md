<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan
<!-- SPECKIT END -->

## Graph export

Export every DNS server, the views it serves, and the authoritative zones on those views. Run this from `dns_view_mapper` so the command opens `sqlite:///database.db` in that directory. The export reads the database. It does not call the grid.

```bash
cd dns_view_mapper
python graph.py
```

The command writes `servers-views.dot` in the current directory and prints that path. It does not open a viewer. The graph runs left to right: servers are the left column, views are the column to their right, and authoritative zones are the column to the right of the views. Every node is a rectangle. Servers are labeled with the server name and addresses. Authoritative zones are labeled `master` or `slave` plus the zone name. Edges are straight lines. An edge links each server to its views, and each view to its authoritative zones. When a member sets default forwarders, each of its views that does not replace them has an edge to a node labeled with that forwarder address. When the member also sets forward-all (`forward_only`), the view links to a `forward all` node and that node links to the forwarder addresses. When a view sets root name servers, it links to a `root name servers` node and that node links to each custom server, labeled with the server name and address. A view that selects Internet root name servers links to a node labeled `Internet root name servers`. A view that leaves the field empty has no root name server node. Other forward zones are not included in this file. Views with no server stay in the view column.

```bash
python graph.py --output servers-views.dot
python graph.py --server_id 12
python graph.py --server_id 12 --output server-12.dot
```

`--output` sets the DOT file path. `--server_id` is the database id of one `dns_server` row. It writes `server-<id>.dot` unless `--output` is set. That file is the complete graph for that server: every view it serves and every zone on those views, including forward zones. Each forward zone has an edge to a node whose label is the target IP address. The same left-to-right columns are used, with those addresses to the right of the zones.

The export is Graphviz DOT source. Draw it with the `dot` engine. `circo`, `twopi`, `neato`, and `fdp` ignore the left-to-right ranks and draw a circle or a force-directed picture.

```bash
dot -Kdot -Tsvg servers-views.dot -o servers-views.svg
```

## Infoblox authoritative zones

The Infoblox load fetches `zone_auth` and `nsgroup` by default:

```bash
python main.py --server_type infoblox --config infoblox.local.yaml
```

A zone's `ns_group` is the name of an authoritative name-server group. The load reads that group and treats its `grid_primary` members as master for the zone and its `grid_secondaries` as slave. Those roles are stored on the view each of those members serves, and the graph export includes them. A zone that also names `grid_primary` or `grid_secondaries` keeps those members. A group that was not returned does not invent servers. External primaries from the group are stored as master addresses on the slave copy. `ns_group` on a forward zone is not used. A DNS view that sets root name servers stores that setting on the view. Custom servers are stored as the server name and address. Internet root name servers are stored as that choice. A view that does not set the field leaves it empty.
