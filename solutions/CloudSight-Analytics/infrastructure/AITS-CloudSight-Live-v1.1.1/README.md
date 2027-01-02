# AITS CloudSight Analytics · Live ticket dashboard v1.1.1

**by SRKN**

CloudSight reads current ticket totals and the status of the CloudOps request linked to document recovery. The archived Athena report preserves the original observations from all four AITS platforms.

| Observation | Open | In progress | Resolved | Recovery ticket |
| --- | ---: | ---: | ---: | --- |
| Archived Athena report, capture-v1 | 1 | 2 | 2 | In progress |
| CloudOps baseline before the live deployment | 0 | 2 | 3 | Resolved |

## Writer initialization failure and correction

The original live stack reached `CREATE_COMPLETE`. The writer then returned `ClientError` during initialization. S3 had no current snapshot. The stream mapping reported a KMS issue. The IAM simulation allowed the projected table scan and returned an implicit denial for decryption. CloudTrail recorded a denied decrypt request for the writer and the key used by the ticket table. That event lacked the table context.

The original writer policy omitted the permission to use this key. The v1.1 template adds one statement to the existing `WriterRole` inline policy. It allows `kms:Decrypt` on the single key discovered from the table and independently matched to the CloudOps `DataKey`. The request must come through DynamoDB in the stack Region, from the stack account, with the ticket table name and subscriber account in the encryption context. The key ID is a parameter restricted to a key ID format. The key policy, other resource definitions, notification application and Lambda code remain unchanged.

## Deployment outcome

The original preview guard expected only a role modification and stopped on a second entry. Review established that the writer entry was a dynamic dependency on `WriterRole.Arn`. Neither resource required replacement. Version 1.1.1 verified the dependency and the unchanged code before applying the existing change set. The stack reached `UPDATE_COMPLETE`. Initialization succeeded and the subsequent stream poll reported OK.

| Revision | Open | In progress | Resolved | Evidence |
| --- | ---: | ---: | ---: | --- |
| 1 | 0 | 2 | 3 | Initialization, CloudWatch, verifier and Athena |
| 2 | 0 | 1 | 4 | Stream update, CloudWatch, verifier and Athena |
| 3 | 1 | 1 | 4 | CloudOps, refreshed CloudWatch widget and [Athena stream row](../../evidence/370-athena-three-ticket-revisions.webp) |

[Evidence](../../docs/IMPLEMENTATION.md) · [Query](history.sql) · [Screen recording notes](../../docs/RECORDING.md)

The initial deployment and permission repair are complete. The scripts preserve those procedures for engineering review. Repeating the deployment or seeding the writer is unnecessary for a ticket change. The historical verification command below reads the source and stored objects, invokes the display widget and checks its endpoint. It depends on the original local baseline file in the operator’s CloudShell home directory and the existing stacks in us-east-1.

```bash
cd ~/AITS-CloudSight-Live-v1.1.1 &&
python3 -B live.py verify
```

## Architecture and operations

An independent Lambda mapping consumes the existing CloudOps stream. The notification consumer continues independently. Each event signals a refresh. The writer scans the projected ticket and recovery fields twice and compares results before publishing totals. The design is bounded to 100 tickets and one document recovery registration. Concurrent changes may be coalesced. A change to the recovery registry alone does not trigger a refresh.

The writer uses conditional S3 writes for the latest aggregate and one history object per revision. Replaying an unchanged state preserves its revision. CloudWatch reads the latest private aggregate through a separate widget role. Athena uses the Glue history table. Refreshing the dashboard does not run an Athena query.

Monitor Lambda errors and iterator age. The current snapshot time records the latest aggregate change. Source reads, service requests, KMS, Lambda, logs, dashboards, storage and Athena queries can incur charges. The live log groups have seven-day retention. History persists until removed deliberately.

For later teardown, preserve approved evidence and aggregate history. Stop only the new CloudSight mapping and verify that notification processing remains enabled. Identify the live bucket from the live stack outputs. Review and remove only approved live objects. Delete the live stack before the original analytics database. Check the mapping, bucket, dashboard, roles, Lambdas, logs and Glue table. The CloudOps key belongs to the source stack.

## Source and testing

[build.py](build.py) renders [cloudsight-live.json](cloudsight-live.json) with the unchanged [writer](writer.py) and [widget](widget.py) code. [repair.py](repair.py) checks the original and proposed template fingerprints. [live.py](live.py) supports verification after an in-place update. Its CREATE workflow is reserved for a new installation with the same verified capture and source prerequisites. The repair has already been applied to this stack.

Run local tests from this directory with `python3 -B -m unittest discover -p 'tests*.py'`. Tests use simulated AWS responses. CloudShell commands use Boto3.

### AWS references

- [CloudFormation change sources and dynamic evaluations](https://docs.aws.amazon.com/AWSCloudFormation/latest/APIReference/API_ResourceChangeDetail.html)
- [Lambda configuration and code digest](https://docs.aws.amazon.com/lambda/latest/api/API_GetFunctionConfiguration.html)
- [DynamoDB table encryption and encryption context](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/encryption.usagenotes.html)
- [KMS service restrictions and condition keys](https://docs.aws.amazon.com/kms/latest/developerguide/conditions-kms.html#conditions-kms-via-service)
- [CloudFormation change sets](https://docs.aws.amazon.com/AWSCloudFormation/latest/APIReference/API_CreateChangeSet.html)
- [DynamoDB event source mappings](https://docs.aws.amazon.com/lambda/latest/dg/services-dynamodb-eventsourcemapping.html)
- [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
- [CloudWatch custom widgets](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/add_custom_widget_dashboard.html)
