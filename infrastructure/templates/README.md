# Instructor VM Templates

Two ARM templates for repeatable instructor virtual machines, customized from Microsoft's
Azure Quickstart Templates:

| Folder | Operating system | Image | Authentication |
|---|---|---|---|
| [`windows-server-2019/`](windows-server-2019/) | Windows Server 2019 Datacenter | `MicrosoftWindowsServer` / `WindowsServer` / `2019-datacenter-gensecond` (or `2019-datacenter-smalldisk-g2`) | Administrator password |
| [`ubuntu-2204/`](ubuntu-2204/) | Ubuntu Server 22.04 LTS | `Canonical` / `0001-com-ubuntu-server-jammy` / `22_04-lts-gen2` | SSH public key only |

Each folder contains:

| File | Purpose |
|---|---|
| `azuredeploy.json` | The customized template to deploy or publish |
| `azuredeploy.original.json` | Microsoft's original template, unmodified, for comparison. Never deployed |
| `azuredeploy.parameters.example.json` | Example parameter file with placeholders only |

## What a deployment creates

| Resource | Name | Notes |
|---|---|---|
| Network interface | `<vmName>-nic` | Dynamic private IP from the existing subnet in `subnetId`; no public IP |
| Virtual machine | `<vmName>` | Gen2 image, Trusted Launch (Secure Boot, vTPM), managed boot diagnostics |
| OS disk | `<vmName>-osdisk` | Standard SSD (`StandardSSD_LRS`) |
| Guest Attestation extension | `GuestAttestation` | Trusted Launch integrity reporting |
| Auto-shutdown schedule | `shutdown-computevm-<vmName>` | Only when `autoShutdownEnabled` is `true` |

The OS disk and network interface are deleted together with the VM
(`deleteOption: Delete`). The templates create **no** virtual network, subnet, network
security group, public IP address, storage account or data disk.

## Parameters

| Parameter | Windows | Ubuntu | Default | Notes |
|---|---|---|---|---|
| `vmName` | ✓ | ✓ | `vm-wit-win2019` / `vm-wit-ubuntu` | Use a new name for every additional VM in the same resource group |
| `computerName` | ✓ | — | First 15 characters of `vmName` | Windows host name limit |
| `adminUsername` | ✓ | ✓ | none (required) | Reserved names such as `admin`, `administrator` and `root` are rejected by Azure |
| `adminPassword` | ✓ | — | none (required) | `securestring`, 12–123 characters, Windows complexity rules |
| `adminPublicKey` | — | ✓ | none (required) | Contents of a `.pub` file, for example `ssh-ed25519 AAAA...` |
| `OSVersion` | ✓ | — | `2019-datacenter-gensecond` | Or `2019-datacenter-smalldisk-g2` (30 GB OS disk) |
| `vmSize` | ✓ | ✓ | `Standard_D2als_v6` | Allowed: Windows `Standard_B2s`, `Standard_B2als_v2`, `Standard_B2s_v2`, `Standard_D2als_v6`; Ubuntu `Standard_B1s`, `Standard_B2ats_v2`, `Standard_B2als_v2`, `Standard_D2als_v6` |
| `location` | ✓ | ✓ | `canadaeast` | Must be the region of the virtual network |
| `subnetId` | ✓ | ✓ | none (required) | Resource ID of the existing subnet |
| `networkInterfaceName` | ✓ | ✓ | `<vmName>-nic` | |
| `securityType` | ✓ | ✓ | `TrustedLaunch` | Or `Standard` |
| `autoShutdownEnabled` | ✓ | ✓ | `false` | Daily shutdown; needs the `Microsoft.DevTestLab` resource provider registered |
| `autoShutdownTime` | ✓ | ✓ | `1900` | 24-hour `HHmm` |
| `autoShutdownTimeZone` | ✓ | ✓ | `Mountain Standard Time` | Windows time zone ID |
| `tags` | ✓ | ✓ | `Project=WIT`, `Department=IT`, `Environment=Demo`, `CostCenter=IT` | Applied to every resource the template creates |

