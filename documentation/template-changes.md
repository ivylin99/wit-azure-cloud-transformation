# Template Change Record

Required by the group report (Section 7): the original Microsoft source and every change
made to each instructor VM template, with its purpose.

> **Status (Phase 7, local):** both templates are customized and validated offline. They
> have **not** been published as Template Specs or deployed, and Azure has not validated
> them yet. No Azure resources were created for this work. Demonstration region: **Canada East**;
> shared network in **`rg-wit-network`**; default size **`Standard_D2als_v6`** (subject to price
> confirmation); auto-shutdown optional, off by default.

| Template Spec | Customized template | Original source (unmodified copy kept) | Status |
|---|---|---|---|
| `template-wit-win2019` | [`windows-server-2019/azuredeploy.json`](../infrastructure/templates/windows-server-2019/azuredeploy.json) | Azure Quickstart Templates `quickstarts/microsoft.compute/vm-simple-windows/azuredeploy.json`, commit `7dd2f0888fb542094676bb4939119e79a156292e` → `azuredeploy.original.json` | Validated locally; not published |
| `template-wit-ubuntu` | [`ubuntu-2204/azuredeploy.json`](../infrastructure/templates/ubuntu-2204/azuredeploy.json) | Azure Quickstart Templates `quickstarts/microsoft.compute/vm-simple-linux/azuredeploy.json`, commit `39628293ee6cc2833293c09ff1a19129916dedb6` → `azuredeploy.original.json` | Validated locally; not published |

