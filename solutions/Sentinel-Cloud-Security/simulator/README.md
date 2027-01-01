# Access policy simulator

[Launch the simulator](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/) · [Return to Sentinel](../README.md)

The [standalone HTML](index.html) contains the policy model, interface, illustrations and selected evidence. The controls work offline, with no credentials or external libraries. Links to the full portfolio and full-size evidence open the published repository.

## Scenarios

- [Finance previews the report](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#finance/report/preview). Switch to IT and compare the API decision.
- [IT checks the catalogue](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#it/report/metadata). Compare the limited response with the Finance record.
- [Finance requests an export](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#finance/report/export). The export restriction also applies to an approved viewer.
- [IT downloads the shared overview](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#it/overview/download). The normal controls follow the explicit sharing policy.

## Access Policy Comparison

Choose a document in the lower panel to compare Finance and IT. **Show permission differences only** keeps the three confidential-report rows where access differs. Metadata stays visible because IT receives fewer details even though both requests return HTTP 200. For the shared overview, the same filter confirms that both departments have identical permissions.

The comparison stays in place when you change or reset the upper request. The table is read-only.

## Evidence model

The URL fragment encodes department, document and action. The confidential matrix reproduces the [ten direct checks](../docs/VALIDATION.md#direct-api-validation). The result export represents the combined results endpoint for text and JSON. The shared matrix models the ordinary controls and omits HTTP codes. Only actions with a corresponding recorded email offer the email evidence button.

The model shows the application decision. It never renders confidential source data from AWS, downloads a report, contacts a live API or publishes a notification.

## Run the checks

From the Sentinel solution folder, run the following command with Node.js 18 or newer.

```bash
node tests/policy.cjs
```

The checks load the script from the HTML into a simulated document and verify all combinations, URL fragments, comparison controls, image references, dialog state, theme and reset.
