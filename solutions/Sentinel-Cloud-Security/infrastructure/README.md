# CloudFormation examples

These two independent examples illustrate storage isolation and finding delivery. They omit the employee application and environment-specific permissions.

| Example | Pattern demonstrated |
|---|---|
| [Security foundation](examples/security-foundation.example.yaml) | Private, versioned, encrypted S3 storage; TLS enforcement; independently retained DynamoDB policy storage. |
| [Security monitoring](examples/security-monitoring.example.yaml) | Scoped Macie finding matching using account, region, bucket and prefix; exact-topic SNS publish permission. The example rule is disabled. |

The monitoring rule starts disabled. The queue and topic are parameters, and the example table uses a simplified key. Review the resources as design examples. They do not deploy the complete Sentinel integration.

## AWS references

[CloudFormation template anatomy](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/template-anatomy.html), [S3 bucket resource](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-resource-s3-bucket.html), [DynamoDB table resource](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-resource-dynamodb-table.html), [EventBridge rule resource](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-resource-events-rule.html), [IAM policy resource](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-resource-iam-policy.html).