**VM size.** `Standard_D2als_v6` (2 vCPUs, 4 GB) supports NVMe disks only; the templates
set `diskControllerType: NVMe` automatically for it, and both images support NVMe. Size
availability and vCPU quota differ between subscriptions and regions. Check before
deploying:

```bash
az vm list-skus --location <region> --size Standard_D2als_v6 -o table   # Restrictions: None
az vm list-usage --location <region> -o table
```

## Network requirements

The VM joins a subnet that already exists. Create the virtual network, the subnet and its
network security group separately (portal, CLI or another template), in the same region
as the VMs. Example names used in this project:

| Resource | Example |
|---|---|
| Resource group for the network | `rg-wit-network` |
| Virtual network | `vnet-wit-main`, `10.100.0.0/16` |
| Instructor subnet | `snet-instructor`, `10.100.5.0/24` |
| Network security group on the subnet | `nsg-wit-instructor` |

Recommended NSG configuration (configured on the subnet, **not** by the templates): no
inbound allow rules, plus an explicit rule that denies inbound TCP/UDP 22 and 3389 from
the `Internet` service tag. Administration then uses **Run Command** in the portal, or
Azure Bastion or a VPN if one is available.

Get the subnet resource ID for `subnetId`:

```bash
az network vnet subnet show -g <network-resource-group> --vnet-name <vnet> \
  -n <subnet> --query id -o tsv
# /subscriptions/<subscription-id>/resourceGroups/<network-resource-group>/providers/
#   Microsoft.Network/virtualNetworks/<vnet>/subnets/<subnet>
```

The ID contains the subscription ID: pass it at deployment time and do not commit it.
Copy an example parameter file to `azuredeploy.parameters.local.json` for real values;
Git ignores that name.

Because the templates only **reference** the subnet, deploying or deleting a VM never
changes the shared network. Keep the network in its own resource group and deploy VMs in
the default *Incremental* mode.

## Deploying

**Directly from the file:**

```bash
az deployment group create --resource-group <vm-resource-group> \
  --template-file infrastructure/templates/ubuntu-2204/azuredeploy.json \
  --parameters adminUsername=<user> adminPublicKey="$(cat ~/.ssh/<key>.pub)" \
               subnetId=<subnet-resource-id>
```

For Windows, use `windows-server-2019/azuredeploy.json` with `adminUsername` and
`subnetId`; the CLI prompts for `adminPassword` when it is not supplied. Add
`vmSize=...` or `location=...` to override defaults.

**As a Template Spec** (a versioned template stored in Azure that others can deploy from
the portal):

```bash
az ts create --name template-wit-ubuntu --version 1.0 \
  --resource-group <vm-resource-group> --location <region> \
  --template-file infrastructure/templates/ubuntu-2204/azuredeploy.json

az deployment group create --resource-group <vm-resource-group> \
  --template-spec "$(az ts show -g <vm-resource-group> -n template-wit-ubuntu --version 1.0 --query id -o tsv)" \
  --parameters adminUsername=<user> adminPublicKey="$(cat ~/.ssh/<key>.pub)" \
               subnetId=<subnet-resource-id>
```

In the portal: **Template specs → + Create**, paste or import `azuredeploy.json` (never
the `.original.json` or a parameter file), then deploy from the Template Spec's
**Deploy** button. Template Spec versions cannot be edited; publish a new version (for
example `1.1`) when a template changes.

**After deployment:** check under the VM's **Networking** page that it has a private IP in
the subnet and no public IP. For Ubuntu, **Run command → RunShellScript** with
`sudo sshd -T | grep -i passwordauthentication` must print `passwordauthentication no`.
The implicitly created OS disk does not inherit the VM's tags; tag it by hand or with an
Azure Policy tag-inheritance rule. Stop (deallocate) VMs when they are not in use.

## Required permissions

| Task | Permission |
|---|---|
| Deploy a template | Create VMs, NICs and extensions in the VM resource group (for example *Contributor*, or *Virtual Machine Contributor* plus *Network Contributor* scoped to that group) |
| Join the subnet | `Microsoft.Network/virtualNetworks/subnets/join/action` on the subnet |
| Publish a Template Spec | *Template Spec Contributor* or *Contributor* on the resource group |
| Deploy from a Template Spec | Read access to the Template Spec (for example *Template Spec Reader*) plus the deployment permissions above |
| Enable auto-shutdown | `Microsoft.DevTestLab` registered on the subscription |

