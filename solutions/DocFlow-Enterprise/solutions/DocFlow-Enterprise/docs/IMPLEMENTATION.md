# Explore the implementation

I deployed DocFlow in N. Virginia on December 25, 2026. The foundation, malware protection and employee portal were successive updates to one stack. Choose a chapter or follow the deployment in order.

<p align="center">
  <a href="#document-intake" title="Document Intake · Signed uploads and text extraction"><img src="../assets/navigation/area-foundation.png" alt="Document Intake · Signed uploads and text extraction" width="276"></a>
  <a href="#failure-recovery" title="Failure Recovery · Workflow retries and SQS redrive"><img src="../assets/navigation/area-recovery.png" alt="Failure Recovery · Workflow retries and SQS redrive" width="276"></a>
  <a href="#malware-screening" title="Malware Screening · GuardDuty and S3 access controls"><img src="../assets/navigation/area-protection.png" alt="Malware Screening · GuardDuty and S3 access controls" width="276"></a>
</p>

<p align="center">
  <a href="#employee-portal" title="Employee Portal · CloudFront and Cognito sign-in"><img src="../assets/navigation/area-portal.png" alt="Employee Portal · CloudFront and Cognito sign-in" width="276"></a>
  <a href="#document-processing" title="Document Processing · Clean, blocked and invalid files"><img src="../assets/navigation/area-processing.png" alt="Document Processing · Clean, blocked and invalid files" width="276"></a>
  <a href="#ownership-and-monitoring" title="Ownership and Monitoring · Two employees and four alarms"><img src="../assets/navigation/area-ownership.png" alt="Ownership and Monitoring · Two employees and four alarms" width="276"></a>
</p>

## Document Intake

I first tested document intake through the IAM-signed API. That gave me a working upload and extraction path before I added malware screening and employee sign-in.

### Prepare CloudShell and validate the template

**Before deployment** — Use a dedicated authorized AWS sandbox, AWS CloudShell in us-east-1, AWS CLI v2 and Python 3 with the AWS SDK. You need permissions for the project services and CloudFormation to create scoped IAM roles. Check billing and configure a budget. Do not publish account IDs, live endpoints, passwords, presigned URLs or session tokens.

I used the DocFlow solution directory as the working directory in CloudShell. Each upgrade uses the same stack name and preserves the previous stage’s records.

```bash
cd ~/DocFlow-Enterprise  # use the directory containing infrastructure/
export PROJECT_DIR="$PWD"
export AWS_DEFAULT_REGION=us-east-1
cd "$PROJECT_DIR/infrastructure/docflow-enterprise"

aws sts get-caller-identity --query Arn --output text
python3 -c 'import boto3, botocore; print("AWS SDK: OK")'
aws cloudformation validate-template --template-body file://template.yaml
```

Review the identity output privately and verify the template is valid before provisioning.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-template-validation.webp"><img src="../evidence/screenshots/01-foundation-template-validation.webp" alt="CloudShell template and preflight validation." width="880"></a>
</p>
<sub>01 · CloudShell template and preflight validation.</sub>

### Deploy the foundation stack

Use the corrected, supplied template. Both controlled-fault switches must initially be false.

```bash
aws cloudformation deploy \
    --template-file template.yaml \
    --stack-name docflow-enterprise \
    --region us-east-1 \
    --capabilities CAPABILITY_IAM \
    --parameter-overrides DeploymentName=docflow-enterprise \
      InjectDispatcherFailure=false InjectWorkflowFailure=false \
    --tags Project=DocFlow-Enterprise Environment=portfolio ManagedBy=CloudFormation
```

The first deployment rolled back. I reviewed the stack events and deployed the corrected template before testing the API.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-first-deployment-rollback.webp"><img src="../evidence/screenshots/01-foundation-first-deployment-rollback.webp" alt="Initial deployment rolled back; corrected before redeployment." width="880"></a>
</p>
<sub>02 · Initial deployment rolled back; corrected before redeployment.</sub>

The next capture records the deployment command used for the corrected stack.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-deploy-foundation.webp"><img src="../evidence/screenshots/01-foundation-deploy-foundation.webp" alt="CloudFormation deploy command." width="872"></a>
</p>
<sub>03 · CloudFormation deploy command.</sub>

Confirm CloudFormation has completed, then inspect **Resources** and **Outputs**.

```bash
aws cloudformation describe-stacks --stack-name docflow-enterprise \
    --query 'Stacks[0].StackStatus' --output text
```

Expected result — `CREATE_COMPLETE` or `UPDATE_COMPLETE`, depending on whether this was a create or an update. The signed CLI client discovers the API endpoint from the stack outputs automatically.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-foundation-resources.webp"><img src="../evidence/screenshots/01-foundation-foundation-resources.webp" alt="Successful stack resource creation." width="880"></a>
</p>
<sub>04 · Successful stack resource creation.</sub>

### F01 and F02 API authorization and purchase order

First prove that the foundation API does not accept an unsigned submission. Use the same IAM-authenticated CloudShell client for the legitimate document upload.

```bash
python3 scripts/docflow.py unsigned
python3 scripts/docflow.py submit "$PROJECT_DIR/application/aits-demo-documents/purchase-order.pdf"
```

Expected result — unsigned request rejected; the signed request creates a document record and an S3 upload returning HTTP 204. Capture the returned `documentId`; the temporary upload authorization expires in 300 seconds. Supported input extensions are PDF, PNG and JPEG (up to 10 MiB).

