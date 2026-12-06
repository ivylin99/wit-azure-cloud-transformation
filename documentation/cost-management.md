# Cost Management

> **Status (2026-12-06):** Azure resources are provisioned in Canada East (App Service Plan
> `asp-wit-web` **B1**, two web apps, SQL server and the serverless database with the free
> offer); charges are therefore being incurred for the B1 plan. Actual spend is taken from
> Cost Management, not from this page. Prices here are retail list-price estimates until
> confirmed with the Azure Pricing Calculator and billing data.

## Subscription

The academic demonstration is deployed to the author's existing personal **Azure
Pay-As-You-Go** subscription (not Azure for Students). This subscription is used for the
demonstration only; the proposed WIT production subscription architecture is unchanged. The
proposals, estimates and spend on this page are for the demonstration subscription, not
for the proposed WIT production subscription.

Pay-As-You-Go has **no credit and no spending limit**: every billable resource is charged
to the payment method on file from the moment it exists. Therefore:

- Prefer free tiers wherever they are eligible and compatible: App Service **F1** and the
  **Azure SQL Database free offer** with `AutoPause` when the free limits are exhausted
  (never "continue using the database for additional charges")
- Before creating anything, create a **Cost Management budget** with email alerts
  (for example at 50 %, 80 % and 100 % of a small monthly amount, and a forecast alert).
  A budget only sends alerts; it does **not** stop resources or charges
- Check eligibility of each free offer on this subscription at creation time; a free
  offer used earlier on the subscription may no longer be available
- Review Cost Management (cost analysis by resource group and tag) after each deployment
  session and delete resources promptly after the evidence is captured

## Principles

- Use the personal Pay-As-You-Go subscription for the demonstration only, with a budget
  and alerts in place first
- Choose the lowest SKU that meets each demo requirement; no premium SKUs
- Price every billable resource in the [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/)
  (Canada East, CAD) and get approval **before** creating it
- Deploy close to the recording date and remove resources afterwards
- Stop (deallocate) VMs after use; the templates' optional auto-shutdown schedule (off by default) can do it daily
- Tag every resource for departmental cost views (simulated billing)

## What can incur charges

| Resource | Charged? | Notes |
|---|---|---|
| Resource groups | No | Containers only |
| App Service Plan | **Yes** on paid tiers (Basic and above): billed per hour **while the plan exists** | Stopping the web apps does **not** stop the charge; only deleting the plan, or scaling it to the Free tier, does. Free (F1) has no charge but has CPU-minute quotas, no Always On and cold starts |
| Web Apps | No separate charge | They run on (and are billed through) the plan |
| Azure SQL logical server | No | The server is a management container |
| Azure SQL database | **Yes**, unless covered by the free offer | Serverless bills compute per second while running and storage while it exists. The free offer covers monthly limits for one database per subscription and can auto-pause when they are exhausted, instead of billing |
| Backup storage | Possibly | Depends on redundancy (Local, Zone, Geo) and retention; check before choosing geo-redundant backups for the Canada East recovery requirement (Phase 9) |
| Windows Server and Ubuntu VMs (Phase 7) | **Yes** | Compute while running; the Standard SSD OS disks even when deallocated. The Windows licence adds to the compute price. The templates create no public IP, no data disk and no storage account; optional daily auto-shutdown at 19:00 (off by default) can limit compute hours; otherwise stop (deallocate) the VMs after each session |
| Template Specs (Phase 7) | No compute | They store template JSON only; nothing runs until a VM is deployed from them |
| `vnet-wit-main`, its subnets, `nsg-wit-instructor` | No | Virtual networks, subnets and NSGs are not billed; a VPN gateway, Bastion, Firewall or NAT gateway would be (none is created) |
| Outbound data transfer, log storage | Small | Keep logging to the file system short-term; no Application Insights unless approved |

## SKUs

| Resource | SKU | Notes |
|---|---|---|
| App Service Plan `asp-wit-web` | **B1 (Basic), Linux**, provisioned | Billed hourly while the plan exists, even when the web apps are stopped. F1 was the first proposal |
| Azure SQL `sqldb-wit-registration` | **Serverless General Purpose (GP_S_Gen5) with the free offer, AutoPause**, provisioned | No charge within the monthly free limits; with `AutoPause` the database pauses instead of billing |
| Instructor VMs | **`Standard_D2als_v6`** (default in both templates), pending price confirmation | See the estimate below |

## Instructor VM estimate (`Standard_D2als_v6`, Canada East)

Retail pay-as-you-go list prices in CAD from the public Azure Retail Prices API
(`prices.azure.com`), queried 2026-12-06. Estimates only, without taxes or discounts;
**confirm in the Azure Pricing Calculator before the first VM deployment.**

| Item | Unit price (CAD) | 20 h of use in a month | Running 730 h (whole month) |
|---|---|---|---|
| `Standard_D2als_v6` Windows (licence included) | 0.2605 / hour | 5.21 | 190.17 |
| `Standard_D2als_v6` Linux | 0.1283 / hour | 2.57 | 93.66 |
| Windows OS disk, Standard SSD E10 (127 GB image → 128 GiB) | 15.12 / month while it exists | 15.12 | 15.12 |
| Ubuntu OS disk, Standard SSD E4 (30 GB image → 32 GiB) | 3.78 / month while it exists | 3.78 | 3.78 |
| **Both VMs** | | **≈ 26.68** | **≈ 302.73** |

Compute stops when a VM is stopped (deallocated); the OS disks are billed until the VMs
are deleted. Small additional charges (disk operations, outbound data) are not included.

## Estimate (to complete with the Azure Pricing Calculator)

| Resource | SKU | Region | Hours | Monthly estimate (CAD) |
|---|---|---|---|---|
| App Service Plan | B1, Linux (provisioned) | Canada East | 730 while the plan exists | TBD (check Cost Management) |
| Azure SQL Database | Serverless, free offer, AutoPause (provisioned) | Canada East | — | No charge within the free limits |
| Windows Server 2019 VM + 127 GB Standard SSD | `Standard_D2als_v6` | Canada East | 20 (demo) | ≈ 20.33 (estimate above) |
| Ubuntu 22.04 VM + 30 GB Standard SSD | `Standard_D2als_v6` | Canada East | 20 (demo) | ≈ 6.35 (estimate above) |
| **Total** | | | | **TBD** |

## Actual spend

| Date | Resource | Actual cost | Notes |
|---|---|---|---|
| | | | |
