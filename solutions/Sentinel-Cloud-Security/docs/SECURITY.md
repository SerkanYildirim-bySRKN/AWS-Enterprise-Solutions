# Security and access governance

[Project overview](../README.md) · [Validation](VALIDATION.md)

## How a request is evaluated

1. Cognito authenticates the employee. API Gateway validates the JWT, and the backend checks the active employee profile and current group membership.
2. The API identifies the document and version. Classification describes the analyzed content. An explicit policy defines who can discover, preview and export it.
3. The API checks the requested action. A catalogue entry can be visible even when its preview and export routes return HTTP 403.
4. For qualifying confidential activity, the application logs the decision and sends a notice to authorized recipients. Document contents, tokens and download links stay out of the notice.

## Demonstrated policy

| Control | Confidential company document | Shared no-match control |
|---|---|---|
| Catalogue | Visible to authenticated employees | Visible to authenticated employees |
| Content entitlement | Explicit Finance group | Authorized shared access |
| Unauthorized employee | Limited catalogue metadata only | Normal shared access |
| Original and extracted text | Protected in-dialog page views for Finance | Existing normal details and export controls |
| Source/results export | Denied to both demonstrated roles | Allowed |
| Activity alerts | Qualifying metadata, preview and denied-export requests | Excluded from confidentiality alerts |

Finance and IT are tested synthetic personas; HR is configured but not tested. The confidential report was initially assigned to a departmental workspace, then published to the company catalogue with Finance as the authorized viewer group. This distinguishes discoverability from permission.

## Boundaries of the controls

The classification workflow covers reviewed versions of selected objects. An unclassified private upload retains its original owner policy. An absent result cannot establish that the object was analyzed. A completed result with no matches describes only the configured identifier.

The protected viewer sends rendered pages. It restricts ordinary application exports, but an authorized employee can still capture the screen. Separate IAM and S3 permissions govern privileged storage access.

The audit trail records requests and decisions. An allowed preview does not establish that someone read the entire report. A denied download records an attempt. Confirm receipt of alerts separately from publication.

[See the API checks](VALIDATION.md#direct-api-validation) · [Compare permissions](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/)
