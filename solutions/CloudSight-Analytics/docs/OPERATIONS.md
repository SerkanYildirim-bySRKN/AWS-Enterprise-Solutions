# Engineering notes

[Overview](../README.md) · [Evidence](IMPLEMENTATION.md) · [Processor](../infrastructure/AITS-CloudSight-Phase02/src/processor.py)

## What ran

In N. Virginia, the operator deployed the independent CloudFormation stack `aits-cloudsight-analytics` with an unnamed Lambda execution role and `CAPABILITY_IAM`. It has no template parameters. The 11 resources comprise two buckets and their TLS policies, one function, its role and log group, a rejected-record metric filter, a Glue database and table, and an Athena workgroup.

The [capture script](../infrastructure/cloudsight_capture.py) projected selected metadata from eight DynamoDB tables. It filtered DocFlow API publication events within the defined capture window. The table reads occurred sequentially. They describe source snapshots taken during that interval. The script replaced ticket and document identities with aliases and checked exact document versions before export. The data covers the AITS exercises in this account.

The [ingestion runner](../infrastructure/cloudsight_ingest.py) verified the private manifest, expected outcomes, original code fingerprints and S3 protection settings. It wrote a minimized input under `raw/capture-v1/` with a create-only condition. A synchronous Lambda invocation validated each row and produced one curated object under `curated/batch_id=capture-v1/`. The processor records rejected line numbers and reasons separately when needed and writes the receipt last. The runner compared S3 objects and the returned receipt with a local calculation. All 40 records reconciled.

The [Athena runner](../infrastructure/cloudsight_athena.py) checked the data objects, output bucket, Glue schema and workgroup before running five bounded reads. Every table scan specifies a literal batch. It compared the complete grouped results with an in-memory SQLite calculation and inspected S3 result encryption before exporting the report.

| Athena query | Groups | Bytes scanned |
| --- | ---: | ---: |
| [Source totals](../infrastructure/AITS-CloudSight-Phase02/queries/01-source-totals.sql) | 9 | 9,515 |
| [Service follow-up](../infrastructure/AITS-CloudSight-Phase02/queries/02-service-followup.sql) | 1 | 19,030 |
| [Operating outcomes](../infrastructure/AITS-CloudSight-Phase02/queries/03-operating-results.sql) | 20 | 9,515 |
| [Recovery intervals](../infrastructure/AITS-CloudSight-Phase02/queries/04-recovery.sql) | 2 | 9,515 |
| [Document controls](../infrastructure/AITS-CloudSight-Phase02/queries/05-document-controls.sql) | 5 | 28,545 |

Total scanned data was 76,120 bytes. The last two SQL files reproduce the statements embedded in the runner. Group counts answer different questions and overlap.

## Respond to an unexpected result

| Symptom | Inspect first | Action |
| --- | --- | --- |
| Dashboard still shows the old ticket count | Compare CloudOps with state/current.json, the widget timestamp, the mapping’s last poll, Lambda Errors and IteratorAge | If the current object matches, refresh the widget. If the object is stale, inspect the writer and KMS events before considering a new seed. |
| New revision absent from SQL | Check the current revision, its history object, the workgroup, result reuse and the Glue history location | Compare the stored bytes. Let a legitimate retry repair interrupted publication. Preserve a conflicting revision for investigation. |
| Rejections rise | Check AITS/CloudSight RejectedRecords and the batch identifier | Examine line numbers and reason codes. Keep QA results separate. An aggregate metric alone cannot attribute the rejection to a particular submission. |
| Query editor asks for an output location | Check the selected workgroup | Choose aits-cloudsight-analytics-wg. The original primary workgroup needs no change. |
| Unexpected reader access | Review the role policy and both bucket policies | Stop the test and check temporary stack removal. Investigate any independent resource grant. |

The dashboard has error and iterator-age panels. Neither template provisions a separate alarm or an on-call destination.

## Recheck without writing to AWS

For operators with the original private inputs, the scripts expect the Phase 02 folder, the scripts and the original private capture ZIP in the CloudShell home directory. Preserve the original filenames and line endings because the runner checks file hashes. Use the existing files in the original CloudShell session. The checks do not require a new capture.

Run the following from the original AWS CloudShell environment to check the reference SQL locally using the private archive.

