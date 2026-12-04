# Scripts

## `sync_design_tokens.py` (in use)

Copies the shared design-system files (`design-system/tokens.css` and
`design-system/components.css`) into each app's `static/css/` folder, because each app
is deployed on its own.

```bash
python scripts/sync_design_tokens.py          # copy the files
python scripts/sync_design_tokens.py --check  # fail if any copy is out of date (for CI)
```

## Azure CLI helpers (planned)

Scripts for later phases, for example creating Template Specs, assigning scoped RBAC
roles and cleaning up demo resources.

Rules for every script:

- No hard-coded subscription IDs, tenant IDs, passwords or keys
- Read values from parameters or environment variables
- Print what will be created or deleted before doing it
