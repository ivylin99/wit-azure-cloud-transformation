# Template Change Record

Required by the group report (Section 7): record the original Microsoft source and
every change made to each instructor VM template.

| Template | Original source | Changes | Test evidence | Status |
|---|---|---|---|---|
| `template-wit-win2019` | TBD (Microsoft Azure Quickstart Templates) | TBD | TBD | Pending |
| `template-wit-ubuntu` | TBD (Microsoft Azure Quickstart Templates) | TBD | TBD | Pending |

## Planned change categories

- Image restricted to the approved publisher/offer/SKU
- VM size limited to approved small sizes
- Naming aligned with `vm-wit-*`
- Network: no public RDP/SSH inbound rule
- Required tags added (Project, Department, Environment, CostCenter)
- Auto-shutdown schedule added
