# Explore the implementation

I started with an audit trail for AWS changes. The customer report then took the investigation into DocFlow, where a single document raised three questions. Who can find it, who can read it and who can take a copy?

<p align="center">
  <a href="#security-foundation" title="Security Foundation · CloudTrail and private audit logs"><img src="../assets/navigation/area-foundation.png" width="276" alt="Security Foundation · CloudTrail and private audit logs"></a>
  <a href="#sensitive-data-discovery" title="Sensitive Data Discovery · Macie and custom identifiers"><img src="../assets/navigation/area-discovery.png" width="276" alt="Sensitive Data Discovery · Macie and custom identifiers"></a>
  <a href="#security-event-processing" title="Security Event Processing · Findings, queues and alerts"><img src="../assets/navigation/area-events.png" width="276" alt="Security Event Processing · Findings, queues and alerts"></a>
</p>

<p align="center">
  <a href="#document-governance" title="Document Governance · Classification and sharing"><img src="../assets/navigation/area-governance.png" width="276" alt="Document Governance · Classification and sharing"></a>
  <a href="#protected-access" title="Protected Access · Department and API checks"><img src="../assets/navigation/area-access.png" width="276" alt="Protected Access · Department and API checks"></a>
  <a href="#security-monitoring" title="Security Monitoring · Activity logs and notifications"><img src="../assets/navigation/area-monitoring.png" width="276" alt="Security Monitoring · Activity logs and notifications"></a>
</p>

## Security Foundation

### Keeping an independent audit trail

I wanted to investigate changes to the AWS environment even if the document application was unavailable. I configured CloudTrail to deliver management events to a dedicated S3 bucket and enabled encryption, versioning and private access.

![Initial security design](../architecture/diagrams/proposed.png)

The initial design covered audit, discovery and notifications. The later document policy grew out of the download test.

<p align="center"><a href="../evidence/02-audit-log-delivery.png"><img src="../evidence/02-audit-log-delivery.png" width="900" alt="Two CloudTrail log objects arrived in the audit bucket."></a></p>

<sub>Two CloudTrail log objects arrived in the audit bucket.</sub>

This check established management-event delivery. A question about a particular employee’s preview needed application-level evidence, which I added to the API later.

[Audit architecture](../architecture/diagrams/audit.png) · [S3 and DynamoDB example](../infrastructure/examples/security-foundation.example.yaml)

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#sensitive-data-discovery" title="Next · Sensitive Data Discovery"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Sensitive Data Discovery"></a>
</p>

## Sensitive Data Discovery

### Checking business content after malware screening

I selected two synthetic files with different contents. The customer report contained known confidential references. The service overview gave me a way to test what a completed analysis with no matches looked like.

I configured a custom data identifier in Amazon Macie and limited the job to the approved documents. I stored detailed results in a separate S3 repository encrypted with a customer-managed KMS key.

<p align="center"><a href="../evidence/13-custom-identifier.webp"><img src="../evidence/13-custom-identifier.webp" width="900" alt="The custom identifier defines the confidential reference pattern used for these documents."></a></p>

<sub>The custom identifier defines the confidential reference pattern used for these documents.</sub>

I needed both the finding and the detailed result. A positive finding starts the notification workflow. A completed result also lets me confirm that a specific version was analyzed when no identifier matched.

[Discovery architecture](../architecture/diagrams/discovery.png)

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#security-event-processing" title="Next · Security Event Processing"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Security Event Processing"></a>
</p>

## Security Event Processing

### Following one finding through the queue

I scoped the EventBridge rule to the DocFlow input location. For this branch, the security team wanted a record and a notification while the business document stayed in place.

<p align="center"><a href="../evidence/28-monitor-rule-pattern.webp"><img src="../evidence/28-monitor-rule-pattern.webp" width="900" alt="The EventBridge pattern narrows the incoming Macie findings to the selected DocFlow scope."></a></p>

<sub>The EventBridge pattern narrows the incoming Macie findings to the selected DocFlow scope.</sub>

