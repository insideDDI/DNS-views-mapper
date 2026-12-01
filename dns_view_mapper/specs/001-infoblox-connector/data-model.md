# Data Model: Infoblox Connector

The chart tables stay those in `dns_view_mapper/models.py`. This feature adds one column and defines how grid objects fill the existing rows. Field-level rules are also in [contracts/chart-mapping.md](./contracts/chart-mapping.md).

## Zone.zone_format (new)

| Field | Type | Rules |
| --- | --- | --- |
| `zone_format` | string, nullable | `FORWARD`, `IPV4`, or `IPV6`. Null on rows written by the BIND and Windows loaders. `IPV4` and `IPV6` mark a reverse authoritative zone. |

No other table or enum value is added. `ZoneType` remains `master`, `slave`, `forward`, `hint`.

## DnsServer

One row per grid member.

| Chart field | Source | Rules |
| --- | --- | --- |
| `name` | `member.host_name` | Required. Lookup key. A member with an empty host name is skipped and counted. |
| `ip_addresses` | VIP, enabled IPv6 virtual IP, `member:dns` listener addresses, additional interface addresses | Missing addresses are allowed. The server row is still created. Duplicate addresses on the same server are stored once. |

A member with `member:dns.enable_dns` false is still a server. It receives no views.

## IPAddress

| Chart field | Source | Rules |
| --- | --- | --- |
| `address` | string form of the service address | Unique per server together with `server_id`. |
| `address_int` | IPv4 integer, or `0` for IPv6 | Same rule as `ConfigLoader.create_or_update_server`. |
| `server_id` | parent server | Required. |

## DnsView

One row per (`member`, view name) pair where the member's `member:dns.views` contains that name and `enable_dns` is true.

| Chart field | Source | Rules |
| --- | --- | --- |
| `name` | `view.name` | Lookup key together with `server_id`. |
| `server_id` | the member's `DnsServer.id` | Required. |

A grid view listed on no DNS member is not inserted. The load reports it as unassigned.

`view.disable` does not drop the row. The chart cannot store that flag.

## ViewIPAddress and ViewNetwork

From `view.match_clients`, `view.match_destinations`, and, when `view.use_forwarders` is true, `view.forwarders`.

| Chart field | Source | Rules |
| --- | --- | --- |
| `address` | match entry `address`, or a view forwarder string | Entries whose `permission` is not allow are skipped. |
| `address_type` | `client`, `destination`, or `forwarder` | Clients come from `match_clients`. Destinations come from `match_destinations`. Forwarders come from `view.forwarders`. |
| `view_id` | parent view | Required. |
| `network_start`, `network_end` | parsed network bounds | Set only on `ViewNetwork`, when the address contains `/`. |

TSIG fields on a match entry are not stored.

## Zone

| Chart field | Source | Rules |
| --- | --- | --- |
| `name` | `fqdn` | Lookup key together with `dns_view_id` and `zone_type`. |
| `dns_view_id` | the chart view for this member and `zone.view` | If that view was not imported, the zone is skipped and counted. |
| `zone_type` | role of this member | `master` when this member is in `grid_primary`. `slave` when this member is in `grid_secondaries`. `forward` for a forward zone this member forwards. |
| `zone_format` | `zone_format` | `FORWARD`, `IPV4`, or `IPV6`. |

A zone whose `view` name is missing from the imported views is skipped. An authoritative zone for which this member is neither primary nor secondary is not stored on that member. A forward zone with an empty `forwarding_servers` list is stored for every imported view of that name. A forward zone with a non-empty `forwarding_servers` list is stored only for the named members.

Disabled zones are stored. The chart cannot show the disabled flag.

## ZoneIPAddress

| Chart field | Source | Rules |
| --- | --- | --- |
| `address` | master or forwarder address | For `master` zones, this member's service addresses. For `slave` zones, grid-primary service addresses and `external_primaries[].address`. For `forward` zones, `forward_to[].address`. |
| `type` | `IPType.master` or `IPType.forwarder` | Masters use `master`. Forward-to addresses use `forwarder`. |
| `zone_id` | parent zone | Required. |

An address already stored for that zone is left as it is. An address absent on a later load is not deleted. TSIG key material is not stored.

## Connection file (not a chart entity)

Held only on the operator's machine. See [contracts/connection-file.md](./contracts/connection-file.md). It is not written into SQLite.

## State transitions

Rows are created or found. They are not removed by this feature.

1. Connection file is rejected or the first authenticated read fails: no chart change.
2. A page is stored: matching rows exist or are inserted.
3. The same grid is loaded again: the same keys are found, missing children stay, new children are added.
4. The grid no longer returns a server, view, or zone: the old row remains.

## Validation

- Host, username, and password are present before any grid call.
- Member host name is non-empty before insert.
- Zone `fqdn` and `view` are present before insert.
- `zone_format` outside `FORWARD`, `IPV4`, and `IPV6` is reported and stored as null rather than failing the load.
- Network strings that do not parse are counted and skipped. The rest of the view is kept.
- Secrets from the connection file and TSIG fields are not written to the chart or the log.
