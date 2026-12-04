# Scripts

## `sync_design_tokens.py` (in use)

Copies the shared design-system files (`design-system/tokens.css` and
`design-system/components.css`) into each app's `static/css/` folder, because each app
is deployed on its own.

```bash
python scripts/sync_design_tokens.py          # copy the files
python scripts/sync_design_tokens.py --check  # fail if any copy is out of date (for CI)
```

## `package_app.py` (in use)

Builds the deployment package of each app (runtime files only) and verifies it: required
files present, design-system copies identical, no tests, databases, `instance/`, `.env`
files, keys or caches.

```bash
python scripts/package_app.py --output build                     # both apps (build/ is git-ignored)
python scripts/package_app.py registration-app --output build --zip
```

## `inspect_sqlite.py` (in use)

Read-only view of the local registration database: tables, schema, count, and optionally
the latest references and timestamps. Never prints names or emails; never creates or
changes a database.

```bash
python scripts/inspect_sqlite.py
python scripts/inspect_sqlite.py --recent 5
python scripts/inspect_sqlite.py --db path/to/other.db
```

Both scripts use only the Python standard library and are tested in `tests/tools/`.

## Azure CLI helpers (planned)

Scripts for later phases, for example creating Template Specs, assigning scoped RBAC
roles and cleaning up demo resources.

Rules for every script:

- No hard-coded subscription IDs, tenant IDs, passwords or keys
- Read values from parameters or environment variables
- Print what will be created or deleted before doing it
