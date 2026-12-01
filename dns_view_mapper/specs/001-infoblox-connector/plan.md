# Implementation Plan: Infoblox Connector

**Branch**: `2350-add-infoblox-support` | **Date**: 2026-12-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-infoblox-connector/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

An operator loads one Infoblox grid into the mapper's existing resolution chart. A local file supplies the grid address and account secret. The connector reads members, the DNS service on each member, DNS views, authoritative zones, and forward zones over the grid's HTTP API, then writes servers, views, and zones through the same database records the BIND and Windows loaders already use. A second load updates those records in place. A connection that never opens leaves the chart unchanged.

The field list is taken from the published NIOS OpenAPI 2.15 documents in [infobloxopen/nios-swagger](https://github.com/infobloxopen/nios-swagger) (`grid.json` for `member` and `member:dns`, `dns.json` for `view`, `zone_auth`, and `zone_forward`). The repository is a field contract, not a library the program imports. Research for that choice, for view-to-member assignment, and for how reverse zones stay distinguishable is in [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.10, matching `pyproject.toml` (`python = "^3.10"`)

**Primary Dependencies**: Existing SQLAlchemy 2, Alembic, and pydantic 1. The HTTP calls use the Python standard library so this feature does not add a package. Object fields are fixed to NIOS WAPI 2.15 as published in nios-swagger. The operator can name an older or newer WAPI version in the connection file.

**Storage**: SQLite file `sqlite:///database.db`, the engine already created in `dns_view_mapper/models.py`. The connection file may name another SQLAlchemy URL. New installs pick up a new nullable `zone_format` column through `create_all`. Existing files get it from one Alembic revision.

**Testing**: `unittest`, the style already used in `dns_view_mapper/tests/`. The mapper is tested with recorded grid responses and a temporary SQLite file. No live grid is required for the automated tests.

**Target Platform**: Linux command line, the same host that already runs the mapper.

**Project Type**: CLI module inside the existing `dns_view_mapper` package.

**Performance Goals**: One grid load completes for a few hundred members and several thousand zones in a single run. Each object type is read with paging and a fixed `_return_fields` list. The load is not a concurrent service.

**Constraints**: The account secret stays in the local connection file and is excluded from git. The load does not delete chart rows the grid no longer returns. BIND and Windows imports keep their current commands. TSIG secrets on match lists and forwarders are not stored. A failed opening connection writes nothing.

**Scale/Scope**: One grid per run. Five object collections: `member`, `member:dns`, `view`, `zone_auth`, `zone_forward`. No resource records, hosts, networks, or DHCP.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` is still the blank template. It names no adopted principle, so there is no gate to violate and no waiver to record.

Post-design re-check: the design adds one nullable column and one package beside the existing loaders. It reuses `DnsServer`, `DnsView`, `Zone`, `IPAddress`, `ViewIPAddress`, `ViewNetwork`, and `ZoneIPAddress`. No extra service, repository layer, or generated client was introduced. The gate still passes.

## Project Structure

### Documentation (this feature)

```text
specs/001-infoblox-connector/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   ├── connection-file.md
│   ├── wapi-read.md
│   └── chart-mapping.md
└── tasks.md              # created later by /speckit-tasks
```

### Source Code (repository root)

```text
dns_view_mapper/
├── main.py                         # add --server_type infoblox
├── models.py                       # Zone.zone_format
├── infoblox/
│   ├── __init__.py
│   ├── config.py                   # local connection file
│   ├── client.py                   # paged WAPI reads
│   └── mapper.py                   # grid objects to chart rows
├── alembic/versions/               # revision for zone_format
└── tests/
    └── test_infoblox.py

infoblox.yaml.example               # committed sample, no secret
```

**Structure Decision**: Keep the feature inside the existing package. `infoblox/` owns the grid read and the mapping. `main.py` only selects it. The chart tables stay the system of record, with `zone_format` added so an authoritative reverse zone is not stored as an ordinary forward-lookup name.

## Complexity Tracking

No constitution violations. This section is empty.
