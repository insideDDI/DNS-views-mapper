<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan
<!-- SPECKIT END -->

## Graph export

Export every DNS server and the views it serves from the local SQLite database. Run this from `dns_view_mapper` so the command opens `sqlite:///database.db` in that directory.

```bash
cd dns_view_mapper
python graph.py
```

The command writes `servers-views.dot` in the current directory and prints that path. It does not open a viewer. Servers are boxes labeled with the server name and addresses. Views are ellipses. An edge links each server to the views it serves. Views with no server are included.

```bash
python graph.py --output servers-views.dot
python graph.py --server_id 12 --output server-12.dot
```

`--output` sets the DOT file path. `--server_id` limits the file to one server and its views.

The export is Graphviz DOT source. Drawing a picture needs the Graphviz `dot` binary:

```bash
dot -Tsvg servers-views.dot -o servers-views.svg
```
