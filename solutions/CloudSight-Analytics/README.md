<p align="center"><a href="https://aws.bysrkn.com/architecture/enterprise/#view-5"><img src="assets/banner.png" alt="Awesome IT Support · CloudSight Analytics" width="100%"></a></p>

# CloudSight Analytics

## Project overview

**The file was back. The service desk ticket was still in progress.**

Resilience Cloud verified the restored document 2.230 seconds after approval. The recovery report showed a successful restore. But could the employee get back to work? To find out who still needed a call, the support lead had to match that recovery to the request in CloudOps.

I built CloudSight Analytics for Awesome IT Support (AITS) to bring service requests, document processing, security decisions and recovery records into one view. The first report surfaced a document that had passed its integrity check while the linked request still needed follow-up.

<p align="center">
  <a href="https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/"><b>Open the dashboard</b></a> ·
  <a href="https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/"><b>Follow a ticket</b></a> ·
  <a href="https://aws.bysrkn.com/solutions/CloudSight-Analytics/architecture/"><b>Explore the architecture</b></a> ·
  <a href="docs/IMPLEMENTATION.md"><b>See the implementation</b></a>
</p>

[![CloudSight dashboard with the four original source systems and the linked service request](assets/dashboard.png)](https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/)

The dashboard runs on recorded AWS results. Try **Recovery → First revision** to see what happened to the request after the original report. The portfolio works without an AWS account.

## Four systems, one operational review

| Source | What I found | What the team could do next |
| --- | --- | --- |
| [CloudOps Enterprise](../CloudOps-Enterprise/README.md) | Three of five requests still needed attention. Four notification records had unknown delivery status. | Review the queue and check delivery separately. |
| [DocFlow Enterprise](../DocFlow-Enterprise/README.md) | Eleven of 15 submissions completed. Malware checks blocked two and validation stopped two more. | Keep the blocked documents restricted and ask for corrected submissions where validation failed. |
| [Sentinel Cloud Security](../Sentinel-Cloud-Security/README.md) | One AWS finding led to containment and another to monitoring. The workflow rejected an unverified event. | Follow up on the monitored finding and exclude the rejected event from the finding count. |
| [Resilience Cloud](../Resilience-Cloud/README.md) | The document passed its integrity check 2.230 seconds after approval. The EC2 response passed its checks in 97.343 seconds after approval. | Verify the user can resume work before closing a linked request. |

### Document classification coverage

