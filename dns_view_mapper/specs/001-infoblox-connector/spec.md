# Feature Specification: Infoblox Connector

**Feature Branch**: `2350-add-infoblox-support`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "create an infoblox connector module using https://github.com/infobloxopen/nios-swagger; add config file locally to establish infoblox connection and ensure that infoblox objects for member, view and zone_auth, zone_forward are properly mapped into the graph schema; by default use sqlite database;"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Load a grid into the resolution chart (Priority: P1)

An operator points the mapper at one Infoblox grid with a local connection file and receives the same kind of resolution chart already produced for other DNS sources: each grid member is a server, and each DNS view that member serves sits on that server.

**Why this priority**: Without members and views in the chart, zones have nowhere to attach. This is the smallest result that is still useful.

**Independent Test**: Provide a connection file for a grid that has members and views, run one load, and confirm each member appears once as a server and each view it serves appears once under that server.

**Acceptance Scenarios**:

1. **Given** a local connection file with a reachable grid, **When** the operator runs a load, **Then** every grid member is stored as one DNS server with its name and service addresses.
2. **Given** a member that serves one or more DNS views, **When** the load finishes, **Then** each of those views is stored on that server and named as the grid names it.
3. **Given** a view served by several members, **When** the load finishes, **Then** the chart contains one view per serving member, each attached to its own server.
4. **Given** no connection file, **When** the operator runs a load, **Then** the load stops with a clear reason and the chart is unchanged.

---

### User Story 2 - Place authoritative and forward zones on the right view (Priority: P2)

An operator uses the chart to see, for each view, which names are answered authoritatively and which are forwarded, and to which addresses.

**Why this priority**: The chart's value is the path from a server and view to its zones. Members and views alone do not show resolution.

**Independent Test**: Load a grid that has both authoritative zones and forward zones in a known view, then confirm each zone is under that view with the correct role and the correct related addresses.

**Acceptance Scenarios**:

1. **Given** an authoritative zone in a view that this member serves as primary, **When** the load finishes, **Then** the zone is stored on that view as a primary zone and the member's own service addresses are recorded as its masters.
2. **Given** an authoritative zone in a view that this member serves as secondary, **When** the load finishes, **Then** the zone is stored on that view as a secondary zone and the primary addresses are recorded as its masters.
3. **Given** a forward zone in a view, **When** the load finishes, **Then** the zone is stored on that view as a forwarding zone and each forward-to address is recorded as a forwarder.
4. **Given** an authoritative zone whose name is a reverse namespace, **When** the load finishes, **Then** the zone is still stored on its view and is distinguishable as reverse rather than forward-lookup.
5. **Given** a zone whose view was not imported, **When** the load finishes, **Then** that zone is not attached to a guessed view and the operator is told it was skipped.

---

### User Story 3 - Repeat a load safely (Priority: P3)

An operator runs the load again after the grid changes, or after a failed attempt, and the chart stays consistent: existing servers, views, and zones are updated in place, and nothing already imported is duplicated.

**Why this priority**: Grids are re-read often. A connector that only works once cannot be operated.

**Independent Test**: Load the same grid twice and confirm server, view, and zone counts do not increase. Change one forwarder in the source and load again, and confirm the chart shows the new forwarder without a second copy of the zone.

**Acceptance Scenarios**:

1. **Given** a chart already loaded from a grid, **When** the operator loads that same grid again with no source changes, **Then** the number of servers, views, and zones stays the same.
2. **Given** a forward zone whose forward-to address changed on the grid, **When** the operator loads again, **Then** the chart shows the new forwarder on the existing zone.
3. **Given** a connection that is rejected or unreachable, **When** the operator runs a load, **Then** the load stops with a clear reason and servers, views, and zones already in the chart are left as they were at the start of that run.
4. **Given** a local connection file, **When** any chart or shared report is produced, **Then** the grid account secret from that file does not appear in the chart.

---

### Edge Cases

