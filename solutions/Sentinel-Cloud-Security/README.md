<p align="center">
  <img src="assets/sentinel.png" width="100%" alt="Sentinel Cloud Security · AWS security monitoring and access governance · by SRKN">
</p>

# Sentinel Cloud Security

**AWS security monitoring, data classification and access governance**

At Awesome IT Support (AITS), employees used [DocFlow Enterprise](../DocFlow-Enterprise/README.md) to submit documents, search their contents and retrieve the original files. DocFlow screened uploads for malware. The security team also needed to know which files contained confidential information and who could read them.

I built Sentinel alongside DocFlow to record AWS management activity, identify sensitive documents and notify security administrators of findings. The first customer report revealed a gap in that design.

**Amazon Macie found three confidential references in the report. DocFlow displayed the classification. The original uploader could still download the file.**

The download followed DocFlow’s existing ownership rule. For the company catalogue, AITS wanted everyone to be able to find the report, only Finance to be able to read it and neither Finance nor IT to be able to export it. I introduced a document policy that checks the employee’s department and the action they request, then tested the decision through the portal and the API.

<p align="center">
<a href="https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/"><strong>Try the access policy simulator ↗</strong></a> &nbsp; · &nbsp; <a href="docs/IMPLEMENTATION.md"><strong>Explore the illustrated implementation</strong></a> &nbsp; · &nbsp; <a href="https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/architecture/"><strong>Open the architecture explorer ↗</strong></a>
</p>

