# Ubuntu Server 22.04 LTS instructor VM template

ARM template for a Ubuntu Server 22.04 LTS (Gen2) virtual machine with a private IP in an existing subnet,
no public IP address, a Standard SSD OS disk and Trusted Launch. The administrator signs
in with an SSH public key only; password sign-in is disabled.

| File | Purpose |
|---|---|
| `azuredeploy.json` | Customized template to deploy or publish as a Template Spec |
| `azuredeploy.original.json` | Unmodified Microsoft Quickstart template `vm-simple-linux` (see [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md)), kept for comparison |
| `azuredeploy.parameters.example.json` | Example parameters with placeholders only |

For a local parameter file with real values, copy the example to
`azuredeploy.parameters.local.json`; Git ignores that name. Never commit passwords,
private keys or subnet IDs that contain a subscription ID.

Parameters, network and permission requirements, deployment commands and the list of
changes from the original: [../README.md](../README.md).