<p align="center">
  <a href="../evidence/screenshots/01-foundation-unsigned-and-upload.webp"><img src="../evidence/screenshots/01-foundation-unsigned-and-upload.webp" alt="Unsigned access rejected; signed upload accepted." width="880"></a>
</p>
<sub>05 · Unsigned access rejected; signed upload accepted.</sub>

Use the actual ID from your submission below. Every subsequent ID variable in this guide must similarly be set to its own returned value.

```bash
DOC_ID='REPLACE_WITH_DOCUMENT_ID'
python3 scripts/docflow.py wait "$DOC_ID"
python3 scripts/docflow.py result "$DOC_ID"
```

The workflow completed the two-page purchase order. The result command retrieves extracted page/line data and confidence values without printing the signed result URL.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-purchase-order-completed.webp"><img src="../evidence/screenshots/01-foundation-purchase-order-completed.webp" alt="Purchase order completed." width="617"></a>
</p>
<sub>06 · Purchase order completed.</sub>

Review the extracted contents instead of relying only on the terminal status.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-purchase-order-text.webp"><img src="../evidence/screenshots/01-foundation-purchase-order-text.webp" alt="Extracted purchase-order text." width="759"></a>
</p>
<sub>07 · Extracted purchase-order text.</sub>

**Result** — unsigned access denied (403); the signed upload and asynchronous text extraction succeeded (2 pages, 90 lines).

### F03 JPEG receipt processing

Repeat the supported-image workflow with the synthetic receipt to test input beyond PDF.

```bash
python3 scripts/docflow.py submit "$PROJECT_DIR/application/aits-demo-documents/expense-receipt.jpg"
```

<p align="center">
  <a href="../evidence/screenshots/01-foundation-receipt-submission.webp"><img src="../evidence/screenshots/01-foundation-receipt-submission.webp" alt="JPEG submission." width="880"></a>
</p>
<sub>08 · JPEG submission.</sub>

```bash
RECEIPT_ID='REPLACE_WITH_RECEIPT_DOCUMENT_ID'
python3 scripts/docflow.py wait "$RECEIPT_ID"
python3 scripts/docflow.py result "$RECEIPT_ID"
```

<p align="center">
  <a href="../evidence/screenshots/01-foundation-receipt-completed.webp"><img src="../evidence/screenshots/01-foundation-receipt-completed.webp" alt="JPEG processing completed." width="621"></a>
</p>
<sub>09 · JPEG processing completed.</sub>

<p align="center">
  <a href="../evidence/screenshots/01-foundation-receipt-text.webp"><img src="../evidence/screenshots/01-foundation-receipt-text.webp" alt="Extracted receipt text." width="725"></a>
</p>
<sub>10 · Extracted receipt text.</sub>

**Result** — JPEG processed successfully, with one page and 31 extracted lines.

### Configure SNS alert delivery

The following failure tests need a confirmed notification subscription. Open **Amazon SNS → Topics**, select `docflow-enterprise-alerts` and create an Email subscription. The stack also accepts an optional `AlertEmail` parameter; the live test configured the subscription in the console. Use an email address you control privately rather than adding it to committed code.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-sns-topic.webp"><img src="../evidence/screenshots/01-foundation-sns-topic.webp" alt="SNS alerts topic." width="880"></a>
</p>
<sub>11 · SNS alerts topic.</sub>

Select **Email** as the protocol and enter your own authorized address.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-sns-subscription.webp"><img src="../evidence/screenshots/01-foundation-sns-subscription.webp" alt="Email subscription configuration." width="880"></a>
</p>
<sub>12 · Email subscription configuration.</sub>

Confirm the subscription using the private email. Do not share its confirmation or unsubscribe links.

<p align="center">
  <a href="../evidence/screenshots/01-foundation-sns-confirmed.webp"><img src="../evidence/screenshots/01-foundation-sns-confirmed.webp" alt="Subscription confirmation." width="713"></a>
</p>
<sub>13 · Subscription confirmation.</sub>

**Checkpoint** — foundation stack exists, normal documents succeed, and the alert channel is confirmed. Continue with controlled failures using the foundation directory only.

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" alt="Back to Top" width="149"></a>
  <a href="#failure-recovery" title="Next · Failure Recovery"><img src="../assets/navigation/go-next.png" alt="Next · Failure Recovery" width="149"></a>
</p>

## Failure Recovery

I used a malformed PDF and two controlled faults to identify the right recovery action. A bad file needs replacement, a failed execution can be retried, and a missed intake event can return through the queue.

### F04 Invalid document validation

Submit the included malformed PDF. It is a synthetic invalid input, not malware.

