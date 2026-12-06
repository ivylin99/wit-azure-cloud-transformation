# Ubuntu Server 22.04 LTS instructor VM template

**Status:** prepared and validated locally (Phase 7). Not yet published as a Template
Spec and not deployed.

| File | Purpose |
|---|---|
| `azuredeploy.original.json` | Unmodified Microsoft Quickstart template `vm-simple-linux` (MIT; see [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md)). Kept for comparison, never deployed |
| `azuredeploy.json` | WIT template, published as the Template Spec `template-wit-ubuntu` |
| `azuredeploy.parameters.example.json` | Example parameters with placeholders only |

What it creates (names derive from `vmName`, default `vm-wit-ubuntu`):

- VM `vm-wit-ubuntu`: Ubuntu Server 22.04 LTS, Gen2 (`Canonical`,
  `0001-com-ubuntu-server-jammy`, `22_04-lts-gen2`), Trusted Launch. Default size
  `Standard_D2als_v6`
- SSH public-key authentication only (`disablePasswordAuthentication: true`; the template
  has no password parameter)
- OS disk `vm-wit-ubuntu-osdisk`: Standard SSD (`StandardSSD_LRS`), deleted with the VM
- NIC `vm-wit-ubuntu-nic`: private IP from `snet-instructor` only, deleted with the VM
- No VNet, subnet or NSG of its own: the NIC joins the **existing shared subnet**
  `snet-instructor` (`10.100.5.0/24`) of `vnet-wit-main` (`rg-wit-network`, Canada East), given by the required `subnetId`
  parameter. Inbound filtering is done by the shared `nsg-wit-instructor` (no allow rules;
  explicit deny of SSH/RDP from the internet). Deploying or deleting the VM never changes
  the shared network
- Optional auto-shutdown schedule `shutdown-computevm-vm-wit-ubuntu` (19:00 Mountain time), only
  when `autoShutdownEnabled` is `true` (off by default)
- Guest Attestation extension (Trusted Launch)

There is **no public IP address** and no inbound SSH from the internet. Tags: `Project=WIT`,
`Department=IT`, `Environment=Demo`, `CostCenter=IT`.

Only the **public** key (`.pub`) is entered at deployment time. Private keys are never
stored in this repository; `.gitignore` excludes `id_rsa*`, `id_ed25519*`, `*.pem` and
`*.key`. For a local parameter file with real values, copy the example to
`azuredeploy.parameters.local.json`; Git ignores that name.

Create the shared network first if it does not exist: [deployment guide 8.2](../../../documentation/deployment-guide.md#82-shared-network-vnet-wit-main-and-snet-instructor-in-the-portal).
The subnet resource ID contains the subscription ID: do not commit it.

Changes from the original, and the reason for each: [documentation/template-changes.md](../../../documentation/template-changes.md).
How to publish it as a Template Spec: [deployment-guide.md, section 8.3](../../../documentation/deployment-guide.md#83-publish-the-template-specs-in-the-azure-portal).
