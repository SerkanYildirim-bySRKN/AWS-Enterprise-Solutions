# Cost and lifecycle

DocFlow used managed services without a dedicated EC2 fleet, RDS database or NAT gateway. Scan volume, page count, state transitions and retention all contributed to cost. The shared AWS bill did not isolate DocFlow spend.

| Service | Principal cost driver |
|---|---|
| GuardDuty S3 Malware Protection | Objects scanned and data scanned; unscoped detector features may have separate charges |
| Textract | Pages processed and API feature |
| S3 | Stored data and versions, request and transfer volume, lifecycle/storage class |
| Step Functions Standard | State transitions, including scan/poll/retry loops |
| Lambda, API Gateway | Requests and duration; logs and data transfer |
| SQS, SNS, EventBridge | Requests/events/delivery; polling and retries |
| DynamoDB on-demand | Read/write requests and storage |
| CloudWatch | Log ingestion/storage and alarms; optional enhanced monitoring/tracing can cost more |
| CloudFront | Requests, delivery, invalidations outside allowance / selected pricing plan |
| Cognito | MAUs and enabled features |

Templates use scoped incoming-prefix protection, on-demand DynamoDB, bounded workflow waits/retries, 14-day object lifecycle (see per-bucket rules) and seven-day application logs. The portal static assets are served by CloudFront. See the [AWS pricing pages](REFERENCES.md).

Before a short break, stop file submissions and check for running workflows, messages and faults. Leaving the stack idle can still incur costs for alarms, stored objects/versions, logs and requests. For an extended break, archive evidence privately and delete the project stack following the safe cleanup guide. Verify costs in Billing → Cost Explorer and Budgets for actual account usage; cost reporting can lag. AWS Budgets alerts are not an automatic spending cap.
