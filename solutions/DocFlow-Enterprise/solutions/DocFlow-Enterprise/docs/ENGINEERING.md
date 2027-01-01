# DocFlow Enterprise engineering notes

[DocFlow overview](../README.md) · [Illustrated implementation](IMPLEMENTATION.md) · [Test results](TESTING.md)

## How the stack evolved

I deployed the foundation in N. Virginia on December 25, 2026. I used the same CloudFormation stack for both updates so existing records, queues and stored files remained available as I added new controls.

| Version | Change | What I checked before proceeding |
| --- | --- | --- |
| [Foundation](../infrastructure/docflow-enterprise/template.yaml) | IAM-signed requests, direct upload, asynchronous extraction and recovery | Unsigned requests failed. A PDF and a JPEG completed. I restored the fault switches and checked both queues. |
| [Malware protection](../infrastructure/docflow-enterprise-security-upgrade/template.yaml) | GuardDuty scanning on the incoming prefix and a version-specific read policy | A clean incident report completed. The blocked test object returned HTTP 403. |
| [Employee portal](../infrastructure/docflow-enterprise-portal/template.yaml) | CloudFront, Cognito, owner index and authenticated routes | Each synthetic employee saw a separate workspace. The API denied the first employee access to the Finance invoice. |

The templates capture the portal at the end of the December 25 deployment. The later classification and reporting integrations belong to the wider enterprise environment. The [architecture notes](ARCHITECTURE.md) trace the request from the browser to private result storage.

## Authorization boundaries

The employee browser signs in using an authorization code with PKCE. The API uses the token subject to identify the owner. The document list uses an owner index, while the single-document routes independently check the requested record. The [API implementation](../infrastructure/docflow-enterprise-portal/src/api.py) also contains the separate IAM-authorized operator paths.

Short-lived upload and result URLs convey access to one operation. Anyone holding a valid URL can use it during its lifetime. The application must keep those values out of logs, tickets and analytics. [Security controls](SECURITY.md) describes the scan policy and access model.

## Classification results

CloudSight compared submission outcomes with classification records in the December 28 Athena batch. The query returned the following groups at 21:34 UTC. A document can finish text extraction before a matching classification appears.

| Outcome | Classification record | Protected view | Documents |
| --- | --- | --- | ---: |
| Completed | Confidential | Enabled | 1 |
| Completed | No custom identifier match | Disabled | 1 |
| Completed | No matching record | Unknown | 9 |
| Blocked | No matching record | Unknown | 2 |
| Validation failed | No matching record | Unknown | 2 |

The first two rows account for both matched documents. The other nine completed submissions are the group to investigate for classification coverage. The [enterprise dashboard](https://aws.bysrkn.com/architecture/enterprise/#view-dashboard) places these figures alongside the other systems.

## Monitoring and lifecycle

The oldest intake message and the number of visible dead-letter messages helped distinguish a slow dispatcher from a failed workflow. I checked the failure emails against the corresponding document IDs and used CloudWatch alarms to track the queue and workflow state. The [operations guide](OPERATIONS.md) lists the response for each alarm.

I retired the deployment during the December 31 enterprise cleanup. The [cost guide](COST-OPTIMIZATION.md) identifies the services that drove usage. The account-wide bill covered several systems, so I did not assign its total to DocFlow.

[Cleanup procedure](CLEANUP.md) · [Local validation](VALIDATION.md) · [AWS references](REFERENCES.md)
