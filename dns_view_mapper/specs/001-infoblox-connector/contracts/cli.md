# Contract: Command line

The existing entry point stays `python -m` style invocation of `dns_view_mapper/main.py`.

## Invocation

```text
python main.py --server_type infoblox --config infoblox.local.yaml
```

`--directory` remains required by today's parser for `bind` and `ms`. For `infoblox` it is ignored. The implementation may relax the parser so `--directory` is required only for `bind` and `ms`.

## Arguments

| Argument | Required for Infoblox | Meaning |
| --- | --- | --- |
| `--server_type` | yes | `infoblox`. `bind` and `ms` keep their current behavior. |
| `--config` | yes when type is `infoblox` | Path to the connection file. Default `infoblox.local.yaml` in the working directory. |
| `--directory` | no | Unchanged for the other server types. |

## Results

| Condition | Process result | Chart |
| --- | --- | --- |
| File missing, or host, username, or password empty | Non-zero exit. Message names the missing item and not the secret. | Unchanged. |
| Grid rejects the account or cannot be reached on the opening read | Non-zero exit. Message includes the reason or HTTP status. | Unchanged. |
| Load finishes, including a grid with nothing to import | Zero exit. Summary counts of servers, views, zones, skipped rows, and unassigned views. | Upserts applied. |
| A later page fails | Non-zero exit. Message says the load stopped after a partial write. | Rows already written remain. A later successful run does not duplicate them. |

The summary and any error text must not contain the password or a TSIG key.

## Out of scope

This command does not render the dot or Mermaid chart. Existing report commands read the database after the load.
