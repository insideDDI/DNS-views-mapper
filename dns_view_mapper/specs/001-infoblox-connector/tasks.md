---
description: "Task list for the Infoblox connector"
---

# Tasks: Infoblox Connector

**Input**: Design documents from `/specs/001-infoblox-connector/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Included. `quickstart.md` requires `dns_view_mapper/tests/test_infoblox.py` with recorded grid documents. The spec does not ask for test-first delivery. Write each story's tests so they fail, then implement that story.

**Organization**: Tasks are grouped by user story so each story can be implemented and checked on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Package code and tests live under `dns_view_mapper/`
- The sample connection file and `.gitignore` live at the repository root
- Alembic revisions live in `dns_view_mapper/alembic/versions/`
- Paths below are relative to the git repository root

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Package shell and the local connection file the operator keeps off git

- [x] T001 Create the package marker `dns_view_mapper/infoblox/__init__.py`
- [x] T002 [P] Ignore `infoblox.local.yaml` in `.gitignore` at the repository root
- [x] T003 [P] Add the placeholder connection file `infoblox.yaml.example` using the keys in `dns_view_mapper/specs/001-infoblox-connector/contracts/connection-file.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Schema, connection file, and grid reader that every story uses

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 Add nullable `Zone.zone_format` in `dns_view_mapper/models.py` as specified in `dns_view_mapper/specs/001-infoblox-connector/data-model.md`
- [x] T005 Add an Alembic revision that adds `zone.zone_format` in `dns_view_mapper/alembic/versions/`
- [x] T006 [P] Load and validate the connection file in `dns_view_mapper/infoblox/config.py` per `dns_view_mapper/specs/001-infoblox-connector/contracts/connection-file.md`, including a SQLAlchemy session for `database_url` that defaults to `sqlite:///database.db`
- [x] T007 [P] Implement paged WAPI reads and the opening authenticated read in `dns_view_mapper/infoblox/client.py` per `dns_view_mapper/specs/001-infoblox-connector/contracts/wapi-read.md` and the return fields in `dns_view_mapper/specs/001-infoblox-connector/research.md`

**Checkpoint**: A caller can open a SQLite session from a valid file and can read the five object collections. No chart rows are written yet.

---

## Phase 3: User Story 1 - Load a grid into the resolution chart (Priority: P1) 🎯 MVP

**Goal**: Each grid member is one server, and each view that member serves is one view on that server, including match lists and view forwarders.

**Independent Test**: Feed recorded `member`, `member:dns`, and `view` documents into a temporary SQLite file. Each member appears once as a server with its service addresses. A view listed on two members appears twice. A view listed on nobody is absent and counted as unassigned. A missing connection file does not write rows.

### Tests for User Story 1

- [x] T008 [US1] Write failing member and view cases in `dns_view_mapper/tests/test_infoblox.py` for the acceptance scenarios in `dns_view_mapper/specs/001-infoblox-connector/spec.md` User Story 1 and the server and view rows in `dns_view_mapper/specs/001-infoblox-connector/contracts/chart-mapping.md`

### Implementation for User Story 1

- [x] T009 [US1] Map `member` and `member:dns` addresses onto `DnsServer` and `IPAddress` in `dns_view_mapper/infoblox/mapper.py`
- [x] T010 [US1] Map `member:dns.views`, allow match lists, and view forwarders onto `DnsView`, `ViewIPAddress`, and `ViewNetwork` in `dns_view_mapper/infoblox/mapper.py`
- [x] T011 [US1] Run the member and view load for `--server_type infoblox` in `dns_view_mapper/main.py` per `dns_view_mapper/specs/001-infoblox-connector/contracts/cli.md`

**Checkpoint**: User Story 1 is loadable on its own. Zones are not required yet.

---

## Phase 4: User Story 2 - Place authoritative and forward zones on the right view (Priority: P2)

**Goal**: Authoritative zones land on the serving member as primary or secondary, reverse zones keep `zone_format`, and forward zones store forward-to addresses.

**Independent Test**: Using views already stored as in User Story 1, a recorded `zone_auth` becomes `master` on the primary member and `slave` on the secondary member. `zone_format` `IPV4` is stored. A `zone_forward` stores each `forward_to` address as a forwarder. A zone whose view was not imported is skipped.

### Tests for User Story 2

- [x] T012 [US2] Extend `dns_view_mapper/tests/test_infoblox.py` with failing cases for primary, secondary, reverse `zone_format`, skipped zones, and forward zones from `dns_view_mapper/specs/001-infoblox-connector/contracts/chart-mapping.md`

### Implementation for User Story 2

