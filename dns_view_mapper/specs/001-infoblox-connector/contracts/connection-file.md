# Contract: Connection file

The operator keeps this file on the machine that runs the load. The committed sample is `infoblox.yaml.example` and contains placeholders. The working file is `infoblox.local.yaml`. Implementation adds that name to `.gitignore`.

## Format

YAML. Unknown keys are ignored. A key present and empty is treated as missing.

| Key | Required | Default | Meaning |
| --- | --- | --- | --- |
| `host` | yes | none | Grid address, without a path. A scheme in the value is rejected so the client always uses HTTPS. |
| `username` | yes | none | Grid account. |
| `password` | yes | none | Grid account secret. |
| `wapi_version` | no | `2.15` | Path segment in `/wapi/{version}/`. |
| `verify_ssl` | no | `true` | When false, TLS certificate checks are disabled for this load only. |
| `database_url` | no | `sqlite:///database.db` | SQLAlchemy URL passed to the existing models. |

## Example

```yaml
host: grid.example.com
username: mapper
password: replace-me
wapi_version: "2.15"
verify_ssl: true
database_url: sqlite:///database.db
```

## Rules

- The password is read from this file only.
- The loader does not copy this file into the chart, the log, or the summary.
- `database_url` defaults to the mapper's current SQLite file so one chart holds every DNS source.
- A relative SQLite path is relative to the process working directory, matching the current `models.py` engine.
