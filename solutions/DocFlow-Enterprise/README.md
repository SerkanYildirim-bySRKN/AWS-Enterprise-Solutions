<p align="center">
  <img src="assets/docflow.png" width="100%" alt="DocFlow Enterprise, secure serverless document processing on AWS, by SRKN">
</p>

# DocFlow Enterprise

**Secure document processing and employee self-service on AWS**

DocFlow Enterprise gives employees at Awesome IT Support (AITS) one place to submit purchase orders, invoices and receipts, track their progress and retrieve the original files alongside searchable text and structured JSON.

**When a document stops processing, what should support do next?** A damaged PDF needs a replacement. A suspicious file must stay blocked. If a processing service fails, support should be able to recover the submission without asking the employee to upload it again.

I built a separate path for each case and tested what employees saw in the portal, which alerts reached support and whether the original submission could be recovered.

**[Explore the illustrated implementation](docs/IMPLEMENTATION.md)** · **[Watch the portal demonstrations](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/)**

[Architecture](#architecture) · [Design decisions](#design-decisions) · [Implementation](#implementation-and-validation) · [Results](#results) · [Enterprise integration](#enterprise-integration) · [Source and evidence](#source-and-evidence)

## Architecture

Employees sign in through Amazon Cognito. API Gateway validates the token, and a Lambda function creates a document record in DynamoDB. The browser receives a short-lived upload URL and sends the file directly to a private S3 bucket.

<p align="center">
  <a href="https://aws.bysrkn.com/solutions/DocFlow-Enterprise/architecture/"><img src="architecture/DocFlow-AWS-Architecture.gif" alt="DocFlow architecture showing intake, processing, access controls and recovery" width="100%"></a>
</p>

**[Open the architecture explorer](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/architecture/)** · [Overview](architecture/overview.png) · [Processing](architecture/processing.png) · [Security](architecture/security.png) · [Recovery](architecture/reliability.png)

Once S3 accepts the upload, the employee can leave the page. Amazon SQS holds the event until a dispatcher starts the Step Functions workflow. The worker waits for GuardDuty to clear the exact file version before reading it. For a valid document, Amazon Textract extracts the text, and the workflow stores the results in a separate private bucket. The employee can return to the portal to check the status and retrieve the results.

## Design decisions

| Business objective | Engineering decision |
| --- | --- |
| Keep each employee’s documents private | Derive ownership from the signed-in identity and check it again on every request for a document, result or original file. |
| Keep suspicious uploads away from extraction | Check the scan result in the worker and enforce a second read restriction in S3. |
| Recover a submission without a second upload | Preserve the document record and choose the recovery action based on where processing stopped. |
| Give support enough information to act | Track queue and workflow health in CloudWatch and send distinct failure and security alerts through SNS. |

## Implementation and validation

I updated one CloudFormation stack in three stages. I tested failure recovery first, added malware screening and then brought the workflow into the employee portal.

### 1. Document processing and recovery

I started with the intake API. Signed requests for a PDF and a JPEG completed successfully. The API rejected an unsigned request with HTTP 403. A malformed PDF reached validation and stopped there, avoiding another attempt with the same unusable file.

Then I interrupted two submissions at different points. **The change request needed a second attempt. The invoice recovered on its first.**

| Where processing stopped | How I recovered the submission |
| --- | --- |
| The worker failed after the change request entered the workflow. | I cleared the fault and [retried the same document](evidence/screenshots/02-failure-recovery-retry-success.webp). It completed on attempt two. |
| The dispatcher failed before the invoice entered the workflow. | Repeated deliveries moved the event to the SQS dead-letter queue. I restored the dispatcher and returned the event to the intake queue. |

<p align="center">
  <a href="evidence/screenshots/02-failure-recovery-redrive-completed.webp"><img src="evidence/screenshots/02-failure-recovery-redrive-completed.webp" width="626" alt="Service invoice completed on its first workflow attempt after queue recovery"></a>
</p>

<sub>SQS had delivered the invoice event several times, but the dispatcher had never started its workflow. That explains the first-attempt success after recovery.</sub>

I checked that [both queues were empty](evidence/screenshots/02-failure-recovery-queues-empty-console.webp) before moving on.

[Follow document intake](docs/IMPLEMENTATION.md#document-intake) · [Trace both recovery tests](docs/IMPLEMENTATION.md#failure-recovery)

### 2. Malware screening

I added GuardDuty Malware Protection for S3 and tested it with a clean incident report and the harmless EICAR test signature. The report completed normally. GuardDuty flagged the test file, the workflow stopped before extraction and a [security alert](evidence/screenshots/03-malware-protection-eicar-security-sns.webp) identified the submission.

To check whether storage enforced the same restriction, I requested the blocked file’s metadata directly from S3.

<p align="center">
  <a href="evidence/screenshots/03-malware-protection-eicar-tag-denial.webp"><img src="evidence/screenshots/03-malware-protection-eicar-tag-denial.webp" width="880" alt="GuardDuty threat tag followed by an S3 HeadObject denial"></a>
</p>

<sub>GuardDuty tagged the object version THREATS_FOUND. S3 denied the HeadObject request with HTTP 403.</sub>

[Follow the scan and storage checks](docs/IMPLEMENTATION.md#malware-screening)

### 3. Employee portal

I added a CloudFront portal backed by a private S3 origin and signed in as an employee. I submitted two purchase orders, a receipt, the EICAR test file and a malformed PDF.

<p align="center">
  <a href="evidence/screenshots/04-employee-portal-portal-final-dashboard.webp"><img src="evidence/screenshots/04-employee-portal-portal-final-dashboard.webp" alt="Employee dashboard showing three completed documents and two unsuccessful submissions" width="900"></a>
</p>

**Two files appeared under Failed / blocked.** Opening each record explained the difference. The PDF had passed its malware scan, but the processor could not read it. The employee needed to supply a valid copy. The other file had triggered a security alert and remained blocked. Neither record offered a retry.

For the completed purchase order, I opened the extracted text and retrieved the original file, plain text and JSON from the same record.

[Explore the portal](docs/IMPLEMENTATION.md#employee-portal) · [Follow a submission](docs/IMPLEMENTATION.md#document-processing) · [Watch result retrieval](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#results)

### Access controls

I signed in as a second employee in Finance and submitted a [service invoice](evidence/screenshots/05-employee-isolation-finance-invoice-completed.webp). The first employee’s [dashboard](evidence/screenshots/05-employee-isolation-original-user-five.webp) still showed the same five submissions. That confirmed the list was filtered. Could the first employee still retrieve the invoice by knowing its document ID?

I used the first employee’s session to request the Finance record, its extracted results and the original file directly through the API.

<p align="center">
  <a href="evidence/screenshots/05-employee-isolation-api-ownership-check.webp"><img src="evidence/screenshots/05-employee-isolation-api-ownership-check.webp" width="548" alt="API returned HTTP 200 for an owned record and HTTP 404 for each of three requests for another employee’s invoice"></a>
</p>

<sub>The employee’s own record returned HTTP 200. All three requests for the Finance invoice returned HTTP 404.</sub>

[Review the ownership checks](docs/IMPLEMENTATION.md#ownership-and-monitoring) · [Read the security design](docs/SECURITY.md)

## Results

| Scenario | Observed outcome |
| --- | --- |
| [Purchase order](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#purchase-order) | Textract returned 90 lines across two pages. |
| [Receipt](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#receipt) | Textract returned 31 lines from one JPEG. |
| [Malformed PDF](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#invalid) | The scan was clean. Validation failed and retry was disabled. |
| [EICAR test file](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#blocked) | Processing stopped before extraction. S3 denied access and SNS sent a security alert. |
| Worker failure | The same change request completed on its second workflow attempt. |
| Dispatcher failure | The invoice completed on its first workflow attempt after queue recovery. Both queues emptied. |
| Employee isolation | The API allowed the owner’s request and denied all three requests for the other employee’s invoice. |
| [Result retrieval](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#results) | The employee retrieved the original document, plain text and JSON. |

[Review the complete test results](docs/TESTING.md)

## Enterprise integration

**How many completed documents also had a classification record?** I used CloudSight Analytics to compare DocFlow submissions with records from Sentinel Cloud Security.

Across 15 submissions, 11 completed, two were blocked during screening and two failed validation. Only two of the 11 completed documents had a matching record.

| Classification outcome | Completed documents |
| --- | ---: |
| Confidential, with protected viewing enabled | 1 |
| No custom identifier match | 1 |
| No matching classification record | 9 |

I kept those nine documents in a separate group. A successful extraction tells us that Textract could read a file. It tells us nothing about whether that file contained sensitive information.

[Review the Athena results](docs/ENGINEERING.md#classification-results) · [Explore DocFlow on the enterprise map](https://aws.bysrkn.com/architecture/enterprise/#view-2) · [Open CloudSight Analytics](https://aws.bysrkn.com/architecture/enterprise/#view-dashboard)

## Operations

When a submission stalls, I first check whether a workflow started. The age of the oldest intake message and the dead-letter queue depth help locate a delivery problem. If a workflow did start, its execution history shows where processing stopped.

[Alarm and recovery runbook](docs/OPERATIONS.md) · [Cost considerations](docs/COST-OPTIMIZATION.md) · [Cleanup procedure](docs/CLEANUP.md)

## Source and evidence

| Resource | What it covers |
| --- | --- |
| [Illustrated implementation](docs/IMPLEMENTATION.md) | The build sequence, commands, screenshots and portal demonstrations |
| [Engineering notes](docs/ENGINEERING.md) | Stack changes, authorization decisions and classification results |
| [CloudFormation and Lambda](infrastructure/README.md) | The three stack versions, processing logic and tests |
| [Employee portal](infrastructure/docflow-enterprise-portal/web/) · [Test documents](application/README.md) | Browser code and synthetic business documents |
| [Architecture diagrams](docs/DIAGRAMS.md) · [Explorer source](architecture/explorer-source/README.md) | Editable diagrams and the interactive explorer |

**Designed and implemented by SRKN · Awesome IT Support (AITS)** · [AWS Enterprise Solutions](../../README.md#enterprise-solutions)
