# Explore the implementation

I tested two recovery paths at Awesome IT Support. Follow the document from backup to a verified restore, or start with the CloudOps fleet and follow a security finding through to a resolved service request.

<p align="center">
  <a href="#data-protection"><img src="../assets/navigation/data-protection.png" alt="Data Protection · Backups and permissions" width="276"></a>
  <a href="#regional-recovery"><img src="../assets/navigation/regional-recovery.png" alt="Regional Recovery · Copy, restore and compare" width="276"></a>
  <a href="#document-recovery"><img src="../assets/navigation/document-recovery.png" alt="Document Recovery · Version history and integrity" width="276"></a>
</p>

<p align="center">
  <a href="#threat-detection"><img src="../assets/navigation/threat-detection.png" alt="Threat Detection · GuardDuty and team alerts" width="276"></a>
  <a href="#incident-response"><img src="../assets/navigation/incident-response.png" alt="Incident Response · Approval and containment" width="276"></a>
  <a href="#recovery-validation"><img src="../assets/navigation/recovery-validation.png" alt="Recovery Validation · Fleet health and service desk" width="276"></a>
</p>

## Data Protection

I started with one versioned PDF and a separate evidence bucket. A failed backup gave me the first useful test of the design. Could I correct the missing permission without broadening the role across the account?

### The first recovery point failed

The job failed before I had a recovery point I could trust. I traced the problem to EventBridge rule permissions used by AWS Backup.

![The first recovery point failed](../evidence/010-primary-backup-initial-failure.png)

### A scoped correction

I allowed the required lifecycle actions on the specific backup-managed rule. The next job reached 100% and completed.

![A scoped correction](../evidence/020-primary-backup-completed.png)

### Review the document response stack

The change set proposed fourteen additions. I reviewed the response resources before introducing a deletion event.

![Review the document response stack](../evidence/070-incident-change-set.png)

### Check deployment

CloudFormation completed the stack. I could now test what the rule would accept and what it would ignore.

![Check deployment](../evidence/080-incident-stack-completed.png)

### Reject an unrelated bucket

The intended event matched. A similar event from an unrelated bucket did not.

![Reject an unrelated bucket](../evidence/090-event-pattern-positive-and-unrelated.webp)

### Distinguish a marker from a permanent deletion

Deleting a specific version needs a different response. The event pattern excluded that case.

![Distinguish a marker from a permanent deletion](../evidence/095-event-pattern-permanent-delete-excluded.png)

### Separate permissions

The IAM simulation checked the object scope and the detection target. EventBridge had no route to start the approved recovery workflow directly.

![Separate permissions](../evidence/100-iam-simulator-and-eventbridge-scope.png)

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#regional-recovery"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Regional Recovery

Before testing deletion I wanted to know whether the same file could be reconstructed away from its original bucket. I copied the recovery point and used an independent destination.

### Copy into a second vault

The copy job completed in 463 seconds. The destination vault held the recovery point used for the restore.

![Copy into a second vault](../evidence/030-cross-region-copy-completed.webp)

### Restore into a private bucket

AWS Backup reported a completed restore. The job summary alone could not establish the contents of the PDF.

![Restore into a private bucket](../evidence/040-oregon-restore-completed.webp)

### Measure the job

The creation and completion timestamps put the restore at 255.531 seconds. This excludes the earlier copy and the later file comparison.

![Measure the job](../evidence/050-oregon-restore-timestamps.png)

### Compare both files

I downloaded each object independently. The SHA-256 digests matched and a byte comparison passed. With the regional path proven, I returned to the primary bucket.

![Compare both files](../evidence/060-oregon-byte-comparison.png)

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#document-recovery"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Document Recovery

I removed the current view of the test document while retaining the original version. The workflow had to identify the right event, involve the operator and restore the exact approved contents.

### Create the deletion event

The simulator returned the marker identifier for the one permitted object.

![Create the deletion event](../evidence/105-controlled-simulation.webp)

### Find the preserved version

The marker became current. The older PDF remained available by version ID.

![Find the preserved version](../evidence/110-incident-delete-marker-current.webp)

### Follow detection

The S3 event reached Step Functions. Detection completed in 1.45 seconds.

