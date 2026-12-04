# Cost Management

> **No Azure resources have been created and no costs have been incurred.**
> No prices in this repository are claimed as actual costs until verified with
> the Azure Pricing Calculator and billing data.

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
  (Canada Central, CAD) and get approval **before** creating it
- Deploy close to the recording date and remove resources afterwards
- Enable VM auto-shutdown and stop/deallocate unused VMs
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
| Windows Server and Ubuntu VMs (Phase 7) | **Yes** | Compute while running; disks and public IPs even when deallocated. The Windows licence adds to the compute price |
| Outbound data transfer, log storage | Small | Keep logging to the file system short-term; no Application Insights unless approved |

## Proposed SKUs (pending approval)

| Resource | Proposal | Why |
|---|---|---|
| App Service Plan `asp-wit-web` | **F1 (Free), Linux** first (no charge on Pay-As-You-Go), to see whether its limits are acceptable for both apps and the demonstration; **B1 (Basic)** only if needed | Lowest cost. B1 gives dedicated compute and Always On but is billed hourly while the plan exists |
| Azure SQL `sqldb-wit-registration` | **Serverless General Purpose with the free offer** (auto-pause when free limits are exhausted), if the Pay-As-You-Go subscription is eligible | No charge within the monthly free limits; with `AutoPause` the database pauses instead of billing. A database created without the free offer is billed |

## Estimate (to complete with the Azure Pricing Calculator)

| Resource | SKU | Region | Hours | Monthly estimate (CAD) |
|---|---|---|---|---|
| App Service Plan | F1 or B1 (TBD) | Canada Central | TBD | TBD (F1: no charge) |
| Azure SQL Database | Serverless, free offer (TBD) | Canada Central | TBD | TBD |
| Windows Server 2019 VM | TBD | Canada Central | TBD | TBD |
| Ubuntu 22.04 VM | TBD | Canada Central | TBD | TBD |
| **Total** | | | | **TBD** |

## Actual spend

| Date | Resource | Actual cost | Notes |
|---|---|---|---|
| | | | |
