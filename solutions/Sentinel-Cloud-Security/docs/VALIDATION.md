# Validation and evidence

[Project overview](../README.md) · [Security model](SECURITY.md)

I used two synthetic employee identities and two business documents. For the confidential report I checked the HTTP responses directly. For the service overview I checked the portal controls and confirmed that an ordinary download produced no new confidentiality alert.

## Evidence by business requirement

| Control | Observed result | Evidence |
|---|---|---|
| Management-event audit delivery | Two log objects delivered to dedicated S3 repository | [CloudTrail delivery](../evidence/02-audit-log-delivery.png) |
| Encrypted detailed-results export | Macie export configured; completed object results used for reconciliation | [Classification workflow](IMPLEMENTATION.md#document-governance) |
| Custom sensitive-data scope | Synthetic confidential pattern selected | [Identifier](../evidence/13-custom-identifier.webp) |
| DocFlow finding route | Scoped rule; genuine positive finding; action NONE | [Rule](../evidence/28-monitor-rule-pattern.webp), [finding](../evidence/42-docflow-finding-details.webp), [monitor-only notice](../evidence/43-monitor-only-notification.webp) |
| Verified classification | Three matches vs zero for the selected exact versions | [Portal classification](../evidence/50-live-docflow-classification.webp) |
| Separate employee roles | Finance and IT tested; HR configured | [Cognito groups](../evidence/60-cognito-department-groups.webp) |
| Central catalogue; differentiated access | Same confidential report, different content entitlement | [Finance](../evidence/62-finance-confidential-preview.webp), [IT](../evidence/61-it-confidential-restricted.webp) |
| Public shared regression | Normal controls for both; final download operator-confirmed | [Finance](../evidence/63-finance-public-download-controls.webp), [IT](../evidence/64-it-public-download-controls.webp) |
| Backend authorization | Ten direct checks matched policy | [Finance](../evidence/66-finance-api-authorization.webp), [IT](../evidence/65-it-api-authorization.webp) |
| Audit correlation | Preview and denial recorded under distinct pseudonymous principal references | [CloudWatch access audit](../evidence/67-cloudwatch-access-audit.webp) |
| Identified access notifications | Actual preview and restricted metadata messages received | [Finance preview](../evidence/68-finance-preview-email.webp), [IT metadata](../evidence/69-it-metadata-email.webp) |
| Forbidden confidential download | Both original-download denial notifications received | [IT](../evidence/70-it-denied-download-email.webp), [Finance](../evidence/71-finance-denied-download-email.webp) |
| Notification publication | Seven published events; no matching publication failures in selected 30 minutes | [CloudWatch publication](../evidence/72-cloudwatch-alert-publication.webp) |

## Direct API validation

| Request | Finance result | IT result |
|---|---|---|
| Metadata | 200 | 200, limited metadata |
| Original preview | 200 | 403 |
| Text preview | 200 | 403 |
| Original source download | 403 | 403 |
| Result download | 403 | 403 |

I tested these ten requests before adding the employee-specific notifications. After that change, both employees repeated the original-download request. Both received HTTP 403, and the security administrator received both notices.

## Interpreting the results

- A zero-match result applies only to the selected identifier and the version analyzed. The explicit sharing policy permits the service overview downloads.
- Finance and IT were exercised through the portal. HR appears in the group configuration only.
- The CloudWatch query covers a 30-minute interval. The four received message examples are separate evidence from the seven publish events.
- The [simulator](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/simulator/) reproduces the recorded decisions locally. Its [test suite](../tests/policy.cjs) also exercises the shared policy without assigning unobserved response codes.

[Follow the implementation](IMPLEMENTATION.md) · [Review access boundaries](SECURITY.md)
