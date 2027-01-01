<p align="center">
  <img src="assets/docflow.png" width="100%" alt="DocFlow Enterprise, secure serverless document processing on AWS, by SRKN">
</p>

# DocFlow Enterprise

I built DocFlow Enterprise for Awesome IT Support (AITS) so employees could submit purchase orders, invoices and receipts, track their progress and retrieve the original files alongside searchable text and JSON.

The support team needed to know why a document stopped. A malformed PDF calls for a replacement file. A malware alert calls for restricted access. A processing fault might require a retry. I designed the workflow to tell those outcomes apart and tested each one through the API or the employee portal.

**[Explore the illustrated implementation guide](docs/IMPLEMENTATION.md)** · **[Watch the portal demonstrations](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/)**

[Architecture](#architecture) · [Design decisions](#design-decisions) · [Employee workflow](#employee-workflow) · [Access controls](#access-controls) · [Recovery](#recovery) · [Enterprise integration](#enterprise-integration) · [Source and evidence](#source-and-evidence)

## Architecture

Employees sign in with Amazon Cognito. API Gateway validates the access token, then Lambda creates a document record in DynamoDB and issues a short-lived upload authorization. The browser sends the file directly to a private S3 bucket.

<p align="center">
  <a href="https://aws.bysrkn.com/solutions/DocFlow-Enterprise/architecture/"><img src="architecture/DocFlow-AWS-Architecture.gif" alt="DocFlow architecture walkthrough showing the service overview, document processing, identity controls and recovery paths" width="100%"></a>
</p>

**[Open the architecture explorer](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/architecture/)** · [Overview](architecture/overview.png) · [Processing](architecture/processing.png) · [Security](architecture/security.png) · [Recovery](architecture/reliability.png)

S3 sends an event to Amazon SQS. A dispatcher starts a Step Functions workflow while GuardDuty scans the upload. The worker checks the scan result for the exact object version before it reads the file. For a valid, clean document, Amazon Textract extracts the text and the workflow stores the results in a separate private bucket.

## Design decisions

| Requirement | Design choice | Evidence |
| --- | --- | --- |
| Keep files private | CloudFront serves the portal from a private S3 origin. The API authorizes uploads and downloads separately. | [CloudFront configuration](evidence/screenshots/04-employee-portal-cloudfront-settings.webp) |
| Keep an unscanned file away from extraction | The worker waits for a clean scan tag. The bucket policy also restricts reads. | [Blocked version and S3 denial](evidence/screenshots/03-malware-protection-eicar-tag-denial.webp) |
| Limit each employee to their own records | Lambda derives the owner from the Cognito subject and checks each requested record. | [Employee ownership checks](#access-controls) |
| Recover work at the point of failure | A failed workflow can start a new attempt. An event that never reached the workflow can return through SQS. | [Recovery comparison](#recovery) |

## Employee workflow

I submitted two purchase orders and a JPEG receipt from one employee account. The demonstrated purchase order returned 90 lines over two pages. The receipt returned 31 lines from one image. I then submitted two files that needed different responses.

<p align="center">
  <a href="evidence/screenshots/04-employee-portal-portal-final-dashboard.webp"><img src="evidence/screenshots/04-employee-portal-portal-final-dashboard.webp" alt="Employee dashboard with three completed uploads, one blocked file and one invalid document" width="900"></a>
</p>

<sub>The dashboard groups two submissions under Failed / blocked. Their individual records explain what the employee can do next.</sub>

| Portal recording | Observed result |
| --- | --- |
| [Purchase order](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#purchase-order) | The employee could review the extracted text from both pages. |
| [Receipt](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#receipt) | The employee could search the extracted receipt text. |
| [Malware screening](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#blocked) | GuardDuty flagged the harmless EICAR test signature. Processing stopped before extraction. |
| [Malformed PDF](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#invalid) | Security screening passed. Document validation rejected the file and disabled retry. |
| [Result retrieval](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#results) | The employee retrieved the original, plain text and JSON from a completed record. |

## Access controls

I signed in as a second employee in Finance. The [new workspace](evidence/screenshots/05-employee-isolation-finance-empty.webp) was empty. After Finance submitted a [service invoice](evidence/screenshots/05-employee-isolation-finance-invoice-completed.webp), I returned to the first account and checked both the list and the API.

The [first workspace](evidence/screenshots/05-employee-isolation-original-user-five.webp) still showed five documents. I then requested the Finance invoice by its known document ID from the first session.

<p align="center">
  <a href="evidence/screenshots/05-employee-isolation-api-ownership-check.webp"><img src="evidence/screenshots/05-employee-isolation-api-ownership-check.webp" width="548" alt="The first employee received HTTP 200 for an owned record and HTTP 404 for the Finance record, extracted results and original file"></a>
</p>

<sub>The API returned HTTP 200 for the employee’s own record. The Finance metadata, extracted results and original file each returned HTTP 404.</sub>

I also tested access at the storage layer. GuardDuty tagged the EICAR object with <code>THREATS_FOUND</code>. An S3 metadata request returned HTTP 403, and the [security notification](evidence/screenshots/03-malware-protection-eicar-security-sns.webp) identified the blocked submission.

<p align="center">
  <a href="evidence/screenshots/03-malware-protection-eicar-tag-denial.webp"><img src="evidence/screenshots/03-malware-protection-eicar-tag-denial.webp" width="880" alt="GuardDuty threat result on the test object followed by an S3 HeadObject denial"></a>
</p>

## Recovery

I introduced faults at two different points to determine when to retry the workflow and when to replay a queue message.

| Where processing stopped | How I recovered the document | Result |
| --- | --- | --- |
| A worker failed after the workflow started | I cleared the fault and retried the same document. | [The change request completed on attempt two.](evidence/screenshots/02-failure-recovery-retry-success.webp) |
| The dispatcher failed before starting the workflow | I waited for the event to reach the dead-letter queue, restored the dispatcher and moved the event back to intake. | [The invoice completed on attempt one.](evidence/screenshots/02-failure-recovery-redrive-completed.webp) |

The invoice had already passed through several queue deliveries before its first workflow execution. That distinction explains why its attempt count stayed at one. I checked that [both queues emptied](evidence/screenshots/02-failure-recovery-queues-empty-console.webp) after recovery.

[Follow the recovery tests](docs/IMPLEMENTATION.md#failure-recovery) · [Review the alarm runbook](docs/OPERATIONS.md)

## Enterprise integration

The employee dashboard shows one person’s workspace. On December 28, 2026, I used CloudSight Analytics to review a wider set of DocFlow submissions and compare completed documents with Sentinel classification records.

| CloudSight outcome | Submissions |
| --- | ---: |
| Completed | 11 |
| Blocked during malware screening | 2 |
| Failed document validation | 2 |
| **Total** | **15** |

Two completed submissions matched classification records. One was confidential with protected viewing enabled. The other had no custom identifier match. The remaining nine completed documents had no matching classification record. I kept that group separate because missing classification evidence cannot tell us whether a document contained sensitive data.

[Review the Athena results](docs/ENGINEERING.md#classification-results) · [Explore DocFlow on the enterprise map](https://aws.bysrkn.com/architecture/enterprise/#view-2) · [Open the CloudSight dashboard](https://aws.bysrkn.com/architecture/enterprise/#view-dashboard)

## Source and evidence

| Resource | What to look for |
| --- | --- |
| [Illustrated implementation](docs/IMPLEMENTATION.md) | Deployment commands, original screenshots, portal recordings and recovery checks |
| [Engineering notes](docs/ENGINEERING.md) | Stack evolution, authorization boundaries, operational costs and classification results |
| [CloudFormation and Lambda](infrastructure/README.md) | Three versions of the same stack, worker logic and tests |
| [Employee portal](infrastructure/docflow-enterprise-portal/web/) · [Test documents](application/README.md) | Browser implementation and synthetic inputs |
| [Test results](docs/TESTING.md) · [Security](docs/SECURITY.md) | Expected outcomes, observed responses and control boundaries |
| [Architecture assets](docs/DIAGRAMS.md) · [Explorer source](architecture/explorer-source/README.md) | Editable diagrams, interactive views and validation scripts |

**DocFlow Enterprise · by SRKN** · [AWS Enterprise Solutions](../../README.md#enterprise-solutions)
