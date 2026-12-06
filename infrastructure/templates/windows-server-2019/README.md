# Windows Server 2019 instructor VM template

**Status:** prepared and validated locally (Phase 7). Not yet published as a Template
Spec and not deployed.

| File | Purpose |
|---|---|
| `azuredeploy.original.json` | Unmodified Microsoft Quickstart template `vm-simple-windows` (MIT; see [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md)). Kept for comparison, never deployed |
| `azuredeploy.json` | WIT template, published as the Template Spec `template-wit-win2019` |
| `azuredeploy.parameters.example.json` | Example parameters without secrets. The password is entered at deployment time |

What it creates (names derive from `vmName`, default `vm-wit-win2019`):

- VM `vm-wit-win2019`: Windows Server 2019 Datacenter, Gen2 (`2019-datacenter-gensecond`),
  Trusted Launch. Default size `Standard_D2als_v6`
- OS disk `vm-wit-win2019-osdisk`: Standard SSD (`StandardSSD_LRS`), deleted with the VM
- NIC `vm-wit-win2019-nic`: private IP from `snet-instructor` only, deleted with the VM
- No VNet, subnet or NSG of its own: the NIC joins the **existing shared subnet**
  `snet-instructor` (`10.100.5.0/24`) of `vnet-wit-main` (`rg-wit-network`, Canada East), given by the required `subnetId`
  parameter. Inbound filtering is done by the shared `nsg-wit-instructor` (no allow rules;
  explicit deny of RDP/SSH from the internet). Deploying or deleting the VM never changes
  the shared network
- Optional auto-shutdown schedule `shutdown-computevm-vm-wit-win2019` (19:00 Mountain time), only
  when `autoShutdownEnabled` is `true` (off by default)
- Guest Attestation extension (Trusted Launch)

There is **no public IP address** and no inbound RDP from the internet. Tags: `Project=WIT`,
`Department=IT`, `Environment=Demo`, `CostCenter=IT`.

Admin passwords are entered at deployment time and never stored in this repository. For a
local parameter file with real values, copy the example to
`azuredeploy.parameters.local.json`; Git ignores that name.

Create the shared network first if it does not exist: [deployment guide 8.2](../../../documentation/deployment-guide.md#82-shared-network-vnet-wit-main-and-snet-instructor-in-the-portal).
The subnet resource ID contains the subscription ID: do not commit it.

Changes from the original, and the reason for each: [documentation/template-changes.md](../../../documentation/template-changes.md).
How to publish it as a Template Spec: [deployment-guide.md, section 8.3](../../../documentation/deployment-guide.md#83-publish-the-template-specs-in-the-azure-portal).