```bash
python3 scripts/docflow.py submit "$PROJECT_DIR/application/aits-demo-documents/invalid-document.pdf"
BAD_ID='REPLACE_WITH_INVALID_DOCUMENT_ID'
python3 scripts/docflow.py wait "$BAD_ID"
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-invalid-submission.webp"><img src="../evidence/screenshots/02-failure-recovery-invalid-submission.webp" alt="Invalid PDF submitted." width="880"></a>
</p>
<sub>14 · Invalid PDF submitted.</sub>

The application reached a terminal FAILED state with `ValidationFailure`, at `VALIDATE_OR_START`, with retry disabled.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-invalid-failed.webp"><img src="../evidence/screenshots/02-failure-recovery-invalid-failed.webp" alt="Invalid PDF: validation failure." width="880"></a>
</p>
<sub>15 · Invalid PDF: validation failure.</sub>

The dedicated SNS notification identifies the application failure and contains the matching document details.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-invalid-sns.webp"><img src="../evidence/screenshots/02-failure-recovery-invalid-sns.webp" alt="Document processing failure notification." width="880"></a>
</p>
<sub>16 · Document processing failure notification.</sub>

The general CloudWatch workflow alarm is separate from the application notification. It reflects the state machine failure metric.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-invalid-alarm.webp"><img src="../evidence/screenshots/02-failure-recovery-invalid-alarm.webp" alt="Workflow failure CloudWatch alarm." width="880"></a>
</p>
<sub>17 · Workflow failure CloudWatch alarm.</sub>

Attempting to retry the same malformed document should be rejected. Submit a corrected document instead of retrying non-retryable content.

```bash
python3 scripts/docflow.py retry "$BAD_ID"
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-invalid-retry-rejected.webp"><img src="../evidence/screenshots/02-failure-recovery-invalid-retry-rejected.webp" alt="Non-retryable input rejected." width="596"></a>
</p>
<sub>18 · Non-retryable input rejected.</sub>

**Result** — malformed input fails deterministically; the non-retryable record cannot be retried, and the alerts were received.

### F05 Controlled workflow fault and application retry

> [!WARNING]
> Use the foundation checkpoint only. Stop other submissions, confirm no running workflows or queued messages, and restore both fault switches to false after each test. Do not run historical templates over the final portal stack.

The injection flags are CloudFormation parameters that set the deployed Lambda functions' environment configuration. They are not Lambda CLI commands and do not simulate a real AWS infrastructure outage. Enable the workflow fault only.

```bash
aws cloudformation deploy --template-file template.yaml \
    --stack-name docflow-enterprise --region us-east-1 --capabilities CAPABILITY_IAM \
    --parameter-overrides InjectWorkflowFailure=true InjectDispatcherFailure=false
python3 scripts/docflow.py submit "$PROJECT_DIR/application/aits-demo-documents/cloud-change-request.pdf"
FAIL_ID='REPLACE_WITH_CHANGE_REQUEST_ID'
python3 scripts/docflow.py wait "$FAIL_ID"
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-workflow-injection.webp"><img src="../evidence/screenshots/02-failure-recovery-workflow-injection.webp" alt="Controlled workflow fault enabled via CloudFormation." width="663"></a>
</p>
<sub>19 · Controlled workflow fault enabled via CloudFormation.</sub>

The failure path is now deliberate: `InjectedFailure` at `VALIDATE_OR_START`, `retryable: true`. It differs from the earlier invalid PDF because the fault can be removed without replacing the stored source document.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-injected-workflow-failure.webp"><img src="../evidence/screenshots/02-failure-recovery-injected-workflow-failure.webp" alt="Retryable InjectedFailure." width="641"></a>
</p>
<sub>20 · Retryable InjectedFailure.</sub>

The application reported the injected failure through SNS, and the CloudWatch failure alarm also alerted.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-injected-failure-sns.webp"><img src="../evidence/screenshots/02-failure-recovery-injected-failure-sns.webp" alt="Retryable injected failure SNS." width="880"></a>
</p>
<sub>21 · Retryable injected failure SNS.</sub>

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-injected-failure-alarm.webp"><img src="../evidence/screenshots/02-failure-recovery-injected-failure-alarm.webp" alt="Workflow failure alarm." width="880"></a>
</p>
<sub>22 · Workflow failure alarm.</sub>

In **Step Functions → State machines → docflow-enterprise-workflow → Executions**, inspect the failed execution and retry/failure path.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-failed-execution.webp"><img src="../evidence/screenshots/02-failure-recovery-failed-execution.webp" alt="Step Functions execution history." width="880"></a>
</p>
<sub>23 · Step Functions execution history.</sub>

Remove the injected fault, then request a new application attempt for the **same** document ID. The `--attempt 2` wait avoids returning the previous terminal failure prematurely.

```bash
aws cloudformation deploy --template-file template.yaml \
    --stack-name docflow-enterprise --region us-east-1 --capabilities CAPABILITY_IAM \
    --parameter-overrides InjectWorkflowFailure=false InjectDispatcherFailure=false
python3 scripts/docflow.py retry "$FAIL_ID"
python3 scripts/docflow.py wait "$FAIL_ID" --attempt 2
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-retry-success.webp"><img src="../evidence/screenshots/02-failure-recovery-retry-success.webp" alt="Same document completes on attempt two." width="880"></a>
</p>
<sub>24 · Same document completes on attempt two.</sub>

**Result** — the same record completed on attempt 2. This is application-level retry, not SQS redrive.

### F06 Controlled dispatcher fault and DLQ redrive

A dispatcher fault occurs earlier than the workflow fault: the SQS event cannot be dispatched to Step Functions. This proves the durable intake and recovery design without changing the application document.

Enable the dispatcher fault only, and submit the service invoice.