![Follow detection](../evidence/120-detection-execution.webp)

### Check the handoff

The notification step returned AWAITING_APPROVAL. A successful detection execution left recovery pending.

![Check the handoff](../evidence/130-notify-teams-advanced.webp)

### Security receives the incident

The alert gave the Security team the incident reference for review.

![Security receives the incident](../evidence/140-security-alert.webp)

### Operations receives the ticket reference

The second notification tied the incident to the existing service request.

![Operations receives the ticket reference](../evidence/150-operations-alert.webp)

### Read the incident record

DynamoDB held the reported priority, ticket reference and a pointer to the evidence.

![Read the incident record](../evidence/160-incident-registry-awaiting-approval.webp)

### Approve the exact incident

I supplied the incident identifier and explicit approval to the separate response workflow.

![Approve the exact incident](../evidence/170-operator-approval-input.webp)

### Trace the recovery branch

The workflow checked containment before restoring content. Each subsequent step depended on the previous result.

![Trace the recovery branch](../evidence/180-response-workflow.webp)

### Prove the restriction

The simulation role attempted a request against the protected object and received AccessDenied.

![Prove the restriction](../evidence/190-containment-verified.webp)

### Inspect the new version

The current version is the restored copy. Both the original and the intervening marker are still visible.

![Inspect the new version](../evidence/210-document-version-history.webp)

### Verify the downloaded content

The retrieved PDF matched the approved digest and the expected 153,011 bytes. The response recorded LOCAL_RECOVERED.

![Verify the downloaded content](../evidence/200-recovery-validation.webp)

### Read the final state

The registry shows the integrity result and measured interval from approval to validation.

![Read the final state](../evidence/220-incident-registry-recovered.webp)

### Reconcile the sequence

The timestamps separate the wait for approval from containment and automated recovery.

![Reconcile the sequence](../evidence/230-incident-registry-approval-containment.webp)

### Retain the incident history

Five JSON objects preserve the document workflow records. The public guide shows their presence without distributing their contents.

![Retain the incident history](../evidence/240-incident-evidence-preserved.webp)

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#threat-detection"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Threat Detection

I moved from the document to the CloudOps application fleet. Before triggering a finding, I checked which instance would be investigated and which one would continue serving requests.

### Establish desired capacity

Two instances were in service. The group had a minimum of two and a maximum of six.

![Establish desired capacity](../evidence/260-ec2-baseline-asg.webp)

### Verify the load balancer baseline

Both original targets passed health checks before the exercise.

![Verify the load balancer baseline](../evidence/540-ec2-baseline-alb-health.webp)

### Review the new resources

The EC2 change set proposed sixteen additions for the response workflow.

![Review the new resources](../evidence/530-ec2-reviewed-change-set.webp)

### Check stack creation

The response stack completed and its resources were available.

![Check stack creation](../evidence/270-ec2-stack-resources.png)

### Locate the two workflows

The stack outputs identify the incident registry and separate detection and response workflows.

![Locate the two workflows](../evidence/280-ec2-stack-outputs.webp)

### Limit the event pattern

The rule selected the intended finding type, account, Region and instance.

![Limit the event pattern](../evidence/290-ec2-event-pattern.webp)

### Route to detection only

The rule targeted the detection state machine. The delivery queue covers failures to deliver the event to that target.

![Route to detection only](../evidence/300-ec2-event-target.webp)

### Trigger a controlled DNS event

The selected host issued a query against the AWS test domain.

![Trigger a controlled DNS event](../evidence/310-ec2-authorized-dns-query.png)

### Identify the finding

GuardDuty produced a native high-severity finding with a score of 8 and began a malware scan.

![Identify the finding](../evidence/320-ec2-guardduty-finding.webp)

### Confirm the activity

The DNS request details matched the test. I used the activity and resource together to establish the scope.

![Confirm the activity](../evidence/330-ec2-finding-dns-detail.webp)

### Register once and notify

The detection workflow registered the finding, checked for duplicates and reached the notification step.

![Register once and notify](../evidence/340-ec2-detection-workflow.webp)

### Notify Security

The Security email included the severity and the need for approval.

![Notify Security](../evidence/350-ec2-security-notification.webp)

### Notify Operations

