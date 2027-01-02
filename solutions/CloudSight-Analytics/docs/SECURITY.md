# Access and data protection

[Overview](../README.md) · [Architecture](ARCHITECTURE.md) · [Tests](TESTING.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

## Direct object access

The reporting workgroup governs queries. A person with a separate S3 grant could read a result file directly. The access test therefore checked S3 authorization independently from catalog visibility. See [Athena result security](https://docs.aws.amazon.com/athena/latest/ug/querying.html).

![Observed reader permissions](../architecture/reader.png)

The [operator preflight](../evidence/380-cloudsight-operator-preflight.webp) confirmed all six keys existed under the expected bucket owner. The [test runner](../infrastructure/cloudsight_access.py) located the two reports by workgroup, successful query status, normalized SQL digest and exact output location. It created a one-role test stack and verified the assumed identity. A date condition limited the grant and the session requested 900 seconds.

| Target | Result for the temporary role |
| --- | --- |
| Athena workgroup and Glue operations table | Both metadata reads succeeded |
| Curated reporting object for capture-v1 | Read permitted |
| Source totals CSV | Read permitted |
| Minimized raw input | AccessDenied, HTTP 403 |
| Quarantine reasons | AccessDenied, HTTP 403 |
| Curated QA data | AccessDenied, HTTP 403 |
| Recovery follow-up CSV in the same results bucket | AccessDenied, HTTP 403 |

The test requested one byte per object. The policy granted GetObject on two entire objects. S3 authorization to run the probes was separate from permission to inspect the workgroup and table. The role received no permission to submit SQL. An unexpected error such as a missing key fails the negative test. The operator repeated the six probes and checked their ETags. The [captured output](../evidence/390-cloudsight-reader-verified.webp) confirms the expected results and deletion of the temporary stack.

## Runtime boundaries

| Principal | Access used by the design | Boundary |
| --- | --- | --- |
| Capture operator | Resolve the existing application resources, project selected DynamoDB fields and filter publication logs | The local archive contains aliases. Original document contents, user details and ticket descriptions stay outside the report. |
| Batch Lambda | Read the raw key and read or create curated rows, quarantine reasons and receipts. Write its own logs | The execution role has no permissions to change source applications. It writes only to the reporting bucket and its log group. |
| Live writer | Read the ticket stream, scan selected ticket and registry fields, read or write snapshot objects and list the live bucket | The writer needs the ticket key through DynamoDB. No ticket mutation is part of its policy. |
| Display Lambda | Read the current S3 aggregate and write its own logs | The execution role has no ticket scan or history read grant. |
| Temporary report reader | Inspect two metadata resources and read two designated files | The test role was removed with its stack. |

## The missing decrypt permission

The [denial](../evidence/240-cloudsight-writer-kms-denial.png) matched the writer and the table key. The recorded event did not include the table context. The repair used the context that DynamoDB supplies for the table, constrained by the key, service, caller account, table name and subscriber account. The operator verified the role dependency and checked the function code before and after the update.

See [the incident record](../infrastructure/AITS-CloudSight-Live-v1.1.1/README.md), [DynamoDB encryption context](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/encryption.usagenotes.html) and [KMS service conditions](https://docs.aws.amazon.com/kms/latest/developerguide/conditions-kms.html#conditions-kms-via-service).

## Data handling

The two templates configure all three buckets with bucket-owner enforcement, Block Public Access, SSE-S3 defaults and a policy denying insecure transport. Figure 200 verified the two batch buckets at runtime. The live verifier checked encryption on the snapshot objects. The project uses managed service endpoints in us-east-1. The templates create no public application endpoint or new VPC.

Publish only the reviewed aggregates and evidence. Protect the source ZIP, query execution log, original screen recording and any unredacted screenshots separately. Do not place AWS credentials in the HTML, source tree or archived command output.
