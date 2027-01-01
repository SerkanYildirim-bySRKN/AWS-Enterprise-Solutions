# Acceptance tests and observed results

[Project overview](../README.md) · [Illustrated walkthrough](IMPLEMENTATION.md) · [Evidence index](EVIDENCE.md)

I tested the stack in N. Virginia on December 25, 2026. The expected result for a suspicious upload was a denial. For the two injected failures, I checked both the alert and the recovery.

## Foundation and reliability

| ID | Requirement / scenario | Expected | Actual observed result | Evidence | Status |
|---|---|---|---|---|---|
| F00 | Successful foundation deployment | Stack ready | Initial rollback followed by corrected deployment and successful resource creation | [Deployment](IMPLEMENTATION.md#deploy-the-foundation-stack) | Pass |
| F01 | Unsigned API submission | Authorization denial | HTTP 403; unsignedRejected true | [API check](IMPLEMENTATION.md#f01-and-f02-api-authorization-and-purchase-order) | Pass |
| F02 | Signed clean PDF | Upload and extraction | HTTP 204 upload; COMPLETED; 2 pages, 90 lines | [Purchase order](IMPLEMENTATION.md#f01-and-f02-api-authorization-and-purchase-order) | Pass |
| F03 | JPEG processing | Extract image text | COMPLETED; 1 page, 31 lines | [Receipt](IMPLEMENTATION.md#f03-jpeg-receipt-processing) | Pass |
| F04 | Invalid document | Non-retryable validation failure | FAILED; ValidationFailure at VALIDATE_OR_START; retry rejected; SNS and general alarm | [Invalid PDF](IMPLEMENTATION.md#f04-invalid-document-validation) | Pass |
| F05 | Controlled workflow fault | Retryable failure, same document recovery | InjectedFailure; workflow retry path and SNS/CloudWatch alerts; completed on attempt 2 after repair | [Workflow retry](IMPLEMENTATION.md#f05-controlled-workflow-fault-and-application-retry) | Pass |
| F06 | Controlled dispatcher fault | Exhaust SQS receives, DLQ alarm; redrive after repair | Source message in flight, DLQ visible 1; moved after flag reset; invoice COMPLETED, attempt 1, 1 page/48 lines; queues empty | [DLQ recovery](IMPLEMENTATION.md#f06-controlled-dispatcher-fault-and-dlq-redrive) | Pass |
| O00 | Notification subscription | Confirmed delivery channel | SNS email subscription confirmed | [SNS configuration](IMPLEMENTATION.md#configure-sns-alert-delivery) | Pass |

## Malware protection

| ID | Requirement / scenario | Expected | Actual observed result | Evidence | Status |
|---|---|---|---|---|---|
| S01 | Scoped malware protection | ACTIVE for incoming/; tagging enabled | ACTIVE, object tagging ENABLED | [Plan activation](IMPLEMENTATION.md#s01-enable-the-malware-protection-plan) | Pass |
| S02 | Clean incident report | Continue after clean scan | COMPLETED, NO_THREATS_FOUND, 1 page, 45 lines; scan metric visible | [Clean scan](IMPLEMENTATION.md#s02-clean-document-passes-screening) | Pass |
| S03 | Benign EICAR signature | Block processing | FAILED, THREATS_FOUND, MalwareDetected at MALWARE_SCAN, retryable false | [EICAR](IMPLEMENTATION.md#s03-and-s04-eicar-detection-and-s3-read-denial) | Pass |
| S04 | Read restriction | Deny blocked S3 object read | THREATS_FOUND tag; HeadObject HTTP 403 | [Storage denial](IMPLEMENTATION.md#s03-and-s04-eicar-detection-and-s3-read-denial) | Pass |
| S05 | Security event alert | Dedicated malware-specific SNS plus general workflow alarm | Both emails received | [Security alert](IMPLEMENTATION.md#s05-malware-security-notification-and-workflow-alarm) | Pass |

## Employee portal and authorization

| ID | Requirement / scenario | Expected | Actual observed result | Evidence | Status |
|---|---|---|---|---|---|
| P00 | Upgrade existing stack | Portal ready with CloudFront and hosted Cognito login | UPDATE_COMPLETE; portal sign-in page reachable | [Portal deployment](IMPLEMENTATION.md#deploy-and-publish-the-portal) | Pass |
| P01 | Administrator-created employee | Force initial password change and enter own workspace | Synthetic employee created; first sign-in completed; empty signed-in dashboard | [Employee account](IMPLEMENTATION.md#p01-provision-the-first-synthetic-employee) | Pass |
| P02 | Portal PDF processing | Clean screening and extraction | Two completed purchase-order submissions; demonstrated sample 2 pages, 90 lines | [PDF recording](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#purchase-order) · [Walkthrough](IMPLEMENTATION.md#p02-and-p03-clean-pdf-and-jpeg) | Pass |
| P03 | Portal JPEG processing | Clean screening and extraction | Completed receipt, 1 page, 31 lines | [JPEG recording](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#receipt) · [Walkthrough](IMPLEMENTATION.md#p02-and-p03-clean-pdf-and-jpeg) | Pass |
| P04 | EICAR through portal | Block and notify; no retry | Threat detected / blocked, THREATS_FOUND, MalwareDetected, non-retryable; SNS security email | [Portal malware test](IMPLEMENTATION.md#p04-portal-malware-blocking) | Pass |
| P05 | Clean scan with invalid input | Validation error distinct from malware | NO_THREATS_FOUND then ValidationFailure; no retry; processing failure email | [Invalid PDF](IMPLEMENTATION.md#p05-clean-scan-but-failed-document-validation) | Pass |
| P06 | Dashboard state | Five terminal submissions | 5 total, 0 in progress, 3 completed, 2 failed/blocked | [Final workspace](IMPLEMENTATION.md#p06-review-the-complete-employee-workspace) | Pass |
| P07 | Second employee isolated list | New account initially sees no original employee documents | Finance starts with 0, then completes own 1-page, 48-line invoice | [Finance workspace](IMPLEMENTATION.md#p07-provision-and-authenticate-the-finance-employee) | Pass |
| P08 | Direct API authorization | Own record allowed; foreign metadata, results and source denied | HTTP 200 own; HTTP 404 on all three tested finance routes; original user still has 5 | [API ownership check](IMPLEMENTATION.md#p08-verify-the-first-employees-workspace-and-api-permissions) | Pass |
| P09 | Original, text and JSON downloads | Completed-document outputs retrieved | Download workflow, sample PDF/image and text/JSON inspection demonstrated; not every file independently opened | [Download evidence](IMPLEMENTATION.md#p09-retrieve-originals-and-extraction-results) | Pass for demonstrated workflow |

## Operations and verification scope

| ID | Requirement / scenario | Expected | Actual observed result | Evidence | Status |
|---|---|---|---|---|---|
| O01 | Operational metrics and alerts | Metrics, alarms, and notifications observable | Scan metric, workflow and DLQ alarms, SNS emails; four alarms OK at one checkpoint | [Monitoring](IMPLEMENTATION.md#o01-application-overview-and-alarm-health) | Pass |
| L01 | Local implementation validation | Mock tests and static checks pass | 13 foundation + 18 security upgrade + 27 portal tests passed; templates rebuilt and matched | [Validation record](VALIDATION.md) | Pass — local only |

The employee accounts and documents were synthetic. The EICAR test used a harmless signature.

[Continue to security controls](SECURITY.md) · [Operations](OPERATIONS.md) · [Cleanup](CLEANUP.md)
