# Research: Infoblox Connector

## Decision: Treat nios-swagger as the field contract, not as a dependency

**Rationale**: [infobloxopen/nios-swagger](https://github.com/infobloxopen/nios-swagger) publishes OpenAPI 3.0 files under `swagger-ui/openspec/`. The newest set in that repository is v2.15 (`/wapi/v2.15`). It is generated documentation. It does not ship a Python client. Generating a client from `dns.json` (about 1.5 MB) and `grid.json` (about 1.2 MB) would pull in hundreds of unused objects.

**Alternatives considered**: Import a generated SDK (rejected: the spec only needs five collections). Vendor the OpenAPI files (rejected: the connector needs a short return-field list, not the whole document). Call an unofficial Infoblox SDK (rejected: the requested contract is the published OpenAPI).

## Decision: Read five collections with a small standard-library client

**Rationale**: The chart needs `member`, `member:dns`, `view`, `zone_auth`, and `zone_forward`. The client sends HTTP basic authentication to `https://{host}/wapi/{version}/{object}`, asks only for the fields below, and follows WAPI paging (`_paging=1`, `_max_results`, `_page_id`). TLS verification is on unless the connection file turns it off. The standard library is enough, and the package list in `pyproject.toml` stays unchanged.

**Return fields**:

| Object | Fields |
| --- | --- |
| `member` | `host_name`, `vip_setting`, `ipv6_setting`, `additional_ip_list` |
| `member:dns` | `host_name`, `ipv4addr`, `ipv6addr`, `enable_dns`, `views` |
| `view` | `name`, `is_default`, `disable`, `match_clients`, `match_destinations`, `use_forwarders`, `forwarders` |
| `zone_auth` | `fqdn`, `view`, `zone_format`, `disable`, `grid_primary`, `grid_secondaries`, `external_primaries` |
| `zone_forward` | `fqdn`, `view`, `zone_format`, `disable`, `forward_to`, `forwarding_servers` |

**Alternatives considered**: `requests` (rejected for this repo: no current dependency, and the call shape is a GET with basic auth). The nios-swagger CORS proxy (rejected: that proxy is for a browser, not for this loader).

## Decision: A view is attached through `member:dns.views`

**Rationale**: In the v2.15 schema, `member:dns.views` is "the list of views associated with this member." `view` itself has no member list. A member with `enable_dns` false gets no chart views. A DNS view that appears in no `member:dns.views` list is reported as unassigned and is not stored. A view name listed for several members becomes one `DnsView` per member, because `DnsView.server_id` points at one server.

**Alternatives considered**: Attach every view to every member (rejected: the schema already publishes the association). Read only `view` and leave `server_id` empty (rejected: the chart requires a server).

## Decision: Primary and secondary come from the member's name on the zone

**Rationale**: `zone_auth.grid_primary[].name` and `zone_auth.grid_secondaries[].name` are grid member host names. When that name is the member being written, and that member's `views` list contains the zone's view:

- primary → `ZoneType.master`, and `ZoneIPAddress` rows of type `master` are the member's own service addresses
- secondary → `ZoneType.slave`, and `master` addresses are the service addresses of the named grid primaries, plus `external_primaries[].address` when no grid primary address is known

A member that is neither primary nor secondary for that zone does not receive a zone row. `ns_group` is not expanded in this version. A zone that exists only through a name-server group, with empty `grid_primary` and `grid_secondaries`, is reported as unassigned and skipped.

**Alternatives considered**: Store one zone per view regardless of which member serves it (rejected: the chart hangs every zone off a view that belongs to one server). Treat every authoritative zone as `master` (rejected: secondaries would be mislabeled).

## Decision: Forward zones follow `forwarding_servers`, then the view's members

**Rationale**: `zone_forward.forwarding_servers[].name` names the members that forward the domain. When that list is present, only those members that also serve the zone's view get a `ZoneType.forward` row. When the list is empty, every DNS-enabled member that serves the view gets the row. `forward_to[].address` becomes `ZoneIPAddress` of type `forwarder`. `forward_to[].tsig_key` is ignored.

**Alternatives considered**: Always attach the forward zone to every member (rejected: the schema names the forwarding members). Store the forwarder name without the address (rejected: the chart's forwarder row is an address).

## Decision: Persist `zone_format` so reverse zones stay distinguishable

**Rationale**: `zone_format` is `FORWARD`, `IPV4`, or `IPV6`. A reverse zone's `fqdn` is often `address/cidr`, not an `in-addr.arpa` name, so the name alone does not satisfy the requirement. `ZoneType` stays `master`, `slave`, `forward`, or `hint`. A new nullable `Zone.zone_format` column stores the NIOS value. Existing BIND and Windows rows leave it null. `IPV4` and `IPV6` are the reverse marker. `FORWARD` is an ordinary lookup name.

**Alternatives considered**: A new `ZoneType.reverse` (rejected: primary versus secondary would be lost). Encode reverse only in the name (rejected: CIDR-form reverse names would look like forward names).

## Decision: Match lists and view forwarders reuse the current address rows

**Rationale**: `view.match_clients` and `view.match_destinations` entries have an `address` and a `permission`. An address without `/` becomes `ViewIPAddress`. An address with `/` becomes `ViewNetwork`, with `network_start` and `network_end` filled the same way the BIND loader does. `permission` other than allow is skipped and counted, because the chart has no deny role. When `view.use_forwarders` is true, each `view.forwarders` string becomes `ViewIPAddress` with `IPType.forwarder`, which is the row the Windows loader already uses for view forwarders.

**Alternatives considered**: New tables for match lists (rejected: the chart already has these rows). Store deny entries with a new type (rejected: the spec does not ask for a deny role, and the enum has no such value).

## Decision: Member service addresses are the LAN VIP, enabled IPv6 VIP, DNS listener addresses, and additional interface addresses

**Rationale**: `member.vip_setting.address` and, when `ipv6_setting.enabled` is true, `ipv6_setting.virtual_ip` are the member's service addresses. `member:dns.ipv4addr` and `ipv6addr` are added when present. `additional_ip_list` addresses are added as further server addresses. Gateways and subnet masks are not addresses of the server. IPv4 keeps `address_int` as the integer form. IPv6 stores `address_int` as 0, matching `create_or_update_server` in `main.py`. A member with no address is still stored.

**Alternatives considered**: Use only `member:dns` addresses (rejected: a member can exist before those fields are filled). Use `node_info` hardware addresses (rejected: those are not the DNS service addresses).

## Decision: Identity and updates follow the existing upserts, and missing rows are kept

**Rationale**: `DnsServer` is found by name. `DnsView` is found by `(server_id, name)`. `Zone` is found by `(dns_view_id, zone_type, name)`. `IPAddress`, `ViewIPAddress`, `ViewNetwork`, and `ZoneIPAddress` are inserted when that address is absent and left in place when a later load does not repeat them. This matches the spec rule that a later load does not delete rows the grid no longer returns. Disabled views and zones are still imported. The chart has no disabled flag, so the load counts them and does not drop them.

**Alternatives considered**: Delete and replace the grid's rows on each run (rejected: the spec says absent records stay). Skip `disable: true` objects (rejected: the spec requires each returned zone to be stored).

## Decision: Prove the connection before the first write

**Rationale**: The loader reads the connection file, checks that host, username, and password are present, then performs one small authenticated read. Any failure in that step exits before a session write. A failure while paging later can leave rows from pages already committed. Those rows match the upsert keys, so the next successful run continues without duplicates. The operator sees the HTTP status or the reason the file was rejected, and not the password.

**Alternatives considered**: One database transaction for the whole grid (rejected: a multi-thousand-zone load held in one SQLite transaction is unnecessary for this tool, and the spec allows a rerun to finish a partial load).

## Decision: Default database URL stays `sqlite:///database.db`

**Rationale**: `models.py` already opens that URL at import. The connection file may set `database_url`. When it does, the loader uses that URL instead of the module default. The sample file committed to git has placeholders only. The real file name `infoblox.local.yaml` is added to `.gitignore`.

**Alternatives considered**: A second SQLite file only for Infoblox (rejected: the spec says the default store is the mapper's existing database, so one chart can hold every source).