One gap stood out in DocFlow. Only two completed submissions matched a classification record. One required a protected viewer. The other had no matching identifier. For the remaining nine, the report leaves classification unknown. [Inspect document coverage](https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/#documents).

## Solution architecture

I kept the original four-system report intact so an incident reviewer could reproduce the findings. The support team also needed current queue totals. I gave the CloudOps ticket stream its own reporting path so a new request could update the queue without rebuilding the other three reports.

[![Two AWS reporting paths, from the source capture to Athena and from ticket changes to CloudWatch](architecture/overview.png)](https://aws.bysrkn.com/solutions/CloudSight-Analytics/architecture/)

### A reproducible report

I captured selected fields from eight DynamoDB tables and seven DocFlow publication events from CloudWatch Logs. A Lambda function checked the rows, separated rejected input and wrote a processing receipt. AWS Glue described the curated data in Amazon S3. I compared all five Athena query results with an independent SQLite calculation.

### A changing queue

A second Lambda consumer listens to DynamoDB Streams alongside the existing ticket notification workflow. It reads the queue and the linked recovery state, then writes changed totals to S3. The custom CloudWatch widget reads the latest snapshot on refresh. Athena reads the history.

[Explore five architecture views](https://aws.bysrkn.com/solutions/CloudSight-Analytics/architecture/) · [Read the engineering notes](docs/ARCHITECTURE.md)

## Follow a ticket

[![Replay the service desk changes and verify the three revisions in Athena](assets/journey.png)](https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/)

By the time I initialized the ticket feed, the recovery request was already resolved. I closed a different request, then created a new Critical ticket. Both actions changed the workload. Only one changed the size of the queue.

| Observation | Open | In progress | Resolved | Total | Recovery request |
| --- | ---: | ---: | ---: | ---: | --- |
| Original report | 1 | 2 | 2 | 5 | In progress |
| Revision 1 · Initial snapshot | 0 | 2 | 3 | 5 | Resolved |
| Revision 2 · Another request resolved | 0 | 1 | 4 | 5 | Resolved |
| Revision 3 · New Critical request | 1 | 1 | 4 | 6 | Resolved |

### Watch the change in AWS

<p align="center">
  <a href="https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/#video"><img src="assets/validation.png" width="420" alt="CloudWatch and CloudOps showing six tickets side by side"></a><br>
  <a href="https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/#video"><b>▶ Watch the AWS recording · 27 seconds</b></a>
</p>

Look at the right side when I create the request. CloudOps shows six tickets while the widget on the left still shows five. After I refresh it and approve the widget, the counts agree. [Athena preserved all three revisions](docs/IMPLEMENTATION.md#reporting-validation). The recording includes those manual steps, so it cannot establish stream latency.

## Investigate the data

The [SQL explorer](https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/#sql) pairs each original Athena statement with its recorded result. Start with **Ticket follow-up** to inspect the join behind the recovery story.

| Question | Verified result |
| --- | --- |
| Did all nine datasets reach the report? | 33 table rows and seven log events reconciled to 40 accepted records. |
| Which verified recovery still needed attention? | One document matched a ticket in progress. |
| What did each system decide? | The grouped results separate source status, event origin and action. |
| How long did recovery take? | The report measures both incident-to-validation and approval-to-validation intervals. |
| Which document controls applied? | Seven alert publications included two denied download attempts. Publication alone cannot establish delivery. |

## When the stack succeeded and the writer failed

CloudFormation reported `CREATE_COMPLETE`, but S3 had no initial snapshot. The stream mapping pointed to KMS. I compared the role simulation with a denied decrypt request in CloudTrail and traced it to the key protecting the CloudOps ticket table.

I scoped `kms:Decrypt` to the existing key through DynamoDB, with account and table conditions. When the change set listed a second resource, I paused to check the writer’s role reference. After the update I verified the function code, initialized the snapshot and checked the next stream poll.

[Trace the repair in screenshots](docs/IMPLEMENTATION.md#event-driven-analytics) · [Inspect the permission change](infrastructure/AITS-CloudSight-Live-v1.1.1/README.md)

## Who can read the results?

I tested direct S3 reads with a temporary reporting role. Before assuming it, I checked that all six objects existed so a missing file could not masquerade as a successful access test.

| Allowed | Denied with HTTP 403 |
| --- | --- |
| Curated reporting batch and source totals | Raw input, quarantine reasons, QA data and the recovery follow-up result |

All six ETags matched the originals after the test. The temporary stack was deleted. [Review the access checks](docs/IMPLEMENTATION.md#security-and-governance).

## Illustrated implementation

[Walk through the AWS implementation](docs/IMPLEMENTATION.md) from the first source capture to the three rows returned by Athena. Each section pairs the decisions with the original evidence.

## Design decisions

| Decision | Reason and trade-off |
| --- | --- |
| Preserve an independent reporting batch | Reviewers can reproduce earlier findings. Sequential reads can reflect different points in time. |
| Recalculate the queue on a stream signal | Repeated delivery cannot increment a counter twice. The bounded reader handles up to 100 tickets and one document incident. |
| Save changes in the totals | A small history supports comparisons. Offsetting changes can disappear between samples, so individual ticket audits still belong in CloudOps. |
| Separate the writer and the display role | The widget can read the latest snapshot without access to ticket descriptions or history. |
| Limit query scans and retention | The workgroup limits each query to 10,000,000 bytes. Results expire after seven days. The five original queries scanned 76,120 bytes combined. |

## Validation results

The reporting batch contained zero duplicates and zero rejections. I exercised those failure paths with separate QA input and confirmed the rejection metric in CloudWatch. The source includes 42 unit tests and 15 offline reader simulations.

[Check the acceptance tests](docs/TESTING.md) · [Review the recording timeline](docs/RECORDING.md) · [Inspect the operating procedure](docs/OPERATIONS.md)

## Infrastructure and application source

[Source and SQL](infrastructure/README.md) · [Deployment](docs/DEPLOYMENT.md) · [Security](docs/SECURITY.md) · [Cost controls](docs/COST-OPTIMIZATION.md) · [Cleanup](docs/CLEANUP.md) · [AWS references](docs/REFERENCES.md)

The AWS environment was retired after validation. These interactive views use the preserved results and recording.

[Return to AWS Enterprise Solutions](../../README.md) · [Explore the enterprise map](https://aws.bysrkn.com/architecture/enterprise/#view-5)