**Source and licence.** Both originals come from
[Azure/azure-quickstart-templates](https://github.com/Azure/azure-quickstart-templates)
(MIT License, Copyright (c) 2015 Microsoft Azure). The `azuredeploy.original.json` files
are byte-identical to the upstream files at the commits above (SHA-256
`1b2ede07…0307` Windows, `1fd87a12…7b33` Ubuntu, checked by the tests). The MIT notice is
kept in [infrastructure/templates/THIRD-PARTY-NOTICES.md](../infrastructure/templates/THIRD-PARTY-NOTICES.md),
and each customized template names its source, commit and licence in `metadata.source`.

## Changes and their purpose

W = Windows template, U = Ubuntu template.

### Security and exposure

| # | Template | Original | Change | Purpose and security benefit |
|---|---|---|---|---|
| S1 | W, U | Public IP address resource (W: `myPublicIP`, Standard, static; U: `<vm>PublicIP`, Basic, dynamic) with a DNS label; parameters `publicIpName`, `publicIPAllocationMethod`, `publicIpSku`, `dnsLabelPrefix` | Removed the resource, the four parameters, the NIC's `publicIPAddress` association and the outputs `hostname` / `sshCommand` | The VM has no internet-reachable address: RDP and SSH cannot be brute-forced or exploited from the internet. Also removes the public IP charge |
| S2 | W, U | Per-template NSG with a rule allowing inbound TCP 3389 (W) / 22 (U) from `*` (any source) | NSG and its allow rule removed from both templates. Inbound filtering is done by the shared **`nsg-wit-instructor`** on `snet-instructor` (no allow rule; explicit `Deny-Internet-RDP-SSH-Inbound` for 22 and 3389 from the `Internet` service tag, priority 4000), created once in the portal | No rule allows inbound traffic. One NSG for all instructor VMs, managed with the network rather than with each VM, so a VM deployment cannot open a port |
| S3 | U | `authenticationType` defaulted to **`password`**; `adminPasswordOrKey` accepted a password or a key; `linuxConfiguration` only applied for keys | Removed `authenticationType` and `adminPasswordOrKey`. New required `adminPublicKey`. `linuxConfiguration` always applies: `disablePasswordAuthentication: true`, key in `~/.ssh/authorized_keys`; `osProfile` has no `adminPassword` | SSH public-key authentication only: no password to guess or reuse. The private key never leaves the instructor's computer |
| S4 | W | `adminPassword` securestring, min. 12 | Kept as `securestring` (no default), min. 12; added max. 123. `adminUsername` stays without a default (max. 20) | No credential is stored in the template, the repository or a parameter file. The password is typed at deployment time and is not shown in the deployment history |
| S5 | W, U | Each template created its own VNet, subnet and NSG (W: subnet-level NSG; U: NIC- and subnet-level) | Both templates create **no** VNet, subnet or NSG. The NIC joins the existing subnet given by the new required parameter **`subnetId`** (resource ID of `snet-instructor` in `vnet-wit-main`; no default, so no subscription ID is hard-coded) | Aligns with the WIT V4 group report's network (`vnet-wit-main`). Deploying or deleting a VM cannot modify or delete the shared network: the template does not declare it, and only the VM's own NIC and OS disk are deleted with the VM |
| S6 | W, U | Subnet outbound behaviour left to the platform default | No subnet settings in the templates. Outbound access is a property of `snet-instructor`, chosen when the subnet is created (portal option *Enable private subnet*) | Network-wide decision made once, not per VM (see limitations) |
| S7 | W, U | Trusted Launch (Secure Boot, vTPM) and the Guest Attestation extension | **Kept** unchanged (API version updated) | Protects the boot chain against rootkits and boot kits |
| S8 | W | Storage account `bootdiags<hash>` for boot diagnostics | Removed. Boot diagnostics use Azure-managed storage (`bootDiagnostics.enabled: true`, no `storageUri`) | No storage account with access keys or a public endpoint to secure or clean up. Boot screenshots and the serial log stay available |
| S9 | U | No boot diagnostics | Managed boot diagnostics enabled | Troubleshooting without network access to the VM |

### Image, size and disks

| # | Template | Original | Change | Purpose |
|---|---|---|---|---|
| I1 | W | `OSVersion` default `2022-datacenter-azure-edition`, 23 allowed values (2016 to 2022) | Default `2019-datacenter-gensecond`; allowed values limited to `2019-datacenter-gensecond` and `2019-datacenter-smalldisk-g2` | Only Windows Server 2019 Datacenter can be deployed. Gen2 is required for Trusted Launch. `smalldisk` gives a 30 GB OS disk if 127 GB is not needed |
| I2 | U | `ubuntuOSVersion` (default **Ubuntu 20.04**, or 22.04) with an image map | Removed the parameter and the 20.04 entry; image fixed to `Canonical` / `0001-com-ubuntu-server-jammy` / `22_04-lts-gen2` / `latest` | Only Ubuntu Server 22.04 LTS can be deployed |
| I3 | W | `vmSize` default `Standard_D2s_v5`, any size | Default **`Standard_D2als_v6`**; allowed: `Standard_B2s` (originally proposed), `Standard_B2als_v2`, `Standard_B2s_v2`, `Standard_D2als_v6` | Small, low-cost sizes only. The default is the size available to the demonstration subscription in Canada East (see the checks below) |
| I4 | U | `vmSize` default `Standard_D2s_v3`, any size | Default **`Standard_D2als_v6`**; allowed: `Standard_B1s` (originally proposed), `Standard_B2ats_v2`, `Standard_B2als_v2`, `Standard_D2als_v6` | Same as I3 |
| I5 | W, U | — | `storageProfile.diskControllerType` set to `NVMe` for NVMe-only sizes (`Standard_D2als_v6`), otherwise left to Azure | The default size only supports NVMe; both images support SCSI and NVMe |
| I6 | U | OS disk `Standard_LRS` (Standard HDD) | `StandardSSD_LRS` (Standard SSD) | Required disk type; more consistent performance than HDD |
| I7 | W | OS disk `StandardSSD_LRS` | Kept; named `<vmName>-osdisk`, caching `ReadWrite` | Predictable names |
| I8 | W | Empty 1,023 GB data disk | Removed | Not needed for the demonstration; avoids a large billed disk |
| I9 | W, U | OS disk and NIC kept when the VM is deleted | `deleteOption: Delete` on the OS disk and the NIC | Deleting the VM also removes its disk and NIC, so no orphaned resources keep billing |

### Naming, region, tags and cost

| # | Template | Original | Change | Purpose |
|---|---|---|---|---|
| N1 | W, U | `location` = resource group's location | Default `canadaeast` (overridable) | Required default region (`rg-wit-instructor` is in Canada East) |
| N2 | W | VM `simple-vm`; fixed names `MyVNET`, `Subnet`, `default-NSG`, `myVMNic` | VM default `vm-wit-win2019`; NIC `networkInterfaceName` defaults to `<vmName>-nic`; new `computerName` (default: first 15 characters of `vmName`); no VNet/subnet/NSG names (shared network) | Repeated instructor deployments in `rg-wit-instructor` only need a different `vmName`. Windows computer names are limited to 15 characters |
| N3 | U | VM `simpleLinuxVM`; `vNet`, `Subnet`, `SecGroupNet`, `<vm>NetInt` | VM default `vm-wit-ubuntu`; NIC `<vmName>-nic`; no VNet/subnet/NSG names | Same as N2; the two templates' default VM and NIC names differ, so both VMs can share `snet-instructor` |
| N4 | W, U | Address spaces W `10.0.0.0/16`, U `10.1.0.0/16`, hard-coded per template | Removed. Both VMs receive a private IP from `snet-instructor` `10.100.5.0/24` in `vnet-wit-main` `10.100.0.0/16` (group report design, extended with this subnet) | One addressing plan for WIT; no overlapping or duplicate networks |
| N5 | W, U | No tags | `tags` parameter (default `Project=WIT`, `Department=IT`, `Environment=Demo`, `CostCenter=IT`) applied to every resource the template creates | Cost reporting by department and project |
| N6 | W, U | No shutdown schedule | Optional `Microsoft.DevTestLab/schedules` auto-shutdown, daily at 19:00 `Mountain Standard Time`; **off by default** (`autoShutdownEnabled` = `false`; also `autoShutdownTime`, `autoShutdownTimeZone`) | Can limit compute charges when enabled. Off by default because it needs the `Microsoft.DevTestLab` resource provider, which is not registered on the demonstration subscription |

### Template maintenance

| # | Template | Original | Change | Purpose |
|---|---|---|---|---|
| M1 | W, U | `metadata._generator` (Bicep version and hash) | Replaced by `description`, `source` (repository, path, commit, licence) and `modifications` | The generated hash no longer matches a modified template; attribution and traceability |
| M2 | W, U | API versions 2022-03-01 / 2022-05-01 (W), 2023-09-01 (U) | `2024-07-01` for Compute and the NIC, `2018-09-15` for the DevTestLab schedule | One current version for both templates; needed for `diskControllerType` and `deleteOption` |
| M3 | W, U | Outputs `hostname` (and U `adminUsername`, `sshCommand`) based on the public IP | Outputs `vmName`, `vmResourceId`, `privateIPAddress`, `adminUsername` | No public FQDN exists; the private IP is what is useful |
| M4 | W | `windowsConfiguration` not set (platform defaults) | `provisionVMAgent: true`, `enableAutomaticUpdates: true` set explicitly | Same behaviour as the default, stated in the template: the VM agent (needed for Run Command and extensions) and automatic updates |

## Shared network (WIT V4 group report, extended)

The templates do not create networks. They attach each VM to this shared network, which is
created once in the portal ([deployment guide 8.2](deployment-guide.md#82-shared-network-vnet-wit-main-and-snet-instructor-in-the-portal)):

| Resource | Address range | Purpose |
|---|---|---|
| `vnet-wit-main` | `10.100.0.0/16` | Main WIT virtual network (group report) |
| `GatewaySubnet` | `10.100.0.0/27` | VPN gateway subnet (group report; no gateway created in this workstream) |
| `snet-web` | `10.100.1.0/24` | Group report |
| `snet-database` | `10.100.2.0/24` | Group report |
| `snet-management` | `10.100.3.0/24` | Group report |
| `snet-private-endpoints` | `10.100.4.0/24` | Group report |
| **`snet-instructor`** | **`10.100.5.0/24`** | **New:** instructor VMs, NSG **`nsg-wit-instructor`** |

On 2026-12-06 neither `rg-wit-network`, `vnet-wit-main` nor any NSG existed in the
subscription (read-only check). They are created in **`rg-wit-network`** (group report),
**Canada East**, the same region as `rg-wit-instructor` and the VMs (a NIC must be in its
VNet's region).

Unchanged from the originals: the Guest Attestation extension settings, the `securityType`
parameter, the `2019-04-01` deployment template schema and `contentVersion` `1.0.0.0`.

## Image, size and quota checks (read-only, 2026-12-06)

Queried with the Azure CLI (`az vm image show`, `az vm list-skus`, `az vm list-usage`)
on the Pay-As-You-Go subscription, Canada East. Nothing was created.

| Item | Result |
|---|---|
| `MicrosoftWindowsServer:WindowsServer:2019-datacenter-gensecond:latest` | Exists; Gen2 (V2); Trusted Launch supported; latest version 17763.9488.261112 |
| `MicrosoftWindowsServer:WindowsServer:2019-datacenter-smalldisk-g2:latest` | Exists; Gen2; Trusted Launch supported |
| `Canonical:0001-com-ubuntu-server-jammy:22_04-lts-gen2:latest` | Exists; Gen2; Trusted Launch supported; latest version 22.04.202611110 |
| **`Standard_B2s`, `Standard_B1s`** (also B1ms, B2ms) | **Restricted: `NotAvailableForSubscription` in Canada East** (location restriction). Also restricted in Canada Central. The standardBSFamily quota (10 vCPUs) does not help while the restriction applies |
| `Standard_B2als_v2`, `Standard_B2s_v2`, `Standard_B2ats_v2` | Not restricted, but the vCPU quota of their families (`standardBasv2Family`, `standardBsv2Family`) is **0** in Canada East |
| `Standard_D2als_v6` (2 vCPUs, 4 GB, NVMe only) | Not restricted and family quota 10 vCPUs: deployable now |
| Regional quota | Total regional vCPUs: 10, none in use. Both VMs together need 3 vCPUs with B2s + B1s, or 4 with two 2-vCPU sizes |

**Decision (2026-12-06):** both templates default to **`Standard_D2als_v6`**, which is
available to the subscription in Canada East now (2 vCPUs each, 4 of the 10 regional vCPUs),
subject to confirming the estimated price (retail list price about CAD 0.26/h Windows and
0.13/h Linux; see [cost-management.md](cost-management.md#instructor-vm-estimate-standard_d2als_v6-canada-east)).
The B-series sizes stay allowed values for later use after a size-access request (B1s/B2s)
or a quota request (B-series v2).

## Local validation (2026-12-06)

| Check | Result |
|---|---|
| JSON syntax (all six JSON files) | Pass |
| `python scripts/validate_arm_templates.py` (structure, expressions, references, dependsOn, project rules, shared-subnet rules, distinct default names, originals' SHA-256, example parameter files) | Pass for both templates |
| The same rules applied to the Microsoft originals | Fail as expected (public IP, inbound allow rule, no tags): the checks are meaningful |
| Property names, including values held in variables, compared with Microsoft's published ARM schemas (Compute and Network `2024-07-01`, DevTestLab `2018-09-15`) | Pass. Only `dependsOn` and `condition` are not in those schemas, as expected: they are deployment-language keywords. A deliberately misspelled property is reported |
| `pytest tests/tools/test_validate_arm_templates.py` | 36 tests pass (part of the tooling tests in CI), including: only the VM's NIC is a network resource, the NIC uses `parameters('subnetId')`, `subnetId` has no default, deleting the VM deletes only its NIC and OS disk |

Not done, because it needs Azure or tools that are not installed: `az deployment group
validate` / what-if, ARM-TTK and the Bicep linter, publishing as a Template Spec and a
real deployment. Azure validates the templates when the Template Specs are published and
deployed.

## Limitations and open points

- **VM size:** `Standard_D2als_v6` is NVMe-only; the templates set the NVMe disk controller
  for it, and both images support NVMe. Availability and quota must be re-checked just
  before deploying.
- **OS disk tags:** a disk created implicitly with the VM does not receive the VM's tags.
  Tag `<vmName>-osdisk` after deployment (or later with an Azure Policy tag inheritance
  rule, Phase 9).
- **Access without public exposure:** no inbound path from the internet exists. Administration and
  verification use **Run Command** in the portal (through the VM agent, no network access
  needed). Azure Bastion or a VPN would allow interactive RDP/SSH but are paid services and
  are not included. The Ubuntu serial console cannot log in, because no password exists.
- **Shared network region:** a NIC must be in the same region as its VNet. Everything is in
  Canada East for the demonstration (`rg-wit-network`, `vnet-wit-main`, `rg-wit-instructor`,
  the VMs); the templates default to `canadaeast`.
- **Shared network protection:** the templates never declare the network, so an
  incremental deployment (the portal default) cannot change it. Keep `vnet-wit-main` in
  `rg-wit-network`, outside `rg-wit-instructor`, so that a *complete*-mode deployment there could not remove it, and
  consider a `CanNotDelete` lock on it (deployment guide 8.2).
- **Subnet permission:** whoever deploys a VM needs
  `Microsoft.Network/virtualNetworks/subnets/join/action` on `snet-instructor` (Phase 9 RBAC).
- **Outbound access:** with *Enable private subnet* off, the VMs use Azure's default outbound
  access (outbound only, no public IP resource) for Windows activation, updates and guest
  attestation. Microsoft is retiring default outbound access for new networks; with a
  private subnet, outbound access needs a NAT gateway or firewall (paid).
- **Windows licence:** the Windows Server licence is included in the hourly VM price
  (Pay-As-You-Go).
- **Template Spec compatibility:** both templates are standalone JSON (no linked templates,
  no artifacts) and use standard parameter types, so they can be pasted into a Template
  Spec or a custom deployment in the portal. Confirmed only after publishing.
- **Repeated deployments** in `rg-wit-instructor` need a different `vmName`. Each VM takes
  one address from `snet-instructor` (/24: 251 usable addresses).