```bash
aws cloudformation deploy --template-file template.yaml \
    --stack-name docflow-enterprise --region us-east-1 --capabilities CAPABILITY_IAM \
    --parameter-overrides InjectWorkflowFailure=false InjectDispatcherFailure=true
python3 scripts/docflow.py submit "$PROJECT_DIR/application/aits-demo-documents/service-invoice.pdf"
INVOICE_ID='REPLACE_WITH_SERVICE_INVOICE_ID'
QUEUE_URL=$(aws sqs get-queue-url --queue-name docflow-enterprise-intake --query QueueUrl --output text)
DLQ_URL=$(aws sqs get-queue-url --queue-name docflow-enterprise-intake-dlq --query QueueUrl --output text)
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-dispatcher-injection.webp"><img src="../evidence/screenshots/02-failure-recovery-dispatcher-injection.webp" alt="Dispatcher fault enabled and invoice submitted." width="880"></a>
</p>
<sub>25 · Dispatcher fault enabled and invoice submitted.</sub>

**Observe the message lifecycle.** The source queue has a 90-second visibility timeout and a redrive policy with five receives. While a message is being processed by a consumer, it may be in flight (not visible); a temporarily empty DLQ is normal and does not mean the fault test failed.

```bash
aws sqs get-queue-attributes --queue-url "$DLQ_URL" \
    --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-initial-empty-dlq.webp"><img src="../evidence/screenshots/02-failure-recovery-initial-empty-dlq.webp" alt="DLQ initially empty before receive-count exhaustion." width="694"></a>
</p>
<sub>26 · DLQ initially empty before receive-count exhaustion.</sub>

Inspect the source queue rather than manually receiving messages to check them.

```bash
aws sqs get-queue-attributes --queue-url "$QUEUE_URL" \
    --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-source-inflight.webp"><img src="../evidence/screenshots/02-failure-recovery-source-inflight.webp" alt="Intake message in flight, not available." width="649"></a>
</p>
<sub>27 · Intake message in flight, not available.</sub>

In **Amazon SQS → Queues → docflow-enterprise-intake**, the console confirms the in-flight message.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-source-inflight-console.webp"><img src="../evidence/screenshots/02-failure-recovery-source-inflight-console.webp" alt="Intake queue in-flight message in console." width="880"></a>
</p>
<sub>28 · Intake queue in-flight message in console.</sub>

The message becomes eligible for redelivery after the visibility timeout. Wait for the configured receive threshold and check again; SQS queue counts are approximate. The live test eventually showed one available message in the DLQ.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-dlq-visible-console.webp"><img src="../evidence/screenshots/02-failure-recovery-dlq-visible-console.webp" alt="Dead-letter queue shows a visible message." width="880"></a>
</p>
<sub>29 · Dead-letter queue shows a visible message.</sub>

```bash
aws sqs get-queue-attributes --queue-url "$DLQ_URL" \
    --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-dlq-visible-cli.webp"><img src="../evidence/screenshots/02-failure-recovery-dlq-visible-cli.webp" alt="DLQ visible count one." width="880"></a>
</p>
<sub>30 · DLQ visible count one.</sub>

This availability triggered the CloudWatch DLQ alarm and SNS email.

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-dlq-alarm.webp"><img src="../evidence/screenshots/02-failure-recovery-dlq-alarm.webp" alt="DLQ alarm email." width="880"></a>
</p>
<sub>31 · DLQ alarm email.</sub>

**Repair and redrive.** Disable both fault switches before moving the message back. Resolve the source and DLQ ARNs from your own queue URLs.

```bash
aws cloudformation deploy --template-file template.yaml \
    --stack-name docflow-enterprise --region us-east-1 --capabilities CAPABILITY_IAM \
    --parameter-overrides InjectWorkflowFailure=false InjectDispatcherFailure=false
DLQ_ARN=$(aws sqs get-queue-attributes --queue-url "$DLQ_URL" \
    --attribute-names QueueArn --query Attributes.QueueArn --output text)
QUEUE_ARN=$(aws sqs get-queue-attributes --queue-url "$QUEUE_URL" \
    --attribute-names QueueArn --query Attributes.QueueArn --output text)
aws sqs start-message-move-task --source-arn "$DLQ_ARN" \
    --destination-arn "$QUEUE_ARN" --max-number-of-messages-per-second 1
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-redrive-start.webp"><img src="../evidence/screenshots/02-failure-recovery-redrive-start.webp" alt="Disable injection and start controlled redrive." width="880"></a>
</p>
<sub>32 · Disable injection and start controlled redrive.</sub>

A task handle indicates initiation, not completion. Verify the move task and wait for the original invoice to finish.

```bash
aws sqs list-message-move-tasks --source-arn "$DLQ_ARN"
python3 scripts/docflow.py wait "$INVOICE_ID"
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-redrive-completed.webp"><img src="../evidence/screenshots/02-failure-recovery-redrive-completed.webp" alt="Same invoice succeeds after redrive, attempt one." width="626"></a>
</p>
<sub>33 · Same invoice succeeds after redrive, attempt one.</sub>

The same invoice completed at **attempt 1** (1 page, 48 lines), because the dispatcher had failed before starting a workflow. Finally, inspect both queues.

```bash
aws sqs get-queue-attributes --queue-url "$QUEUE_URL" \
    --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible ApproximateNumberOfMessagesDelayed
aws sqs get-queue-attributes --queue-url "$DLQ_URL" \
    --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible ApproximateNumberOfMessagesDelayed
```

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-queues-empty-console.webp"><img src="../evidence/screenshots/02-failure-recovery-queues-empty-console.webp" alt="Intake and DLQ empty after recovery." width="880"></a>
</p>
<sub>34 · Intake and DLQ empty after recovery.</sub>

<p align="center">
  <a href="../evidence/screenshots/02-failure-recovery-dlq-empty-cli.webp"><img src="../evidence/screenshots/02-failure-recovery-dlq-empty-cli.webp" alt="DLQ empty after redrive." width="515"></a>
