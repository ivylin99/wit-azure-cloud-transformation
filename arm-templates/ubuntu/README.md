# Ubuntu Server 22.04 LTS instructor VM template

**Status: planned. No template added yet.**

Planned contents:

- `azuredeploy.json`: Microsoft-derived ARM template (source recorded in
  `documentation/template-changes.md`)
- `azuredeploy.parameters.example.json`: example parameters with no secrets

Planned resource names: template spec `template-wit-ubuntu`, VM `vm-wit-ubuntu`,
resource group `rg-wit-instructor`. SSH public-key authentication only. Private
keys are never stored in this repository.