- A member has no service address. The server is still stored, with an empty address list, and the load continues.
- A view is assigned to no member. It is not invented under an arbitrary server; the load reports it as unassigned.
- An authoritative zone exists, but this member is neither its primary nor its secondary. The zone is not stored on that member's view.
- A forward zone has no forward-to addresses. The zone is stored on its view with an empty forwarder list.
- Two views on different servers share the same name. They stay separate because each view belongs to one server.
- The grid contains no members, views, or zones. The load succeeds and adds nothing.
- The connection file is missing a grid address, account, or secret. The load stops before reading the grid, and the chart is unchanged.
- The same zone name appears in two views. Each view keeps its own zone.
- A later load no longer returns a server, view, or zone that an earlier load stored. The earlier record is left in place.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The operator MUST be able to describe one grid connection in a local file that stays on the machine running the load.
- **FR-002**: The connection file MUST supply the grid address, the account, and the account secret. The load MUST refuse to start when any of those is missing.
- **FR-003**: The account secret MUST be read only from that local file and MUST NOT be written into the chart or into any file intended to be shared.
- **FR-004**: A load MUST read grid members, DNS views, authoritative zones, and forward zones, and MUST ignore other grid object kinds.
- **FR-005**: Each grid member MUST be stored as one DNS server. The server name MUST be the member's host name. Each service address published for that member MUST be stored as an address of that server.
- **FR-006**: Each DNS view MUST be stored on every member that serves it, as one view record per member. The view name in the chart MUST match the grid view name.
- **FR-007**: A view that the grid assigns to no member MUST be reported and MUST NOT be attached to a server that does not serve it.
- **FR-008**: Where the grid publishes match-client or match-destination addresses or networks for a view, those MUST be stored on that view using the chart's existing client and destination roles.
- **FR-009**: Each authoritative zone MUST be stored on the view named by the grid, for each member that serves that view as primary or secondary.
- **FR-010**: When the member is the primary for an authoritative zone, the zone MUST be stored as primary and the member's own service addresses MUST be recorded as its masters.
- **FR-011**: When the member is a secondary for an authoritative zone, the zone MUST be stored as secondary and the published primary addresses MUST be recorded as its masters.
- **FR-012**: An authoritative zone in a reverse namespace MUST remain an authoritative zone on its view and MUST be distinguishable from a forward-lookup zone.
- **FR-013**: Each forward zone MUST be stored on the view named by the grid, as a forwarding zone, for each member that serves that view.
- **FR-014**: Each forward-to address of a forward zone MUST be stored as a forwarder of that zone.
- **FR-015**: A zone whose named view is not among the imported views MUST be skipped, reported, and left unattached.
- **FR-016**: Re-running a load for the same grid MUST update existing servers, views, and zones in place and MUST NOT create a second record for the same server, the same view on that server, or the same zone on that view.
- **FR-017**: A load that cannot open the grid MUST leave the chart unchanged and MUST tell the operator why it stopped.
- **FR-018**: Records already in the chart that the grid no longer returns MUST be left in place.
- **FR-019**: By default, the chart MUST be stored in the mapper's existing local single-file database. A different store MUST be used only when the local connection file names one.
- **FR-020**: Comments and external attributes that the chart has no field for MUST be ignored without failing the load.

### Key Entities *(include if feature involves data)*

- **Grid member**: A DNS server in the grid. Maps to one server in the chart, with its host name and service addresses.
- **DNS view**: A named resolution context. Maps to one chart view per member that serves it. May carry client and destination match lists when the grid publishes them.
- **Authoritative zone**: A zone the grid answers itself, in a named view, either as primary or secondary. Reverse namespaces stay on this entity and are marked reverse. Maps to one zone on the chart view, with master addresses.
- **Forward zone**: A zone the grid sends elsewhere, in a named view, with forward-to addresses. Maps to one forwarding zone on the chart view, with those addresses as forwarders.
- **Connection file**: Local instructions for reaching one grid. Holds the grid address, account, and secret. It is not part of the chart.
- **Resolution chart**: The existing server, view, and zone picture: a server has addresses and views; a view belongs to one server and has zones; a zone is primary, secondary, or forwarding and remembers the related addresses.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An operator can turn one prepared connection file into a chart of that grid in a single run, without typing servers, views, or zones by hand.
- **SC-002**: On a known grid sample, 100% of members appear as servers, 100% of views those members serve appear under the correct server, and 100% of authoritative and forward zones for those views appear under the correct view with the correct role.
- **SC-003**: A second load of an unchanged grid leaves the counts of servers, views, and zones unchanged.
- **SC-004**: When the connection file is missing, incomplete, or rejected, the operator gets a specific failure reason and the counts of servers, views, and zones stay at their pre-run values.
- **SC-005**: In a review of the chart and of files intended to be shared, the grid account secret from the connection file appears zero times.

## Assumptions

- The shapes of member, view, authoritative zone, and forward zone follow the published Infoblox grid object definitions at https://github.com/infobloxopen/nios-swagger. That repository is the contract for which fields are read. It is not a second product to ship.
- Which member serves a view comes from the grid's member DNS assignment. The earlier design note calls this the member DNS parameters. The connector reads that assignment only to attach views to servers.
- A view served by several members becomes several chart views, one per server, because the chart attaches each view to exactly one server.
- The default chart store is the mapper's current local single-file database (SQLite). Operators who need another store name it in the connection file.
- The connection file is created by the operator on the machine that runs the load, is excluded from version control, and is the only place the account secret is kept.
- Existing loads from other DNS sources stay as they are. This feature adds a grid as another source of the same chart.
- Host records, address records, networks, and DHCP are out of scope.
- Zones the grid no longer returns are not deleted on a later load.
- Descriptive fields the chart cannot store, including comments and external attributes, are skipped.