## What the templates do and do not enforce

| Control | Where it lives |
|---|---|
| No public IP, private NIC only, Windows Server 2019 or Ubuntu 22.04 images only, SSH keys only on Ubuntu, Standard SSD, Trusted Launch, tags | **In the template JSON** |
| Inbound traffic filtering (NSG rules) | Configured separately on the subnet |
| Who may deploy VMs or join the subnet (Azure RBAC) | Configured separately |
| Organization-wide restrictions such as allowed images, allowed sizes or required tags for **any** deployment (Azure Policy) | Configured separately. The templates restrict only deployments made from them |

## Changes from the Microsoft originals

| Area | Original | Customized |
|---|---|---|
| Source | `vm-simple-windows` (commit `7dd2f0888fb542094676bb4939119e79a156292e`), `vm-simple-linux` (commit `39628293ee6cc2833293c09ff1a19129916dedb6`) | Source, path, commit and license recorded in each template's `metadata.source` |
| Public IP | Public IP resource with DNS label; outputs `hostname`, `sshCommand` | Removed; outputs `vmName`, `vmResourceId`, `privateIPAddress`, `adminUsername` |
| Network | Each template created its own VNet, subnet and NSG with an inbound allow rule for RDP (3389) or SSH (22) from any source | No network resources; the NIC joins an existing subnet through the required `subnetId` parameter |
| Ubuntu authentication | `authenticationType` defaulted to `password`; `adminPasswordOrKey` | SSH public key only: required `adminPublicKey`, `disablePasswordAuthentication: true`, no password parameter |
| Windows credentials | `adminPassword` securestring (min. 12) | Kept as securestring without default; max. 123 added |
| Images | Windows: 23 versions, default 2022; Ubuntu: 20.04 default or 22.04 | Windows Server 2019 Gen2 only; Ubuntu 22.04 LTS Gen2 only |
| VM size | Any size; defaults `Standard_D2s_v5` (W) and `Standard_D2s_v3` (U) | Short allow-list of small sizes, default `Standard_D2als_v6`; NVMe controller set automatically for NVMe-only sizes |
| Disks | Ubuntu OS disk Standard HDD; Windows 1,023 GB empty data disk | Standard SSD OS disk on both; data disk removed; OS disk and NIC deleted with the VM |
| Boot diagnostics | Windows: separate storage account; Ubuntu: none | Managed boot diagnostics on both, no storage account |
| Names and region | Fixed names (`simple-vm`, `MyVNET`, `myVMNic`, ...); resource group location | Names derived from `vmName`; `computerName` for Windows; default region `canadaeast` |
| Tags | None | `tags` parameter applied to every resource |
| Auto-shutdown | None | Optional daily schedule (off by default) |
| Trusted Launch | Secure Boot, vTPM, Guest Attestation | Kept |
| API versions | 2022–2023 versions | Compute and Network `2024-07-01`; DevTestLab `2018-09-15` |
| Windows agent settings | Platform defaults | `provisionVMAgent` and `enableAutomaticUpdates` set explicitly (same behaviour) |

## Validation

```bash
python scripts/validate_arm_templates.py
pytest tests/tools/test_validate_arm_templates.py
```

The validator checks JSON and template structure, expressions, parameter and variable
references, `dependsOn` targets and the project rules above (no public IP or network
resources, NIC bound to `subnetId`, secure parameters, SSH-only Ubuntu, approved images,
tags, Standard SSD). It also confirms that the `azuredeploy.original.json` files are
byte-identical to the upstream files (SHA-256) and that the example parameter files
contain no secrets. Azure validates the templates again when they are deployed or
published.

## License

Both templates are derived from
[Azure/azure-quickstart-templates](https://github.com/Azure/azure-quickstart-templates),
MIT License, Copyright (c) 2015 Microsoft Azure. The license text is in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
