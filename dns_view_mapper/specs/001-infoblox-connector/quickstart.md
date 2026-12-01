# Quickstart: Infoblox Connector

Validation guide for the behaviors in [spec.md](./spec.md). Details of fields and tables are in [data-model.md](./data-model.md) and [contracts/](./contracts/).

## Prerequisites

- Python 3.10 environment used by this repo (`poetry install` from the repository root).
- A writable working directory for the SQLite file.
- For the live check only: a grid account that can read DNS and member objects, and a connection file that is not committed.

## 1. Automated mapping check

Run the Infoblox unit tests. They feed recorded `member`, `member:dns`, `view`, `zone_auth`, and `zone_forward` documents into the mapper and a temporary SQLite database.

```text
cd dns_view_mapper
python -m unittest tests.test_infoblox
```

Expected:

- The test run exits 0.
- A member becomes one server. Its VIP is a server address.
- A view listed on two members becomes two view rows.
- A view listed on nobody is absent, and the skipped count includes it.
- An authoritative zone stores `master` on the primary member and `slave` on the secondary member.
- A zone with `zone_format` `IPV4` keeps that value on the zone row.
- A forward zone stores each `forward_to` address as a forwarder.
- Running the same documents again does not increase server, view, or zone counts.
- The password from the fixture does not appear in the test output.

## 2. Rejected connection leaves the chart alone

Point `--config` at a file that is missing `password`, then at a file whose host is not reachable.

```text
python main.py --server_type infoblox --config /path/to/bad.yaml
```

Expected:

- The process exits non-zero.
- The message names the problem and does not print a password.
- Server, view, and zone counts in the target database are unchanged.

## 3. Live load

Copy `infoblox.yaml.example` to `infoblox.local.yaml` and fill `host`, `username`, and `password`. Leave `database_url` as `sqlite:///database.db` unless this check must use another file.

```text
python main.py --server_type infoblox --config infoblox.local.yaml
python main.py --server_type infoblox --config infoblox.local.yaml
```

Expected on the first run:

- Exit 0.
- The summary counts match the grid: every DNS-enabled member that lists a view has that view, and authoritative and forward zones for those views are present with the roles in [contracts/chart-mapping.md](./contracts/chart-mapping.md).

Expected on the second run:

- Exit 0.
- Counts of servers, views, and zones do not grow.
- `infoblox.local.yaml` is untracked by git.

## 4. Existing sources still run

```text
python main.py --server_type bind --directory /path/to/bind-dumps
python main.py --server_type ms --directory /path/to/ms-dumps
```

Expected: both commands behave as they did before this feature. They do not require `--config`.
