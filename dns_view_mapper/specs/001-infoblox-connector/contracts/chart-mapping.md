# Contract: Chart mapping

Inputs are the five collections in [wapi-read.md](./wapi-read.md). Outputs are rows in the existing chart. Identity and the new `zone_format` column are defined in [data-model.md](../data-model.md).

## Server

| Grid | Chart |
| --- | --- |
| `member.host_name` | `DnsServer.name` |
| `member.vip_setting.address` | `IPAddress` on that server |
| `member.ipv6_setting.virtual_ip` when `ipv6_setting.enabled` | `IPAddress` on that server |
| `member:dns.ipv4addr`, `member:dns.ipv6addr` | `IPAddress` on the server with the same host name |
| `member.additional_ip_list` addresses | `IPAddress` on that server |

Gateways, masks, and TSIG material are dropped.

## View

For each `member:dns` with `enable_dns` true, each name in `views` that exists in the `view` collection becomes one `DnsView` on that member's server.

| Grid | Chart |
| --- | --- |
| `view.name` | `DnsView.name` |
| member serving that name | `DnsView.server_id` |
| `match_clients` allow address without `/` | `ViewIPAddress` type `client` |
| `match_clients` allow address with `/` | `ViewNetwork` type `client` |
| `match_destinations` allow address without `/` | `ViewIPAddress` type `destination` |
| `match_destinations` allow address with `/` | `ViewNetwork` type `destination` |
| `forwarders` when `use_forwarders` is true | `ViewIPAddress` type `forwarder` |

A `view` name present in no `member:dns.views` list is counted as unassigned and is not inserted.

## Authoritative zone

Evaluated per imported view whose name equals `zone_auth.view`.

| This member's host name is in | `Zone.zone_type` | `ZoneIPAddress` |
| --- | --- | --- |
| `grid_primary[].name` | `master` | type `master`, this member's service addresses |
| `grid_secondaries[].name` | `slave` | type `master`, addresses of the named grid primaries, then `external_primaries[].address` |
| neither | no row | none |

`Zone.name` is `fqdn`. `Zone.zone_format` is the grid value. `IPV4` and `IPV6` are reverse zones. A zone with neither grid primary nor grid secondary names for any imported member is counted as skipped.

## Forward zone

`Zone.zone_type` is `forward`. `Zone.name` is `fqdn`. `Zone.zone_format` is the grid value.

| `forwarding_servers` | Who receives the zone |
| --- | --- |
| empty | every imported view whose name equals `zone_forward.view` |
| non-empty | imported views of that name whose member host name is in `forwarding_servers[].name` |

Each `forward_to[].address` is a `ZoneIPAddress` of type `forwarder`.

## Idempotency

Repeating a load uses the lookup keys in the data model. It adds children that were not stored. It does not delete a server, view, zone, or address that this run did not see.
