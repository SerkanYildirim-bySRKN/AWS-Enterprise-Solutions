# Architecture and design decisions

[Project overview](../README.md) · [Interactive architecture](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/architecture/)

Sentinel is an independent AWS security layer integrated with the existing DocFlow enterprise document platform. The scope is cloud management-event auditing, deliberate sensitive-data discovery, business document governance and monitoring of qualifying confidential activity.

## Architecture views

| View | Responsibility |
|---|---|
| [Final overview](../architecture/diagrams/overview.png) | How the existing portal, independent discovery, event processing and security operations fit together. |
| [Audit](../architecture/diagrams/audit.png) | Regional management-event records delivered to an independent private S3 repository. |
| [Data discovery](../architecture/diagrams/discovery.png) | Macie jobs, encrypted object results and scoped finding delivery. |
| [DocFlow integration](../architecture/diagrams/integration.png) | Existing malware gate and extraction workflow alongside classification reconciliation. |
| [Identity and access](../architecture/diagrams/access.png) | Department identities, document-specific entitlements, protected content and server-side authorization. |
| [Monitoring](../architecture/diagrams/monitoring.png) | Identified notifications, pseudonymous audit records and administrator review. |

Solid lines trace requests, data and workflow events. Dashed lines show authorization relationships. Compare the [initial design](../architecture/diagrams/proposed.png) with the final overview to see where the catalogue policy and employee activity monitoring entered the system.

## Service selection

| Service | Architectural role and rationale |
|---|---|
| AWS CloudTrail | Retain independent management-event evidence; do not conflate management events with comprehensive object access auditing. |
| Amazon S3 | Separate private repositories for audit records, original business objects and discovery results. Version identity allows a classification to be bound to the object analyzed. |
| Amazon Macie | Analyze approved S3 objects against a custom identifier. Detailed results support independent confirmation of both positive and no-match cases. |
| AWS KMS | Encrypt the detailed discovery results with a dedicated customer-managed key. Key access needs its own permissions and retention planning. |
| Amazon EventBridge | Match genuine Macie finding events by configured scope, separating sandbox and monitor-only business paths. |
| Amazon SQS | Decouple security event delivery from handler execution; queue/retry behavior requires monitoring. |
| AWS Lambda | Interpret findings in the Sentinel handler; separately evaluate business access in the DocFlow API. Keep service identities and permissions scoped. |
| Amazon DynamoDB | Retain finding records and document-specific classification and access policy. Separation avoids treating discovery output as a business grant. |
| Amazon Cognito | Retain authenticated identities and department groups; current group membership informs authorization and identified alerts. |
| Amazon API Gateway | Authenticate employee routes with the existing JWT authorizer; backend checks remain necessary for each document and requested action. |
| Amazon CloudFront | Deliver the existing DocFlow portal; updated navigation and viewer do not replace the application processing pipeline. |
| GuardDuty Malware Protection for S3 | Continue the established malware screening gate; malware classification and sensitive-data discovery address different risks. |
| AWS Step Functions, Amazon Textract | Preserve the existing asynchronous, clean-only processing and text extraction workflow from DocFlow Enterprise. |
| Amazon CloudWatch | Capture structured application activity and publication events; use Logs Insights to correlate outcomes. |
| Amazon SNS | Notify authorized security administrators through the existing security topic. A published event and actual delivery are distinct evidence. |
| AWS IAM, AWS CloudFormation | Scope service authorization and manage infrastructure changes through reviewed Infrastructure as Code. |

## Two independent paths

**Discovery.** A finding reaches the Sentinel handler through EventBridge and SQS. The handler records it and alerts the administrator. A separate review compares detailed Macie results with the document version before publishing a classification. This also covers completed analyses that produced no findings.

**Access.** API Gateway validates the signed-in employee’s token. The DocFlow backend checks the document version, classification, policy, operation and current Cognito group. The application can return limited metadata, render a protected page or deny a download. The two paths meet at the document record. A new finding alone cannot grant an employee access.

## Design trade-offs

The separate review step adds work and leaves a period in which a new document may have no classification record. CloudSight reports that group separately. Rendering a page adds compute and latency, but lets Finance read a report without receiving an original download URL. Activity notifications can grow with each page request, so operations teams need a plan for grouping related events.

[Compare the access decisions](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/) · [Review the operating procedure](OPERATIONS.md)