</p>
<sub>35 · DLQ empty after redrive.</sub>

**Result** — the DLQ received the failed event, the alarm activated, redrive succeeded after repair, and both queues returned to zero. The application retry and SQS redrive tests prove two distinct recovery boundaries.

**Checkpoint** — both fault switches are false; there are no queued or in-flight messages and no running executions. Only then proceed to the security upgrade.

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" alt="Back to Top" width="149"></a>
  <a href="#malware-screening" title="Next · Malware Screening"><img src="../assets/navigation/go-next.png" alt="Next · Malware Screening" width="149"></a>
</p>

## Malware Screening

I added GuardDuty to the existing stack. The worker checked the uploaded version’s scan tag, and the input bucket restricted access while the result was missing or unsafe.

### S01 Enable the malware protection plan

From CloudShell, switch to the security-upgrade package.

```bash
cd "$PROJECT_DIR/infrastructure/docflow-enterprise-security-upgrade"
bash scripts/deploy-security.sh
```

The script checks the existing stack, running workflows and both queues. It stages the larger generated template in the private output bucket and updates the same stack with malware protection scoped to `incoming/`.

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-security-upgrade.webp"><img src="../evidence/screenshots/03-malware-protection-security-upgrade.webp" alt="Security stack deployed; malware plan ACTIVE and tagging enabled." width="880"></a>
</p>
<sub>36 · Security stack deployed; malware plan ACTIVE and tagging enabled.</sub>

Open **GuardDuty → Malware Protection for S3**. Verify the protected input bucket/prefix and an ACTIVE plan with tagging enabled. The scoped S3 protection plan does not require enabling the full GuardDuty detector for this demo. Do not create extra unplanned protection features solely for screenshots.

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-guardduty-active.webp"><img src="../evidence/screenshots/03-malware-protection-guardduty-active.webp" alt="GuardDuty S3 Malware Protection active for incoming prefix." width="880"></a>
</p>
<sub>37 · GuardDuty S3 Malware Protection active for incoming prefix.</sub>

**Result** — scoped plan ACTIVE, tagging ENABLED. Previously uploaded objects were not retroactively scanned; their untagged originals are denied by the updated read policy. Existing completed metadata/results can remain.

### S02 Clean document passes screening

Submit the synthetic incident report after the plan is ACTIVE.

```bash
python3 scripts/docflow.py submit "$PROJECT_DIR/application/aits-demo-documents/incident-report.pdf"
CLEAN_ID='REPLACE_WITH_INCIDENT_REPORT_ID'
python3 scripts/docflow.py wait "$CLEAN_ID"
```

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-clean-incident-report.webp"><img src="../evidence/screenshots/03-malware-protection-clean-incident-report.webp" alt="Clean incident report completed; 45 lines." width="880"></a>
</p>
<sub>38 · Clean incident report completed; 45 lines.</sub>

The document completed with `NO_THREATS_FOUND`, one page and 45 extracted lines. This shows that the new protection did not break the ordinary processing path.

Inspect **CloudWatch → Metrics** for GuardDuty Malware Protection's `CompletedScanCount` metric associated with the protected bucket. Use Sum and an appropriate period when measuring aggregate count; the screenshot is merely the observed scan activity, not a measured throughput benchmark.

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-scan-metric.webp"><img src="../evidence/screenshots/03-malware-protection-scan-metric.webp" alt="GuardDuty CompletedScanCount visible in CloudWatch." width="880"></a>
</p>
<sub>39 · GuardDuty CompletedScanCount visible in CloudWatch.</sub>

### S03 and S04 EICAR detection and S3 read denial