- [x] T013 [US2] Map `zone_auth` onto `Zone` and master `ZoneIPAddress` rows in `dns_view_mapper/infoblox/mapper.py`
- [x] T014 [US2] Map `zone_forward` onto forwarding `Zone` rows and forwarder `ZoneIPAddress` rows in `dns_view_mapper/infoblox/mapper.py`
- [x] T015 [US2] Include authoritative and forward zones in the infoblox path in `dns_view_mapper/main.py`

**Checkpoint**: User Stories 1 and 2 both pass. A second load is not required yet.

---

## Phase 5: User Story 3 - Repeat a load safely (Priority: P3)

**Goal**: The same grid can be loaded again without duplicate servers, views, or zones. A rejected connection writes nothing. Logs and summaries never contain the account secret.

**Independent Test**: Run the same recorded documents twice and confirm server, view, and zone counts stay the same. Change one forwarder and confirm the new address is added on the existing zone while the old address remains. A connection file with an empty password, and a client whose opening read fails, leave counts unchanged and do not print the password.

### Tests for User Story 3

- [x] T016 [US3] Extend `dns_view_mapper/tests/test_infoblox.py` with failing cases for a second load, an added forwarder, a missing password, and a failed opening read from `dns_view_mapper/specs/001-infoblox-connector/quickstart.md`

### Implementation for User Story 3

- [x] T017 [US3] Return before any chart write when the connection file is incomplete or the opening read fails in `dns_view_mapper/infoblox/client.py` and `dns_view_mapper/infoblox/mapper.py`
- [x] T018 [US3] Upsert servers, views, and zones by the lookup keys in `dns_view_mapper/specs/001-infoblox-connector/data-model.md` without deleting rows this run did not see, in `dns_view_mapper/infoblox/mapper.py`
- [x] T019 [US3] Print server, view, zone, skipped, and unassigned counts, and keep passwords and TSIG values out of logs and errors, in `dns_view_mapper/main.py`

**Checkpoint**: All three stories pass against recorded documents.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Keep the existing loaders working and run the validation guide

- [x] T020 [P] Leave `--server_type bind` and `--server_type ms` behavior unchanged in `dns_view_mapper/main.py`
- [x] T021 Run the automated and rejected-connection checks in `dns_view_mapper/specs/001-infoblox-connector/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup. Blocks all user stories
- **User Story 1 (Phase 3)**: Depends on Foundational. No dependency on later stories
- **User Story 2 (Phase 4)**: Depends on Foundational and on the view rows produced by User Story 1
- **User Story 3 (Phase 5)**: Depends on the mapper and CLI paths from User Stories 1 and 2, because it checks repeat loads and failed connections of that same path
- **Polish (Phase 6)**: Depends on the stories being present

### User Story Dependencies

- **User Story 1 (P1)**: Starts after Foundational. Delivers the MVP
- **User Story 2 (P2)**: Starts after User Story 1. Zones attach to views that story creates
- **User Story 3 (P3)**: Starts after User Story 2. It does not add a new object kind. It locks idempotency and the failure path

### Within Each User Story

- The story test in `dns_view_mapper/tests/test_infoblox.py` comes before the mapper changes for that story
- Mapper changes in `dns_view_mapper/infoblox/mapper.py` come before the `dns_view_mapper/main.py` wiring for that story
- Do not start the next story's edits to `mapper.py` until the current story's test passes

### Parallel Opportunities

- T002 and T003 can run together
- T006 and T007 can run together, and either can run beside T004. T005 follows T004
- T009, T010, T013, T014, and T018 all edit `dns_view_mapper/infoblox/mapper.py`, so they stay sequential
- T008, T012, and T016 all edit `dns_view_mapper/tests/test_infoblox.py`, so they stay sequential
- User Stories 2 and 3 are not parallel with User Story 1. They share those two files

---

## Parallel Example: Foundational

```bash
# Different files, after T001:
Task: "T006 Load and validate the connection file in dns_view_mapper/infoblox/config.py"
Task: "T007 Implement paged WAPI reads in dns_view_mapper/infoblox/client.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 and Phase 2
2. Complete Phase 3
3. Stop and run `python -m unittest tests.test_infoblox` from `dns_view_mapper/`
4. Members and views are in the chart. Zones can wait

### Incremental Delivery

1. Setup and foundation
2. User Story 1: servers and views
3. User Story 2: authoritative and forward zones
4. User Story 3: repeat loads and rejected connections
5. Phase 6: existing `bind` and `ms` commands, then `quickstart.md`

### Sequential Story Strategy

One implementer should take the stories in order. The mapper and the test module are single files, so splitting US1, US2, and US3 across people would conflict.

---

## Notes

- [P] tasks touch different files
- User-story tasks carry US1, US2, or US3
- Setup and foundational tasks do not
- The constitution at `.specify/memory/constitution.md` is still the blank template, so it adds no tasks
- Do not store the connection-file password or TSIG key material
- Commit after each phase if you want review points. This command does not commit