I checked the finding against the customer report before following the event downstream. SQS held the event until Lambda could process it. The handler wrote the finding to DynamoDB and published the notification through SNS.

<p align="center"><a href="../evidence/42-docflow-finding-details.webp"><img src="../evidence/42-docflow-finding-details.webp" width="900" alt="The Macie finding identifies the document selected for review."></a></p>

<sub>The Macie finding identifies the document selected for review.</sub>

<p align="center"><a href="../evidence/43-monitor-only-notification.webp"><img src="../evidence/43-monitor-only-notification.webp" width="900" alt="The notification records monitor-only handling. Sentinel took no action against the source object."></a></p>

<sub>The notification records monitor-only handling. Sentinel took no action against the source object.</sub>

The notification confirmed that the security team knew about the file. I opened DocFlow to check what had changed for the employee who uploaded it.

[Event rule example](../infrastructure/examples/security-monitoring.example.yaml)

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#document-governance" title="Next · Document Governance"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Document Governance"></a>
</p>

## Document Governance

### Matching a result to a document

I compared the S3 key, version and analyzed size with the DocFlow record before applying the reviewed classification to DynamoDB. A newer file could reuse the name of an older report. That made the object version essential.

| File | Completed Macie analysis | Decision |
| --- | --- | --- |
| Customer report | Three matches | Mark the reviewed version confidential. |
| Service overview | Zero matches | Record the no-match result. Review sharing separately. |

<p align="center"><a href="../evidence/50-live-docflow-classification.webp"><img src="../evidence/50-live-docflow-classification.webp" width="900" alt="DocFlow shows both classifications beside the processing and malware scan results."></a></p>

<sub>DocFlow shows both classifications beside the processing and malware scan results.</sub>

### Where the original design fell short

I returned to the uploader’s session. The report was labelled confidential, yet the original download still worked. The API was checking ownership. It had no instruction to withhold the file from an owner.

I kept the employee directory in Cognito, added department groups and stored a separate document policy. I published the report to the company catalogue, granted protected viewing to Finance and disabled normal exports. The original uploader received no exception.

<p align="center"><a href="../evidence/60-cognito-department-groups.webp"><img src="../evidence/60-cognito-department-groups.webp" width="900" alt="Finance and IT supplied the two test identities. HR was configured for future use."></a></p>

<sub>Finance and IT supplied the two test identities. HR was configured for future use.</sub>

The service overview had an explicit sharing decision of its own. A zero-match result alone never grants access.

[DocFlow integration](../architecture/diagrams/integration.png) · [Policy rules](SECURITY.md)

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#protected-access" title="Next · Protected Access"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Protected Access"></a>
</p>

## Protected Access

### One catalogue entry, two experiences

I opened the same report from **Company documents** under two employee identities. Finance needed to read the report without taking a copy. IT needed enough information to identify it.

<p align="center"><a href="../evidence/62-finance-confidential-preview.webp"><img src="../evidence/62-finance-confidential-preview.webp" width="900" alt="Finance can open a rendered page inside the protected viewer."></a></p>

<sub>Finance can open a rendered page inside the protected viewer.</sub>

<p align="center"><a href="../evidence/61-it-confidential-restricted.webp"><img src="../evidence/61-it-confidential-restricted.webp" width="900" alt="IT sees the report and its restricted status. The report contents remain unavailable."></a></p>

<sub>IT sees the report and its restricted status. The report contents remain unavailable.</sub>

### Checking ordinary work

A blanket download block would have broken routine sharing. I switched each account to the service overview and checked the original, text and JSON controls.

<p align="center"><a href="../evidence/63-finance-public-download-controls.webp"><img src="../evidence/63-finance-public-download-controls.webp" width="900" alt="Finance retains normal download controls for the shared service overview."></a></p>

<sub>Finance retains normal download controls for the shared service overview.</sub>

<p align="center"><a href="../evidence/64-it-public-download-controls.webp"><img src="../evidence/64-it-public-download-controls.webp" width="900" alt="IT has the same controls for that shared file."></a></p>