Use only the benign [EICAR standard antivirus test file](https://www.eicar.org/download-anti-malware-testfile/) in your authorized sandbox. It is a harmless standard signature, not actual malicious software. No EICAR file is distributed here. In the live test the 68-byte signature used the name `eicar-test.pdf` to meet the supported extension; do not bypass endpoint security if your test environment prohibits it.

```bash
# Replace the path with the permitted local EICAR test file.
python3 scripts/docflow.py submit "$HOME/eicar-test.pdf"
EICAR_ID='REPLACE_WITH_EICAR_DOCUMENT_ID'
python3 scripts/docflow.py wait "$EICAR_ID"
```

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-eicar-blocked-cli.webp"><img src="../evidence/screenshots/03-malware-protection-eicar-blocked-cli.webp" alt="Harmless EICAR signature blocked; non-retryable MalwareDetected." width="880"></a>
</p>
<sub>40 · Harmless EICAR signature blocked; non-retryable MalwareDetected.</sub>

The application reported `THREATS_FOUND`, `MalwareDetected`, `MALWARE_SCAN`, `retryable: false`. The source should remain in private storage but deny normal read access.

To verify the underlying storage policy, discover the project-owned input bucket from CloudFormation and inspect the exact uploaded object tag. Then attempt a metadata read using HeadObject.

```bash
INPUT_BUCKET=$(aws cloudformation describe-stacks --stack-name docflow-enterprise \
    --query "Stacks[0].Outputs[?OutputKey=='InputBucket'].OutputValue | [0]" --output text)
aws s3api get-object-tagging --bucket "$INPUT_BUCKET" \
    --key "incoming/$EICAR_ID/eicar-test.pdf"
aws s3api head-object --bucket "$INPUT_BUCKET" \
    --key "incoming/$EICAR_ID/eicar-test.pdf"
```

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-eicar-tag-denial.webp"><img src="../evidence/screenshots/03-malware-protection-eicar-tag-denial.webp" alt="THREATS_FOUND object tag and HeadObject HTTP 403." width="880"></a>
</p>
<sub>41 · THREATS_FOUND object tag and HeadObject HTTP 403.</sub>

The object version had the `THREATS_FOUND` tag. S3 returned HTTP 403 for the metadata request.

### S05 Malware security notification and workflow alarm

The dedicated security alert identifies the affected document and exact security failure; the general workflow alarm adds an operational notification. Both are shown here with the EICAR test to which they belong (mail capture times can differ from the upload time).

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-eicar-security-sns.webp"><img src="../evidence/screenshots/03-malware-protection-eicar-security-sns.webp" alt="Dedicated malware alert for the CLI test." width="880"></a>
</p>
<sub>42 · Dedicated malware alert for the CLI test.</sub>

<p align="center">
  <a href="../evidence/screenshots/03-malware-protection-eicar-workflow-alarm.webp"><img src="../evidence/screenshots/03-malware-protection-eicar-workflow-alarm.webp" alt="Workflow failure alarm following CLI EICAR test." width="880"></a>
</p>
<sub>43 · Workflow failure alarm following CLI EICAR test.</sub>

**Checkpoint** — the clean and blocked paths both behaved as intended. Keep GuardDuty ACTIVE, leave both fault switches false, and wait for queues/workflows to finish before deploying the employee portal.

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" alt="Back to Top" width="149"></a>
  <a href="#employee-portal" title="Next · Employee Portal"><img src="../assets/navigation/go-next.png" alt="Next · Employee Portal" width="149"></a>
</p>

## Employee Portal

I delivered the employee portal through CloudFront from a private S3 origin. Cognito handled sign-in, and the API used the employee identity to scope document access.

### Deploy and publish the portal

```bash
cd "$PROJECT_DIR/infrastructure/docflow-enterprise-portal"
bash scripts/deploy-portal.sh
```

The script verifies the protected, quiescent stack, begins the CloudFormation update, waits for OwnerCreatedIndex and the Cognito login domain to become ACTIVE, validates the protection plan again, then publishes the portal files and configuration. CloudFront provisioning can take several minutes.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-stack-updating.webp"><img src="../evidence/screenshots/04-employee-portal-portal-stack-updating.webp" alt="CloudFormation creates portal resources." width="880"></a>
</p>
<sub>44 · CloudFormation creates portal resources.</sub>

Wait for `UPDATE_COMPLETE` and the readiness messages; do not hard-code the URL from the screenshot.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-stack-complete.webp"><img src="../evidence/screenshots/04-employee-portal-portal-stack-complete.webp" alt="Portal upgrade UPDATE_COMPLETE." width="880"></a>
</p>
<sub>45 · Portal upgrade UPDATE_COMPLETE.</sub>

Inspect **CloudFront → Distributions → Employee Portal**. The captured general settings show the distribution with `index.html` as the default root object. The private S3 origin and Origin Access Control configuration are defined in the final template; the general settings screenshot alone does not independently prove the entire bucket policy.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-cloudfront-settings.webp"><img src="../evidence/screenshots/04-employee-portal-cloudfront-settings.webp" alt="CloudFront portal distribution settings." width="880"></a>
</p>
<sub>46 · CloudFront portal distribution settings.</sub>

Open the actual HTTPS portal URL returned by your script. The branded landing page should be reachable, while document operations require employee authentication.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-landing.webp"><img src="../evidence/screenshots/04-employee-portal-portal-landing.webp" alt="AITS-branded sign-in landing page." width="880"></a>
</p>
<sub>47 · AITS-branded sign-in landing page.</sub>

The Sign in button directs the user to the Cognito-hosted authentication flow.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-cognito-login.webp"><img src="../evidence/screenshots/04-employee-portal-cognito-login.webp" alt="Cognito hosted login." width="385"></a>
</p>
<sub>48 · Cognito hosted login.</sub>

### P01 Provision the first synthetic employee

A reachable sign-in page does not by itself create an employee account. Use the administrative script to provision a synthetic user.

```bash
bash scripts/create-employee.sh
```

Enter `byserkan@aits.example` and a unique temporary password (minimum 12 characters, uppercase, lowercase, digit and symbol). The script accepts synthetic addresses ending in `.example`, suppresses invitation email and returns `FORCE_CHANGE_PASSWORD`. Never commit or screenshot either password.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-employee-created.webp"><img src="../evidence/screenshots/04-employee-portal-employee-created.webp" alt="Administrator-created synthetic employee, FORCE_CHANGE_PASSWORD." width="776"></a>
</p>
<sub>49 · Administrator-created synthetic employee, FORCE_CHANGE_PASSWORD.</sub>

Sign in using the temporary password, complete the required password change, then return to the portal. The previously created IAM-client documents are not the new employee's own records.

The final branded portal includes the **by SRKN** signature. If you edit its local website assets after deployment, use the publish script to sync the site bucket and invalidate CloudFront; this is not an infrastructure upgrade.

```bash
bash scripts/publish-portal.sh
```

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-employee-empty-workspace.webp"><img src="../evidence/screenshots/04-employee-portal-employee-empty-workspace.webp" alt="Signed-in employee workspace with by SRKN signature (replacement capture)." width="880"></a>
</p>
<sub>50 · Signed-in employee workspace with by SRKN signature (replacement capture).</sub>

**Result** — administrator-created employee authentication and signed-in workspace, initially with zero documents. The replacement screenshot is the final branded version requested for the portfolio.

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" alt="Back to Top" width="149"></a>
  <a href="#document-processing" title="Next · Document Processing"><img src="../assets/navigation/go-next.png" alt="Next · Document Processing" width="149"></a>
</p>

## Document Processing

I signed in as the first employee and submitted two purchase orders, a receipt, a harmless malware test and a malformed PDF. The recordings show how the portal explained each outcome.

### P02 and P03 Clean PDF and JPEG

Select **Upload document**, choose `purchase-order.pdf` from the supplied synthetic documents, and select **Submit document**. The upload dialog explains malware screening and supported file types.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-purchase-order-upload.webp"><img src="../evidence/screenshots/04-employee-portal-purchase-order-upload.webp" alt="Employee upload dialog; malware screening notice." width="880"></a>
</p>
<sub>51 · Employee upload dialog; malware screening notice.</sub>

The purchase order passed screening and moved through text extraction. The recording follows the status changes in the portal.

**[Watch the clean purchase order upload and processing (28 seconds)](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#purchase-order)**

Submit a second copy of the purchase order to reproduce the five-record workspace, then upload `expense-receipt.jpg`. Check the result text and search controls.

**[Watch JPEG processing and text review (46 seconds)](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#receipt)**

**Result** — the original employee had two completed two-page purchase-order submissions (90 lines for the demonstrated purchase-order sample) and one completed JPEG (1 page, 31 lines). The final report below confirms the three completed records.

### P04 Portal malware blocking

If your sandbox allows the benign EICAR test fixture, select it through the employee upload dialog. The portal should display a blocked status once the GuardDuty threat result has been applied. It must not offer text extraction or retry.

**[Watch the EICAR screening and blocked result (23 seconds)](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#blocked)**

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-eicar-blocked.webp"><img src="../evidence/screenshots/04-employee-portal-portal-eicar-blocked.webp" alt="Portal: EICAR threat blocked, no retry or extraction." width="880"></a>
</p>
<sub>52 · Portal: EICAR threat blocked, no retry or extraction.</sub>

Verify the dedicated SNS email matches the EICAR document ID and security state.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-eicar-sns.webp"><img src="../evidence/screenshots/04-employee-portal-portal-eicar-sns.webp" alt="Dedicated security alert; document ID matches portal EICAR." width="880"></a>
</p>
<sub>53 · Dedicated security alert; document ID matches portal EICAR.</sub>

The general workflow-failure alarm arrived separately for this test.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-eicar-alarm.webp"><img src="../evidence/screenshots/04-employee-portal-portal-eicar-alarm.webp" alt="CloudWatch general workflow failure alarm after portal EICAR." width="880"></a>
</p>
<sub>54 · CloudWatch general workflow failure alarm after portal EICAR.</sub>

**Result** — a detected threat produces `THREATS_FOUND`, `MalwareDetected`, `MALWARE_SCAN`, no retry, and a dedicated security alert. The application is reporting a standard antivirus test, not an actual malware incident.

### P05 Clean scan but failed document validation

Upload the bundled `invalid-document.pdf` from the portal. Malware screening and format validation are independent: a clean scan does not imply a structurally valid PDF.

**[Watch the invalid document screening and failure (18 seconds)](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#invalid)**

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-invalid-failed.webp"><img src="../evidence/screenshots/04-employee-portal-portal-invalid-failed.webp" alt="Portal: clean scan, invalid document fails validation." width="880"></a>
</p>
<sub>55 · Portal: clean scan, invalid document fails validation.</sub>

The distinct processing-failure SNS alert includes the matching document ID, `ValidationFailure`, and `VALIDATE_OR_START` rather than malware detection.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-invalid-sns.webp"><img src="../evidence/screenshots/04-employee-portal-portal-invalid-sns.webp" alt="ValidationFailure SNS email, same document ID." width="880"></a>
</p>
<sub>56 · ValidationFailure SNS email, same document ID.</sub>

**Result** — malformed content returned `NO_THREATS_FOUND` but failed processing; retry was not allowed. The portal differentiates invalid input from a blocked threat.

### P06 Review the complete employee workspace

Close the document details and review the dashboard. The first employee's five submissions contain the two purchase orders, JPEG receipt, EICAR test and invalid PDF. The completed, blocked and failed states can be distinguished immediately.

<p align="center">
  <a href="../evidence/screenshots/04-employee-portal-portal-final-dashboard.webp"><img src="../evidence/screenshots/04-employee-portal-portal-final-dashboard.webp" alt="Five submissions: three completed, one blocked, one failed." width="880"></a>
</p>
<sub>57 · Five submissions: three completed, one blocked, one failed.</sub>

| State | Observed count |
|---|---:|
| Documents | 5 |
| In progress | 0 |
| Completed | 3 |
| Failed / blocked | 2 |

**Result** — all submitted records reached terminal states. The blocked EICAR and invalid PDF are different failures even though the summary combines their counts.

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" alt="Back to Top" width="149"></a>
  <a href="#ownership-and-monitoring" title="Next · Ownership and Monitoring"><img src="../assets/navigation/go-next.png" alt="Next · Ownership and Monitoring" width="149"></a>
</p>

## Ownership and Monitoring

I used a Finance account to check whether a second employee could see the first employee’s work. Then I returned to the first session to test access to the Finance invoice and review operational signals.

### P07 Provision and authenticate the finance employee

Sign out from the first user. Run the same administrator script to create a second synthetic account.

```bash
bash scripts/create-employee.sh
# Enter finance@aits.example and a distinct temporary password.
```

<p align="center">
  <a href="../evidence/screenshots/05-employee-isolation-finance-created.webp"><img src="../evidence/screenshots/05-employee-isolation-finance-created.webp" alt="Second synthetic employee account created." width="800"></a>
</p>
<sub>58 · Second synthetic employee account created.</sub>

Sign in as the finance employee and complete the first-login password change.

<p align="center">
  <a href="../evidence/screenshots/05-employee-isolation-finance-login.webp"><img src="../evidence/screenshots/05-employee-isolation-finance-login.webp" alt="Second employee Cognito login; password field omitted." width="390"></a>
</p>
<sub>59 · Second employee Cognito login; password field omitted.</sub>

Despite the first employee's existing five records, the finance workspace starts with zero.

<p align="center">
  <a href="../evidence/screenshots/05-employee-isolation-finance-empty.webp"><img src="../evidence/screenshots/05-employee-isolation-finance-empty.webp" alt="Finance account initially has zero visible documents." width="880"></a>
</p>
<sub>60 · Finance account initially has zero visible documents.</sub>

Submit `service-invoice.pdf`. Wait for it to complete and open the details to confirm extracted text. Record the synthetic invoice document ID privately for the direct API verification.

<p align="center">
  <a href="../evidence/screenshots/05-employee-isolation-finance-invoice-completed.webp"><img src="../evidence/screenshots/05-employee-isolation-finance-invoice-completed.webp" alt="Finance invoice completed; 48 extracted lines." width="880"></a>
</p>
<sub>61 · Finance invoice completed; 48 extracted lines.</sub>

**Result** — the finance employee's isolated workspace contains its own completed invoice (1 page, 48 lines) after starting with zero records.

### P08 Verify the first employee's workspace and API permissions

Sign out and return as `byserkan@aits.example`. The first employee still has five documents and does not see the finance invoice.

<p align="center">
  <a href="../evidence/screenshots/05-employee-isolation-original-user-five.webp"><img src="../evidence/screenshots/05-employee-isolation-original-user-five.webp" alt="Original employee still has own five documents." width="880"></a>
</p>
<sub>62 · Original employee still has own five documents.</sub>

A UI-only test is insufficient. From the first employee's own authorized portal, run the reviewed [owner-isolation-check.js](../application/owner-isolation-check.js) test snippet in the browser developer console of the trusted deployed portal. Supply the finance employee's actual synthetic document ID to the function. Never paste unreviewed code or disclose the authenticated token.

```javascript
// After reviewing/loading application/owner-isolation-check.js:
await verifyDocFlowOwnership("REPLACE_WITH_FINANCE_DOCUMENT_ID");
```

The script first requests an owned completed document, then asks the same API session for the other employee's metadata, extracted results and original file. The expected behavior is HTTP 200 for the owned record and HTTP 404 for each foreign-record endpoint; 404 intentionally avoids disclosing record existence.

<p align="center">
  <a href="../evidence/screenshots/05-employee-isolation-api-ownership-check.webp"><img src="../evidence/screenshots/05-employee-isolation-api-ownership-check.webp" alt="Own record HTTP 200; finance metadata, results and source HTTP 404." width="548"></a>
</p>
<sub>63 · Own record HTTP 200; finance metadata, results and source HTTP 404.</sub>

| Request using the first employee's session | Actual HTTP |
|---|---:|
| Own document | 200 |
| Finance document | 404 |
| Finance extracted results | 404 |
| Finance original file | 404 |

I confirmed that all three Finance routes returned HTTP 404 in the first employee’s session.

### P09 Retrieve originals and extraction results

With the original employee signed in, open a completed purchase order or receipt. Use **Download original**, **Download text**, and **Download JSON**. Review the original PDF/image and extracted text, including the page and confidence information in the JSON.

**[Watch the original, text and JSON download verification (27-second selected excerpts)](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/demos/#results)**

The selected excerpts preserve the order of the original, plain text and JSON retrieval steps.


### O01 Application overview and alarm health

In CloudWatch, open the overview and inspect Application Map and Services. The screenshot shows the DocFlow dispatcher, worker and standalone Lambda services listed as uninstrumented. It is not a claim of full distributed tracing or Application Signals instrumentation.

<p align="center">
  <a href="../evidence/screenshots/06-monitoring-cloudwatch-app-map.webp"><img src="../evidence/screenshots/06-monitoring-cloudwatch-app-map.webp" alt="CloudWatch application map: services shown as uninstrumented." width="880"></a>
</p>
<sub>64 · CloudWatch application map: services shown as uninstrumented.</sub>

Open the CloudWatch alarms overview. At the captured moment all four project alarms were OK (two Step Functions and two SQS); prior controlled failures had demonstrated actual alarm transitions and email delivery.

<p align="center">
  <a href="../evidence/screenshots/06-monitoring-cloudwatch-alarms-ok.webp"><img src="../evidence/screenshots/06-monitoring-cloudwatch-alarms-ok.webp" alt="Four CloudWatch alarms in OK at time of capture." width="880"></a>
</p>
<sub>65 · Four CloudWatch alarms in OK at time of capture.</sub>

I compared the earlier workflow and queue alerts with the final CloudWatch view. All four alarms showed `OK` at that checkpoint.

<p align="center">
  <a href="#explore-the-implementation" title="Back to Top"><img src="../assets/navigation/go-top.png" alt="Back to Top" width="149"></a>
</p>
