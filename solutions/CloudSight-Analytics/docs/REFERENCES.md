# AWS references

[Overview](../README.md) · [Architecture](ARCHITECTURE.md) · [Tests](TESTING.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

## Data and reporting

- [S3 conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) for replay protection and current-object updates.
- [Partition projection with injected values](https://docs.aws.amazon.com/athena/latest/ug/partition-projection-dynamic-id-partitioning.html) for the batch identifier.
- [Athena result file names](https://docs.aws.amazon.com/athena/latest/ug/querying-finding-output-files.html) and [query results and permissions](https://docs.aws.amazon.com/athena/latest/ug/querying.html).
- [Athena data usage controls](https://docs.aws.amazon.com/athena/latest/ug/workgroups-setting-control-limits-cloudwatch.html) for per-query limits.

## Identity and operations

- [AWS STS AssumeRole](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html) and [global IAM condition keys](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_condition-keys.html) for the temporary reader.
- [S3 GetObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html) for the ranged read and error handling.
- [Lambda with DynamoDB Streams](https://docs.aws.amazon.com/lambda/latest/dg/with-ddb.html) and [CloudWatch custom widgets](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/add_custom_widget_dashboard.html).
- [DynamoDB encryption context](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/encryption.usagenotes.html) and [KMS conditions](https://docs.aws.amazon.com/kms/latest/developerguide/conditions-kms.html).
- [CloudFormation change details](https://docs.aws.amazon.com/AWSCloudFormation/latest/APIReference/API_ResourceChangeDetail.html) for the dynamic role reference.
- [Athena workgroup settings](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-athena-workgroup.html) and [S3 bucket removal preparation](https://docs.aws.amazon.com/AmazonS3/latest/userguide/empty-bucket.html).

The [test matrix](TESTING.md) uses the AITS deployment evidence. [Cost controls](COST-OPTIMIZATION.md) links current pricing pages for estimation.
