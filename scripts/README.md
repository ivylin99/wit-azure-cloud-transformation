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

Builds the deployment package of each app (runtime files only) and, with `--zip`, the
archive that is deployed to App Service: `build/wit-information.zip` and
`build/wit-registration.zip`, with the app's files at the archive root. Verifies both:
required files present, design-system copies identical, no tests, databases, `instance/`,
`.env` files, keys, logs, backups or caches, and the archive identical to the package
folder. Archives are reproducible; the SHA-256 of each is printed.

```bash
python scripts/package_app.py --output build --zip               # both apps (build/ is git-ignored)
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

## `migrate_sqlite_submission_key.py` (local SQLite only)

Adds the `submission_key` column (database-level duplicate protection) to a development
database created before the Phase 5 preparation. It rebuilds the table in one transaction,
gives existing rows unique `legacy-<reference>` keys and keeps every other value.

```bash
python scripts/migrate_sqlite_submission_key.py --db registration-app/instance/registrations.db --dry-run
python scripts/migrate_sqlite_submission_key.py --db registration-app/instance/registrations.db
```

`--db` is required. A backup (`<file>.backup-<UTC time>`, git-ignored) is written first;
row counts and values are compared before the commit; a second run changes nothing; only
counts and file names are printed. Alternative: stop the app, move the old file aside and
let the app create a new, empty database on its next start. The Azure SQL database is
created new from `database/azure-sql-schema.sql`; nothing is migrated there.

The SQLite and packaging scripts above use only the Python standard library and are tested in `tests/tools/`.

## `validate_arm_templates.py` (in use)

Offline checks of the instructor VM templates in `infrastructure/templates/` (no Azure
access): JSON and template schema, balanced expressions, declared and used parameters and
variables, `dependsOn` targets, and the project rules (no public IP, no inbound allow rule,
required tags, Standard SSD, Canada East, secure parameters, SSH keys only for Ubuntu,
Windows Server 2019 only, non-overlapping address spaces, unmodified Microsoft originals,
example parameter files without secrets). Exit code 1 on any problem. It does not replace
Azure's own validation at publish and deployment time.

```bash
python scripts/validate_arm_templates.py
```

## Azure CLI helpers (planned)

Scripts for later phases, for example creating Template Specs, assigning scoped RBAC
roles and cleaning up demo resources.

Rules for every script:

- No hard-coded subscription IDs, tenant IDs, passwords or keys
- Read values from parameters or environment variables
- Print what will be created or deleted before doing it
