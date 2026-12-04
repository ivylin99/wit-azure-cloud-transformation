# Cost Management

> **No Azure resources have been created and no costs have been incurred.**
> No prices in this repository are claimed as actual costs until verified with
> the Azure Pricing Calculator and billing data.

## Principles

- Use the Azure for Students subscription and its credit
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
| App Service Plan `asp-wit-web` | **F1 (Free), Linux** first, to see whether its limits are acceptable for both apps and the demonstration; **B1 (Basic)** only if needed | Lowest cost. B1 gives dedicated compute and Always On but is billed hourly while the plan exists |
| Azure SQL `sqldb-wit-registration` | **Serverless General Purpose with the free offer** (auto-pause when free limits are exhausted), if offered on the subscription | No charge within the monthly free limits; nothing else needed for a demo |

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