The Operations team received a separate message for the same event.

![Notify Operations](../evidence/360-ec2-operations-notification.webp)

### Hold the response

The registry showed AWAITING_APPROVAL. Detection had finished while the fleet was still intact.

![Hold the response](../evidence/370-ec2-registry-awaiting-approval.webp)

### Review the parallel scan

GuardDuty reported no threats or infected files in the scan. It completed before approval. The operator still needed to decide how to preserve the host.

![Review the parallel scan](../evidence/510-ec2-malware-scan-completed.webp)

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#incident-response"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Incident Response

I wanted to retain the original disk and remove the instance from the serving fleet. The order mattered. I checked the intended restrictions before approving any change to the network interface.

### Review inbound rules

The dedicated quarantine group contained no inbound permissions.

![Review inbound rules](../evidence/380-ec2-quarantine-inbound.webp)

### Review outbound rules

The only configured outbound destination was the loopback address. I checked both directions before proceeding.

![Review outbound rules](../evidence/390-ec2-quarantine-outbound.webp)

### Check the proposed change

IAM simulation evaluated permission to apply the selected group to the intended network interface.

![Check the proposed change](../evidence/400-ec2-iam-simulation.webp)

### Authorize the response

After review, I started a separate execution with the incident reference and approval. The capacity measurement begins here.

![Authorize the response](../evidence/410-ec2-manual-approval.webp)

### Check preflight

The approved branch validated the expected configuration before requesting detachment.

![Check preflight](../evidence/420-ec2-response-workflow.webp)

### Follow the replacement

The group detached the original without lowering desired capacity. The activity log records the replacement launch.

![Follow the replacement](../evidence/460-ec2-asg-activity.webp)

### Account for all three hosts

The original remained running with the quarantine group. The peer and the replacement belonged to the serving fleet.

![Account for all three hosts](../evidence/430-ec2-fleet-three-instances.webp)

### Preserve the disk

The encrypted EBS snapshot reached completion. This preserved the volume separately from the server.

![Preserve the disk](../evidence/480-ec2-encrypted-snapshot.webp)

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="#recovery-validation"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>

## Recovery Validation

I checked the infrastructure first and the service desk second. An alarm delivered after recovery also showed why it matters to read the underlying measurement periods.

### Understand the alarm

CloudWatch observed a minimum of one healthy target in two consecutive one-minute periods. The notification arrived after workflow validation and referred to those earlier samples.

![Understand the alarm](../evidence/550-ec2-cloudwatch-healthy-target-alarm.png)

### Verify group membership

The surviving instance and its replacement were both healthy and in service at the desired capacity of two.

![Verify group membership](../evidence/450-ec2-asg-recovered.png)

### Verify target registration

The load balancer had two healthy targets. The original affected instance was absent.

![Verify target registration](../evidence/470-ec2-alb-two-healthy-targets.png)

### Stop the recovery clock

The workflow checked the peer, replacement, quarantine configuration and completed snapshot. It recorded capacity recovery 97 seconds after approval.

![Stop the recovery clock](../evidence/440-ec2-capacity-recovery-validation.webp)

### Check the registry

The incident state now read CAPACITY_RECOVERED. The record linked the replacement and the snapshot.

![Check the registry](../evidence/500-ec2-registry-capacity-recovered.webp)

### Inspect the evidence trail

Seven records cover detection, notification, approval, detachment, quarantine, the snapshot request and recovery validation.

![Inspect the evidence trail](../evidence/520-ec2-seven-evidence-objects.webp)

### Open the recovered service desk

The portal displayed four existing requests. I then created a new Critical ticket, retrieved it and resolved it in the portal.

![Open the recovered service desk](../evidence/490-ec2-post-recovery-portal.webp)

### Match the ticket email

The notification confirmed creation of the same Critical request. The recording shows its subsequent resolution and the updated queue counters.

![Match the ticket email](../evidence/560-ec2-post-recovery-ticket-notification.webp)

[▶ Watch the recorded ticket transaction · 1:21](https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/#video)

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" alt="Back to top" width="146"></a>
  <a href="../README.md#design-decisions"><img src="../assets/navigation/go-next.png" alt="Next" width="118"></a>
</p>
