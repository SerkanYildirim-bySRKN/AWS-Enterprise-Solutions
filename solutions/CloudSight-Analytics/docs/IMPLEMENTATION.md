# Explore the implementation

[CloudSight Analytics](../README.md) · [Architecture](https://aws.bysrkn.com/solutions/CloudSight-Analytics/architecture/) · [Dashboard](https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/) · [Follow a ticket](https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/)

Choose a section or read the story in order.

<p align="center">
  <a href="#enterprise-sources"><img src="../assets/navigation/enterprise-sources.png" alt="Enterprise Sources · Four connected systems" width="276"></a>
  <a href="#data-ingestion"><img src="../assets/navigation/data-ingestion.png" alt="Data Ingestion · Validation and storage" width="276"></a>
  <a href="#analytics-and-reporting"><img src="../assets/navigation/analytics-reporting.png" alt="Analytics &amp; Reporting · Five Athena queries" width="276"></a>
</p>

<p align="center">
  <a href="#security-and-governance"><img src="../assets/navigation/security-governance.png" alt="Security &amp; Governance · Reporting permissions" width="276"></a>
  <a href="#event-driven-analytics"><img src="../assets/navigation/event-driven-analytics.png" alt="Event-Driven Analytics · Streams and KMS repair" width="276"></a>
  <a href="#reporting-validation"><img src="../assets/navigation/reporting-validation.png" alt="Reporting Validation · Three queue revisions" width="276"></a>
</p>

## Enterprise Sources

I started by matching the restored document to the service request. If that reference disappeared when I removed the original identifiers, I would lose the reason for building CloudSight. I checked the link alongside the capture checksums before deploying any reporting resources.

### Read the eight source tables and filter DocFlow publication logs

<p align="center"><img src="../evidence/040-cloudsight-capture.png" width="605" alt="The local archive passed its integrity check with 33 table rows and seven publications."></p>

The local archive passed its integrity check with 33 table rows and seven publications.

### Check the private archive and submit the template for validation

<p align="center"><img src="../evidence/050-cloudsight-preflight.webp" width="698" alt="All nine checksums, the recovery link and the template passed."></p>

All nine checksums, the recovery link and the template passed.

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#data-ingestion"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Data Ingestion

I reviewed the change set before creating the reporting stack. Then I compared the objects written by Lambda with the local reference. A separate QA batch let me test duplicates, invalid input and retries without changing the original figures.

### Inspect the new stack change set

<p align="center"><img src="../evidence/060-cloudsight-change-set.png" width="475" alt="The preview listed 11 additions."></p>

The preview listed 11 additions.

### Monitor CloudFormation events during creation

<p align="center"><img src="../evidence/070-cloudsight-create-in-progress.webp" width="1140" alt="The workgroup was still being created at this point."></p>

The workgroup was still being created at this point.

### Check each logical resource after the deployment command returns

<p align="center"><img src="../evidence/080-cloudsight-stack-resources.png" width="419" alt="All 11 resources reached CREATE_COMPLETE."></p>

All 11 resources reached CREATE_COMPLETE.

### Confirm the final stack state in the console

<p align="center"><img src="../evidence/090-cloudsight-stack-complete.webp" width="482" alt="The CloudSight stack reached CREATE_COMPLETE."></p>

The CloudSight stack reached CREATE_COMPLETE.

### Process the minimized capture and compare S3 objects with the local reference

<p align="center"><img src="../evidence/100-cloudsight-ingestion-verified.png" width="800" alt="The function accepted 40 records with zero duplicates or rejections."></p>

The function accepted 40 records with zero duplicates or rejections.

### Exercise duplicate handling, quarantine and replay

<p align="center"><img src="../evidence/200-cloudsight-controls-verified.webp" width="562" alt="Both batch buckets passed public access, encryption and TLS checks. Of four synthetic rows, two passed, one was a duplicate and one failed JSON parsing. Quarantine retained the line number and reason. Replay matched. Conflicting IDs produced no outputs. The 40 original records remained intact."></p>

Both batch buckets passed public access, encryption and TLS checks. Of four synthetic rows, two passed, one was a duplicate and one failed JSON parsing. Quarantine retained the line number and reason. Replay matched. Conflicting IDs produced no outputs. The 40 original records remained intact.

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#analytics-and-reporting"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Analytics and Reporting

I wanted a second calculation before relying on the dashboard. I ran five Athena queries against the same batch and compared every result group with SQLite. The following captures show the dashboard as it appeared during validation. [Explore these results](https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/#sql) in the current interface.

### Run the five Athena queries and reconcile their result groups

<p align="center"><img src="../evidence/110-cloudsight-athena-verified.png" width="800" alt="All five matched. The recovered document still had a ticket in progress."></p>

All five matched. The recovered document still had a ticket in progress.

### Confirm the dedicated reporting workgroup

<p align="center"><img src="../evidence/120-cloudsight-athena-workgroup.webp" width="1200" alt="The console showed the CloudSight workgroup enabled with Athena engine version 3 and IAM authentication."></p>

The console showed the CloudSight workgroup enabled with Athena engine version 3 and IAM authentication.

### Compare recovery intervals and security outcomes

<p align="center"><img src="../evidence/140-recovery-controls.webp" width="1150" alt="The dashboard shows document recovery in 2.230 seconds and EC2 validation in 97.343 seconds after approval."></p>

The dashboard shows document recovery in 2.230 seconds and EC2 validation in 97.343 seconds after approval.

### Inspect the five Athena results

<p align="center"><img src="../evidence/150-query-evidence.webp" width="1150" alt="All queries matched their local comparison. Athena scanned 76,120 bytes in total."></p>

All queries matched their local comparison. Athena scanned 76,120 bytes in total.

### Open the reconciliation query

<p align="center"><img src="../evidence/160-source-reconciliation.webp" width="1150" alt="The SQL limits the count to capture-v1 and groups rows by dataset."></p>

The SQL limits the count to capture-v1 and groups rows by dataset.

### Review the nine sources and processing checks

<p align="center"><img src="../evidence/170-light-processing-checks.webp" width="1150" alt="The light view shows the source totals, 40 accepted records, the receipt and the result settings."></p>

The light view shows the source totals, 40 accepted records, the receipt and the result settings.

### Check document governance and access alerts

<p align="center"><img src="../evidence/180-controls-light.webp" width="1150" alt="One confidential document had protected viewing enabled. Nine completed submissions had no matching classification record."></p>

One confidential document had protected viewing enabled. Nine completed submissions had no matching classification record.

### Inspect the linked request in the archived report

<p align="center"><img src="../evidence/190-ticket-recovery-match.webp" width="1150" alt="The restored document passed its integrity check. The linked ticket was still in progress at capture time."></p>

The restored document passed its integrity check. The linked ticket was still in progress at capture time.

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#security-and-governance"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Security and Governance

The totals and the recovery follow-up were in the same results bucket. I tested whether a reader could open the approved result while the more detailed file stayed restricted. I also checked the rejection metric from the earlier QA run.

### Confirm the test objects before assuming the reader role

<p align="center"><img src="../evidence/380-cloudsight-operator-preflight.webp" width="835" alt="Confirm the test objects before assuming the reader role"></p>

The operator verified six objects and the workgroup scan limit. CloudWatch reported a nonzero RejectedRecords metric in the preceding 24 hours. The preflight created no role.

### Test the reporting role and remove its temporary stack

<p align="center"><img src="../evidence/390-cloudsight-reader-verified.webp" width="671" alt="Test the reporting role and remove its temporary stack"></p>

The reporting role inspected the workgroup and Glue table. S3 permitted the curated batch and source totals CSV. It returned AccessDenied (403) for the four other files. All six ETags matched the operator’s baseline. The temporary stack reached DELETE_COMPLETE.

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#event-driven-analytics"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Event-Driven Analytics

The queue had moved on since the original report. I added a separate consumer to the existing stream so reporting could follow those changes. The first deployment completed, but the writer could not produce its starting snapshot.

### Establish a fresh baseline alongside the archived report

<p align="center"><img src="../evidence/210-cloudsight-live-baseline.png" width="586" alt="Two source reads agreed on zero open, two in progress and three resolved. The recovery ticket was resolved. The existing notification consumer was enabled."></p>

Two source reads agreed on zero open, two in progress and three resolved. The recovery ticket was resolved. The existing notification consumer was enabled.

### Inspect the live extension before creation

<p align="center"><img src="../evidence/220-cloudsight-live-change-set.png" width="672" alt="The plan listed 11 additions and no changes or deletions. The existing ticket stream remained in place."></p>

The plan listed 11 additions and no changes or deletions. The existing ticket stream remained in place.

### Identify the first failed initialization

<p align="center"><img src="../evidence/230-cloudsight-live-deployment-review.webp" width="721" alt="CloudFormation completed creation. The writer returned ClientError before it could initialize the snapshot."></p>

CloudFormation completed creation. The writer returned ClientError before it could initialize the snapshot.

### Locate the decryption failure

<p align="center"><img src="../evidence/240-cloudsight-writer-kms-denial.png" width="787" alt="The current object was absent. The table scan simulation allowed access. KMS decryption was implicitly denied and CloudTrail recorded a matching writer and key. The event lacked table context."></p>

The current object was absent. The table scan simulation allowed access. KMS decryption was implicitly denied and CloudTrail recorded a matching writer and key. The event lacked table context.

### Stop at the unexpected second resource

<p align="center"><img src="../evidence/250-cloudsight-kms-change-set-review.png" width="668" alt="The first repair preview listed both WriterRole and Writer. The guard stopped execution for review."></p>

The first repair preview listed both WriterRole and Writer. The guard stopped execution for review.

### Trace the dependency to the existing role

<p align="center"><img src="../evidence/260-cloudsight-writer-dependency-reviewed.webp" width="806" alt="The writer change was a dynamic reference to WriterRole.Arn. Code and configuration were unchanged. The plan contained no replacements."></p>

The writer change was a dynamic reference to WriterRole.Arn. Code and configuration were unchanged. The plan contained no replacements.

### Apply the reviewed permission and seed the snapshot

<p align="center"><img src="../evidence/270-cloudsight-kms-repair-seed-verified.png" width="716" alt="The stack reached UPDATE_COMPLETE. The writer retained its code and role binding. Revision 1 matched the source and history. The poll status still showed the earlier KMS error."></p>

The stack reached UPDATE_COMPLETE. The writer retained its code and role binding. Revision 1 matched the source and history. The poll status still showed the earlier KMS error.

### Read the CloudWatch baseline

<p align="center"><img src="../evidence/280-cloudwatch-live-ticket-baseline.webp" width="1150" alt="Revision 1 shows two in progress, three resolved and a resolved recovery ticket."></p>

Revision 1 shows two in progress, three resolved and a resolved recovery ticket.

### Check the next stream poll

<p align="center"><img src="../evidence/290-cloudsight-stream-poll-ok.png" width="684" alt="The live mapping reported OK. The verification matched CloudOps, current data, history and widget revision."></p>

The live mapping reported OK. The verification matched CloudOps, current data, history and widget revision.

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#reporting-validation"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Reporting Validation

I resolved one request and checked both the widget and the history table. Then I created another request. The final query needed to show the new total and preserve both earlier observations.

### Compare the dashboard with CloudOps

<p align="center"><img src="../evidence/310-cloudwatch-live-revision-2.webp" width="1150" alt="Revision 2 shows the same totals and a change of minus one in progress and plus one resolved."></p>

Revision 2 shows the same totals and a change of minus one in progress and plus one resolved.

### Verify the writer trigger and history

<p align="center"><img src="../evidence/320-cloudsight-ticket-stream-verified.png" width="658" alt="The verifier reported a stream trigger at 23:05:58.629 UTC. The source, S3 current object and history agreed. The widget rendered and the notification mapping remained enabled."></p>

The verifier reported a stream trigger at 23:05:58.629 UTC. The source, S3 current object and history agreed. The widget rendered and the notification mapping remained enabled.

### Identify the workgroup selection issue

<p align="center"><img src="../evidence/330-athena-primary-workgroup-selected.webp" width="1150" alt="The primary workgroup showed a missing result location. The project already had a dedicated workgroup."></p>

The primary workgroup showed a missing result location. The project already had a dedicated workgroup.

### Select the existing CloudSight workgroup

<p align="center"><img src="../evidence/340-athena-cloudsight-history-workgroup.webp" width="1150" alt="The editor shows aits-cloudsight-analytics-wg, the ticket_snapshots table and a descending query limited to 20 revisions."></p>

The editor shows aits-cloudsight-analytics-wg, the ticket_snapshots table and a descending query limited to 20 revisions.

### Reconcile the two stored revisions in Athena

<p align="center"><img src="../evidence/350-athena-ticket-snapshot-history.webp" width="1150" alt="Athena returned revision 2 from the stream and revision 1 from initialization. Both total five tickets. Engine v3 reported 0.35 KB scanned, 65 ms in queue and 520 ms of query runtime."></p>

Athena returned revision 2 from the stream and revision 1 from initialization. Both total five tickets. Engine v3 reported 0.35 KB scanned, 65 ms in queue and 520 ms of query runtime.

### Compare CloudOps with revision 3 after a new request

[![CloudOps and CloudWatch after the refresh](../assets/validation.png)](https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/#video)

[▶ Watch the recording](https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/#video) · [Playback notes](RECORDING.md)

### Confirm all three revisions in Athena

The operator ran the [history query](../infrastructure/AITS-CloudSight-Live-v1.1.1/history.sql) again after creating a request. Compare the newest row with the CloudWatch view at 00:24 in the [recording notes](RECORDING.md).

<p align="center"><img src="../evidence/370-athena-three-ticket-revisions.webp" width="1150" alt="Athena returns three revisions. The newest stream row shows one open, one in progress and four resolved."></p>

Revision 3 matches the widget timestamp of 23:21:44.403 UTC. The stream recorded one additional open request, bringing the total to six. The two earlier rows match Figure 350 in every field. The document recovery request remained resolved throughout.

Athena v3 reported 103 ms in queue, 483 ms of query runtime and 0.53 KB scanned. Those statistics describe the history query. The [case study](../README.md#follow-a-ticket) compares these revisions with the original report.

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="../README.md#design-decisions"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>