[Architecture](#architecture) · [Design decisions](#design-decisions) · [Classification](#from-finding-to-classification) · [Protected access](#same-document-different-permissions) · [Simulator](#access-policy-simulator) · [Results](#validation-results) · [Integration](#enterprise-integration)

## Architecture

I kept two responsibilities separate. Sentinel records security findings and alerts administrators. DocFlow checks a document’s policy each time an employee requests its contents. That separation let me introduce discovery without moving or modifying employee files.

<p align="center"><a href="https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/architecture/"><img src="architecture/Sentinel-AWS-Architecture.gif" width="100%" alt="Sentinel architecture walkthrough showing audit, discovery, DocFlow integration, authorization and monitoring"></a></p>

**[Explore the six architecture views](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/architecture/)** · [Initial design](architecture/diagrams/proposed.png) · [Integrated design](architecture/diagrams/overview.png) · [Service responsibilities](docs/ARCHITECTURE.md)

## Design decisions

| Business requirement | Engineering decision |
| --- | --- |
| Investigate changes to AWS resources | Deliver CloudTrail management events to a dedicated, encrypted and versioned S3 bucket. |
| Discover sensitive records without disrupting document processing | Run Macie against approved objects and route findings through EventBridge, SQS and Lambda. |
| Avoid applying an old classification to a replacement file | Match the completed discovery result to the exact object key, version and size before updating DocFlow. |
| Let employees find a report without exposing the contents | Separate catalogue visibility, protected viewing and export permissions in the document policy. |
| Explain an access decision to the security team | Send identified notifications through SNS and correlate the activity with pseudonymous CloudWatch records. |

## From finding to classification

I selected a customer report and a service overview for analysis. Both had passed malware screening. I configured a custom Macie identifier for the confidential references in the sample documents.

A finding for the customer report reached Sentinel through EventBridge and SQS. Lambda recorded the finding in DynamoDB and [notified the security team](evidence/43-monitor-only-notification.webp). The notice showed that Sentinel had left the source document in place.

The service overview produced no finding. Silence alone could also mean the job had missed the file. I checked the completed discovery result for each version before applying either classification.

| Document | Custom identifier matches | Catalogue policy |
| --- | ---: | --- |
| Confidential Customer Report | 3 | Finance may preview the contents. Exports are blocked. |
| Public Service Overview | 0 | Explicitly shared with authenticated employees. Normal downloads remain available. |

<p align="center"><a href="evidence/50-live-docflow-classification.webp"><img src="evidence/50-live-docflow-classification.webp" width="900" alt="DocFlow shows the confidential report and the service overview with no custom identifier matches"></a></p>

<sub>Both files completed processing. The classification column answers a separate question about their contents.</sub>

[Follow the discovery job](docs/IMPLEMENTATION.md#sensitive-data-discovery) · [Trace the finding](docs/IMPLEMENTATION.md#security-event-processing) · [Review the catalogue policy](docs/IMPLEMENTATION.md#document-governance)

## Same document, different permissions

I signed in as a Finance employee, opened **Company documents** and selected the customer report. The portal displayed a protected page of the original PDF. I could also read the extracted text. I repeated the same steps as an IT employee.

<table>
<tr><th width="50%">Finance · Protected preview</th><th width="50%">IT · Restricted catalogue entry</th></tr>
<tr><td><a href="evidence/62-finance-confidential-preview.webp"><img src="evidence/62-finance-confidential-preview.webp" alt="Finance views the protected customer report"></a></td><td><a href="evidence/61-it-confidential-restricted.webp"><img src="evidence/61-it-confidential-restricted.webp" alt="IT finds the same report and sees restricted access"></a></td></tr>
<tr><td>Finance can read rendered pages. The portal withholds the original file and result downloads.</td><td>IT can identify the report and see its classification. The API withholds the contents.</td></tr>
</table>

I then opened the service overview with [Finance](evidence/63-finance-public-download-controls.webp) and [IT](evidence/64-it-public-download-controls.webp). Both employees still had the usual download controls. The restriction followed the document policy.

## Access policy simulator

<p align="center"><a href="https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/"><img src="assets/simulator.png" width="920" alt="Open the simulator to compare Finance and IT access to the customer report"></a></p>

Start with [Finance previewing the report](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#finance/report/preview). Switch to IT while keeping the same file and action. Then try [downloading the original as Finance](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#finance/report/download). The preview permission ends at the viewer.

The simulator uses the recorded policy and links each scenario to supporting evidence. It runs in the browser without contacting AWS or sending alerts.

## Validation results

### Direct API checks

I used the same report ID in two authenticated sessions. Direct requests let me check the authorization rule independently of which controls the portal displayed.

| Confidential report request | Finance | IT |
| --- | --- | --- |
| Catalogue metadata | **200** · Details | **200** · Limited details |
| Original preview | **200** · Protected page | **403** · Denied |
| Extracted text preview | **200** · Protected page | **403** · Denied |
| Original download | **403** · Denied | **403** · Denied |
| Result export | **403** · Denied | **403** · Denied |

**All ten requests matched the policy.** The two metadata responses explain why the status code alone cannot establish what an employee saw. Both requests succeeded, but IT received fewer details.

[Finance API checks](evidence/66-finance-api-authorization.webp) · [IT API checks](evidence/65-it-api-authorization.webp) · [Full validation record](docs/VALIDATION.md)

### What reached the security team

An investigator needs to distinguish an employee opening an approved preview from an attempt to take a copy. I included the employee, department, document, action and outcome in the security notice. CloudWatch retained a separate activity record with a pseudonymous employee reference.

<table>
<tr><th width="50%">Finance · Preview allowed</th><th width="50%">IT · Download denied</th></tr>
<tr><td><a href="evidence/68-finance-preview-email.webp"><img src="evidence/68-finance-preview-email.webp" alt="Security administrator receives an allowed Finance preview notice"></a></td><td><a href="evidence/70-it-denied-download-email.webp"><img src="evidence/70-it-denied-download-email.webp" alt="Security administrator receives a denied IT download notice"></a></td></tr>
</table>

[CloudWatch recorded seven publications](evidence/72-cloudwatch-alert-publication.webp) and no matching publish failures in the 30-minute review window. I separately confirmed receipt of messages for a Finance preview, an IT metadata request and denied original downloads by both employees. A routine download of the shared overview generated no new confidentiality alert.

[Follow the monitoring checks](docs/IMPLEMENTATION.md#security-monitoring) · [Investigate an alert](docs/OPERATIONS.md)

## Enterprise integration

[DocFlow Enterprise](../DocFlow-Enterprise/README.md) handles intake, malware screening and extraction. Sentinel adds classification and monitoring. The DocFlow API enforces the access decision.

[CloudSight Analytics](https://aws.bysrkn.com/architecture/enterprise/#view-dashboard) exposed a coverage question across the two systems. Of 11 completed submissions, only two had matching classification records. The other nine stayed in a separate reporting group so that missing evidence could never be mistaken for a completed scan with zero matches.

CloudSight also reads Sentinel’s incident registry. It distinguishes the monitored DocFlow finding from a separate containment test. During the [Resilience Cloud recovery workflow](https://aws.bysrkn.com/architecture/enterprise/#view-4), security notifications used Sentinel’s SNS topic while operational notices used the [CloudOps Enterprise](../CloudOps-Enterprise/README.md) topic. Recovery approval remained a separate operator decision.

[Review the classification query results](../DocFlow-Enterprise/docs/ENGINEERING.md#classification-results) · [Open Sentinel on the enterprise map](https://aws.bysrkn.com/architecture/enterprise/#view-3)

## Engineering resources

| Resource | What to explore |
| --- | --- |
| [Illustrated implementation](docs/IMPLEMENTATION.md) | Follow the investigation from the audit trail to the final notification. |
| [Architecture](docs/ARCHITECTURE.md) · [Explorer source](architecture/explorer-source/README.md) | Trace component responsibilities and inspect the diagrams. |
| [Access model](docs/SECURITY.md) · [Validation](docs/VALIDATION.md) | Compare policy rules with the observed outcomes. |
| [Operations](docs/OPERATIONS.md) · [AWS references](docs/REFERENCES.md) | Review an alert and locate the relevant service documentation. |
| [CloudFormation examples](infrastructure/README.md) · [Simulator source and tests](simulator/README.md) | Inspect the infrastructure patterns and exercise the access rules locally. |

**Designed and implemented by SRKN · Awesome IT Support (AITS)** · [AWS Enterprise Solutions](../../README.md#enterprise-solutions)