<sub>IT has the same controls for that shared file.</sub>

### Testing the API independently

I used the report ID to request metadata, two kinds of preview and two kinds of export in each session. The server had to check the department and the requested operation even when the portal hid a control.

<p align="center"><a href="../evidence/66-finance-api-authorization.webp"><img src="../evidence/66-finance-api-authorization.webp" width="900" alt="Finance received HTTP 200 for metadata and both previews. The two export requests returned HTTP 403."></a></p>

<sub>Finance received HTTP 200 for metadata and both previews. The two export requests returned HTTP 403.</sub>

<p align="center"><a href="../evidence/65-it-api-authorization.webp"><img src="../evidence/65-it-api-authorization.webp" width="900" alt="IT received HTTP 200 for limited metadata. All four requests for content returned HTTP 403."></a></p>

<sub>IT received HTTP 200 for limited metadata. All four requests for content returned HTTP 403.</sub>

[Compare the ten decisions](VALIDATION.md#direct-api-validation) · [Try the IT preview scenario](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/#it/report/preview)

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#security-monitoring" title="Next · Security Monitoring"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Security Monitoring"></a>
</p>

## Security Monitoring

### Reconstructing an access decision

I compared the action and outcome in the application logs with the notices the security team received. Distinct pseudonymous references in CloudWatch let me separate the two employees’ activity. Authorized recipients saw the employee identity and department in the corresponding security email.

<p align="center"><a href="../evidence/67-cloudwatch-access-audit.webp"><img src="../evidence/67-cloudwatch-access-audit.webp" width="900" alt="CloudWatch records the protected preview and the denied action under distinct principal references."></a></p>

<sub>CloudWatch records the protected preview and the denied action under distinct principal references.</sub>

### Confirming which actions generated notices

A successful request can still be relevant to a confidentiality review. I checked the messages generated when Finance requested a protected preview and IT requested limited details.

<p align="center"><a href="../evidence/68-finance-preview-email.webp"><img src="../evidence/68-finance-preview-email.webp" width="900" alt="The Finance notice records an approved preview request."></a></p>

<sub>The Finance notice records an approved preview request.</sub>

<p align="center"><a href="../evidence/69-it-metadata-email.webp"><img src="../evidence/69-it-metadata-email.webp" width="900" alt="The IT notice describes a restricted metadata request. No confidential page was returned."></a></p>

<sub>The IT notice describes a restricted metadata request. No confidential page was returned.</sub>

Next I requested the original report as each employee. The policy denied both requests. The Finance denial mattered because the same employee had already been allowed to preview the report.

<p align="center"><a href="../evidence/70-it-denied-download-email.webp"><img src="../evidence/70-it-denied-download-email.webp" width="900" alt="The IT download attempt was denied and reported."></a></p>

<sub>The IT download attempt was denied and reported.</sub>

<p align="center"><a href="../evidence/71-finance-denied-download-email.webp"><img src="../evidence/71-finance-denied-download-email.webp" width="900" alt="The Finance download attempt was also denied and reported."></a></p>

<sub>The Finance download attempt was also denied and reported.</sub>

### Checking publication separately from delivery

I queried the API log group for both published and failed notification events. The final service overview download supplied a control case. It produced no new confidentiality notification.

<p align="center"><a href="../evidence/72-cloudwatch-alert-publication.webp"><img src="../evidence/72-cloudwatch-alert-publication.webp" width="900" alt="CloudWatch shows seven publication events and no matching failures in the selected 30-minute window."></a></p>

<sub>CloudWatch shows seven publication events and no matching failures in the selected 30-minute window.</sub>

The log query measures publication. The four emails above establish receipt for those examples. For an investigation, I would use the request outcome to distinguish an attempted export from a successful transfer.

[Run the monitoring query](OPERATIONS.md) · [Return to the case study](../README.md) · [Explore the simulator](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/)

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
</p>
