# Contract: Grid read

The client is a reader. It does not create, update, or delete grid objects.

## Request

```text
GET https://{host}/wapi/{wapi_version}/{object}?_paging=1&_max_results=1000&_return_fields={fields}
Authorization: Basic base64(username:password)
Accept: application/json
```

`{object}` is one of `member`, `member:dns`, `view`, `zone_auth`, `zone_forward`.

The return fields are those listed in [research.md](../research.md). The client follows `_page_id` until a page has no next page.

## Opening read

Before any chart write, the client requests the first page of `member` with `_max_results=1`. That call proves the host, account, and secret.

| Response | Loader |
| --- | --- |
| 200 | Continue. |
| 401 or 403 | Stop. Chart unchanged. |
| Connection error, timeout, or TLS failure | Stop. Chart unchanged. |
| Other 4xx or 5xx | Stop. Chart unchanged. The status is included in the message. |

## Later pages

A non-200 response after the opening read stops the load with a non-zero exit. Rows from earlier pages remain. The password is not included in the message.

## Objects not read

Resource records, hosts, networks, DHCP, name-server group expansion, and any object other than the five collections above.
