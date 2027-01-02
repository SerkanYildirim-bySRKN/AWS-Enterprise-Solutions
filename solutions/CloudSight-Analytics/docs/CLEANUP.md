# CloudSight cleanup plan

[Overview](../README.md) · [Architecture](ARCHITECTURE.md) · [Tests](TESTING.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

## Before teardown

The operator reported completing the teardown after validation. These are the earlier stack observations and the reference procedure. Only the temporary reader deletion has a direct confirmation in this evidence set.

| CloudFormation stack in us-east-1 | Last confirmed outcome | Action |
| --- | --- | --- |
| `aits-cloudsight-reader-check` | DELETE_COMPLETE after the six-object test | Preserve [Figure 390](../evidence/390-cloudsight-reader-verified.webp). There is no need to repeat the test or delete this stack again. |
| `aits-cloudsight-live` | UPDATE_COMPLETE, followed by three observed revisions | First reporting stack to remove. |
| `aits-cloudsight-analytics` | CREATE_COMPLETE, followed by successful ingestion and queries | Remove after the history table. |

## Read-only inventory

In an authorized AITS operator session, confirm the account privately and select N. Virginia. These AWS CloudShell commands read stack metadata. The second command displays logical names and statuses without exporting resource IDs.

```bash
for stack in aits-cloudsight-live aits-cloudsight-analytics
do
  aws cloudformation describe-stacks --region us-east-1 --stack-name "$stack" \
    --query 'Stacks[0].[StackName,StackStatus]' --output table --no-cli-pager
  aws cloudformation list-stack-resources --region us-east-1 --stack-name "$stack" \
    --query 'StackResourceSummaries[].[LogicalResourceId,ResourceStatus]' --output table --no-cli-pager
done
```

Use the stack **Outputs** and **Resources** tabs privately to record the physical identifiers before deletion. Resolve unexpected resources, drift, protection, active queries or unrecognized bucket content before proceeding. An access denial does not establish absence.

## Removal order after approval

1. **Preserve the work.** Keep the aggregate exports, both history results, code, test evidence and private archive separately. Save any approved named queries and stop new submissions. Confirm no Athena query or batch invocation is running.
2. **Stop live writes.** Locate the exact `TicketUpdates` mapping from the live stack. Disable only that mapping. Confirm it reaches Disabled, the writer is idle and the CloudOps notification mapping stays enabled. Close the dashboard and stop test activity.
3. **Review the live bucket.** Resolve the `LiveBucket` output. Expect `state/current.json` and `history/`. Inspect versions, delete markers, any retention settings and incomplete multipart uploads. Remove only approved CloudSight objects. Emptying a bucket permanently deletes its contents.
4. **Remove the live stack through CloudFormation.** Confirm DELETE_COMPLETE and verify the live bucket, mapping, writer, widget, roles, log groups, dashboard and Glue table `ticket_snapshots` are gone. Confirm the source table, notification mapping and shared data key remain.
5. **Review the analytics stack.** Inspect `aits-cloudsight-analytics-wg` for saved queries and other dependencies. The template sets RecursiveDeleteOption to false. Inspect `aits_cloudsight_analytics` for unexpected tables. Resolve both `DataBucketName` and `ResultsBucketName` against stack resources. Review raw, curated, receipts, quarantine and results prefixes. Check versions, delete markers and incomplete uploads before emptying only the approved buckets.
6. **Remove the analytics stack through CloudFormation.** Confirm DELETE_COMPLETE. Check the two buckets, bucket policies, Glue operations table and database, workgroup, batch Lambda, log group, metric filter and execution role. For DELETE_FAILED inspect the specific stack event, resolve its dependency and retry only the same stack.
7. **Close the review.** Record the last status, independent resource checks, any retained items and a later cost review. Protect the CloudOps application, DocFlow, Sentinel, Resilience, their recovery points, encryption keys and shared notifications. Each has a separate lifecycle.

[Emptying S3 buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/empty-bucket.html) · [Workgroup removal](https://docs.aws.amazon.com/athena/latest/ug/workgroups-create-update-delete.html) · [CloudFormation workgroup options](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-athena-workgroup.html)
