# Deployment and verification

[Overview](../README.md) · [Architecture](ARCHITECTURE.md) · [Tests](TESTING.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

## Choose the right entry point

The [local tests](TESTING.md) and browser reports need no AWS account. The integrated deployment used the original AITS source stacks and a private, time-bounded capture in us-east-1. The release preserves the tested filenames and validation constants. The private inputs remain with the operator. A current six-ticket export cannot reproduce the earlier five-ticket capture.

The commands below document separate operations for a compatible environment. Existing completed stacks need no redeployment. Use the corrected live template for a fresh installation. The first writer failure and its in-place repair are recorded in [the live implementation notes](../infrastructure/AITS-CloudSight-Live-v1.1.1/README.md).

## Prerequisites

- AWS CloudShell, Bash, AWS CLI v2, Python 3 and Boto3. The three Lambda functions use Python 3.13. Local tests use Python 3.11 or later and the standard library.
- An authorized IAM operator. Keep account details private. Use scoped access for CloudFormation, role management and passing the required execution roles, resource discovery, source reads, reporting objects, Lambda, metrics, Glue, Athena and the relevant key. The separate reader test also needs permission to assume its time-limited role.
- The source mappings in [cloudsight_capture.py](../infrastructure/cloudsight_capture.py), the original verified archive and the existing single-Region ticket stream. For live verification, preserve the original local baseline file.
- For the recorded CloudShell layout place the five cloudsight scripts and the two versioned directories directly under the home directory. Preserve LF line endings. The runners verify source fingerprints.

Check the account and principal privately, then confirm that the template, captured rows and cross-system references agree.

```bash
cd ~
aws sts get-caller-identity --region us-east-1 --no-cli-pager
python3 -B AITS-CloudSight-Phase02/verify.py
```

The original collection command was `python3 -B cloudsight_capture.py`. It read the source systems and created a local, private ZIP. A separate capture requires a new identifier, appropriate log interval, independently checked expectations and refreshed SQL filters. Preserve the original reference population.

## Batch stack

Use the [batch template](../infrastructure/AITS-CloudSight-Phase02/cloudsight.yaml) without parameters. For a new installation, prepare the change set and inspect all 11 additions.

```bash
cd ~/AITS-CloudSight-Phase02
aws cloudformation create-change-set --stack-name aits-cloudsight-analytics \
  --change-set-name cloudsight-batch-create --change-set-type CREATE \
  --template-body file://cloudsight.yaml --capabilities CAPABILITY_IAM --region us-east-1
aws cloudformation wait change-set-create-complete --stack-name aits-cloudsight-analytics \
  --change-set-name cloudsight-batch-create --region us-east-1
aws cloudformation describe-change-set --stack-name aits-cloudsight-analytics \
  --change-set-name cloudsight-batch-create --region us-east-1 \
  --query 'Changes[].ResourceChange.[Action,LogicalResourceId,ResourceType]' --output table
```

The change-set name above is a reproducible example. Check the target account and verify that the plan contains no source resource changes. Execute only after approval.

```bash
aws cloudformation execute-change-set --stack-name aits-cloudsight-analytics \
  --change-set-name cloudsight-batch-create --region us-east-1
aws cloudformation wait stack-create-complete --stack-name aits-cloudsight-analytics --region us-east-1
```

Review stack events if a waiter fails. Inspect any rollback and preserve failed-run diagnostics before retrying. The workgroup and both buckets must be available before ingestion.

## Ingestion and SQL

Run each command separately from the CloudShell home directory and review its output.

| Command | Effect and recorded check |
| --- | --- |
| `python3 -B cloudsight_ingest.py --ingest` | Writes the minimized input once and invokes Lambda. Reconcile 40 accepted rows with the receipt. |
| `python3 -B cloudsight_ingest.py --verify` | Compare stored output with the local reference without invoking the batch processor again. |
| `python3 -B cloudsight_athena.py --run` | Run five SELECT statements in aits-cloudsight-analytics-wg, verify all result groups and export aggregate JSON. |
| `python3 -B cloudsight_controls.py --run` | Exercise isolated QA partitions. The conflicting ID test intentionally produces a function error and checks that no outputs were published. |

## Live extension

| Parameter | Resolved from |
| --- | --- |
| TicketsName | TicketsTable in aits-cloudops-enterprise |
| IncidentsName | IncidentRegistry in aits-resilience-incident-response |
| StreamArn | Current ticket stream configured with NEW_AND_OLD_IMAGES |
| TicketKeyId | Enabled customer-managed key on the ticket table, matched to the CloudOps DataKey |

The [live template](../infrastructure/AITS-CloudSight-Live-v1.1.1/cloudsight-live.json) shares the existing database. The preflight checks the original aggregate digest and requires the original live baseline. The operator observed zero open, two in progress and three resolved before deployment.

From `~/AITS-CloudSight-Live-v1.1.1`, a new installation starts with `python3 -B cloudsight_live_check.py --baseline` followed by `python3 -B live.py preview`. Confirm that the plan lists exactly 11 additions and preserves the notification mapping. After review, `python3 -B live.py deploy` executes the plan and initializes the aggregate. The recorded deployment originally lacked the decrypt grant. Figures 230–290 document that repair.

For the initialized stack, `python3 -B live.py verify` compares the current source, snapshot and history and invokes the widget. Open **CloudWatch → Dashboards → AITS-CloudSight-Live** and check the custom widget. The service desk test resolved one synthetic request and created another. Existing notifications can fire on ticket changes. For historical review, use the [three revisions](../README.md#follow-a-ticket) without changing tickets.

## Restricted reader

Run the [access test](../infrastructure/cloudsight_access.py) only while both original query results and the QA objects exist. It searches the latest 50 executions for matching SQL. Its read-only option is `python3 -B cloudsight_access.py --check`. An approved `python3 -B cloudsight_access.py --run` creates a one-role stack, verifies both allowed objects and four denied objects, rechecks the operator’s ETags and removes that specific stack. If cleanup cannot be confirmed, inspect that stack before any retry.

The completed [reader test](../evidence/390-cloudsight-reader-verified.webp) requires no repeat. See [cleanup and verification](CLEANUP.md).