```bash
cd ~
python3 -B cloudsight_athena.py
```

To compare the stored S3 objects with the local calculation before teardown, run the following in CloudShell while the stack is available.

```bash
cd ~
python3 -B cloudsight_ingest.py --verify
```

To run the processor's eight offline unit tests from the project’s `infrastructure` directory, use Python 3.

```bash
python3 -B AITS-CloudSight-Phase02/tests.py
```

The test suite covers duplicate handling, invalid input, conflicting identifiers, replay, timestamp order, alert semantics, batch naming and the generated template. The separate [quality-control run](../infrastructure/cloudsight_controls.py) also exercised the deployed processor with synthetic data. Figure 200 records the results. The [restricted-reader test](../infrastructure/cloudsight_access.py) used a temporary IAM role for direct S3 probes. The [AWS result](../evidence/390-cloudsight-reader-verified.webp) confirmed two permitted reads, four denials and deletion of the test stack.

## How the live ticket view works

The [second stack](../infrastructure/AITS-CloudSight-Live-v1.1.1/cloudsight-live.json), `aits-cloudsight-live`, added its own consumer to the existing ticket stream. The writer recalculates the counts and reads the recovery link. It saves a new revision only when the aggregate changes. Several changes can therefore appear as a single revision. The design is limited to 100 tickets and a single document recovery link. History cannot reconstruct every individual ticket edit.

The writer conditionally updates `state/current.json` before writing the corresponding history object. A retry checks the existing revision and repairs a missing history object. The widget reads the current state with a separate display role. A successful widget render alone cannot prove the history write succeeded. The verifier compares current and historical bytes for the latest revision. The CloudWatch dashboard also includes panels for writer errors and iterator age. The recording shows the status widget only.

For the [history query](../infrastructure/AITS-CloudSight-Live-v1.1.1/history.sql), use Amazon Athena in **us-east-1**, workgroup **aits-cloudsight-analytics-wg**, database **aits_cloudsight_analytics**. Leave query result reuse off when checking a new revision. Compare the revision, timestamp, three counts, total, linked ticket state and refresh source. The [second history query](../evidence/370-athena-three-ticket-revisions.webp) returned all three stored revisions. Revision 3 has one open ticket, one in progress and four resolved. The stream triggered the update and the linked request remained resolved. Subsequent changes can appear above this row.

The [live notes](../infrastructure/AITS-CloudSight-Live-v1.1.1/README.md) explain the writer permission repair, observed results and source limits. [Recording notes](RECORDING.md) distinguish the backend change time from the operator’s refresh.

## Operation and retention

The dedicated workgroup enforces SSE-S3, a result location in a separate bucket and a 10,000,000-byte scan cutoff per query. The lifecycle rule marks query outputs for expiration after seven days. Lambda log retention is also seven days. The data bucket has no automatic expiration. Repeated queries and storage, S3 requests, Glue, Lambda, CloudWatch and existing application resources can incur charges. Scan statistics alone do not establish the bill.

For a partial run, inspect the receipt first. If bytes differ, preserve the original inputs for investigation. Existing content is never deliberately replaced by the runner. Reusing this capture-specific code against a new snapshot requires a new alias, expected totals and query filters.

The live stack adds a separate private S3 bucket, two Lambda functions and their logs, a dashboard, a Glue table and source reads that can use the CloudOps key. Costs depend on ticket activity, widget refresh frequency, retained objects and queries. No billing amount was measured here.

## Resource removal

The temporary stack reached DELETE_COMPLETE. The [cleanup plan](CLEANUP.md) covers both reporting stacks and their dependencies.

## AWS documentation

[CloudFormation change sets](https://docs.aws.amazon.com/AWSCloudFormation/latest/APIReference/API_CreateChangeSet.html) · [Conditional S3 writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) · [Lambda invocation](https://docs.aws.amazon.com/lambda/latest/dg/invocation-sync.html) · [Athena partition projection](https://docs.aws.amazon.com/athena/latest/ug/partition-projection-dynamic-id-partitioning.html) · [Athena usage controls](https://docs.aws.amazon.com/athena/latest/ug/workgroups-setting-control-limits-cloudwatch.html) · [Athena pricing](https://aws.amazon.com/athena/pricing/)
