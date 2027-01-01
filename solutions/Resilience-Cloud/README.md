![Resilience Cloud — Incident response and disaster recovery on AWS](assets/banner.png)

# Resilience Cloud

## Project overview

What happens when a business document disappears from a shared workspace? What if one of the two servers behind the service desk triggers a security alert?

At Awesome IT Support (AITS), the support team needs to keep working while engineers establish what happened. Restoring a document could erase its history. Terminating a suspect server could destroy evidence that Security still needs.

I built Resilience Cloud around two decisions. Which version of the document can we trust? Which server can we take out of service safely? In both workflows, detection runs automatically. An operator reviews the evidence before recovery begins.

[Explore the architecture](https://aws.bysrkn.com/solutions/Resilience-Cloud/architecture/) · [Replay an incident](https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/) · [Follow the implementation](docs/IMPLEMENTATION.md)

## Solution architecture

CloudOps Enterprise already had two application servers behind an internal load balancer, with tickets in DynamoDB and attachments in Amazon S3. I added recovery workflows outside that fleet so they could run independently of either server.

[![Explore the CloudOps application and recovery architecture](assets/architecture.png)](https://aws.bysrkn.com/solutions/Resilience-Cloud/architecture/)

<p align="center"><a href="https://aws.bysrkn.com/solutions/Resilience-Cloud/architecture/"><strong>Explore the interactive architecture ↗</strong></a></p>

## Recovery results

![Approval to fleet and snapshot verification took 97 seconds. Local document verification took 2.23 seconds after approval. The regional restore took about 4 minutes 16 seconds. Document contents matched.](assets/outcomes.png)

I measured operator review and automated recovery separately. The document incident took **31 minutes 21 seconds** from deletion to validation. The EC2 incident took **8 hours 14 minutes 21 seconds** from the triggering event through capacity validation, including an overnight review.

The document detection workflow ran for 1.45 seconds. Copying the backup to the recovery vault took 7 minutes 43 seconds. [See the measurements and their starting points](docs/ENGINEERING.md#recovery-measurements).

## Interactive incident replay

[![Review the GuardDuty finding and approve the simulated response](assets/replay.png)](https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/)

Choose an incident and step through the recorded sequence. At the approval stage, inspect the captured evidence and decide when to continue. The replay runs entirely in the browser.

<p align="center"><a href="https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/"><strong>Replay the EC2 incident ↗</strong></a> &nbsp; · &nbsp; <a href="https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/#document"><strong>Recover the document ↗</strong></a></p>

## Business document recovery

I used a dedicated copy of the service overview PDF. Deleting it created a marker in S3. The document disappeared from an ordinary read, but its original version was still there.

After approval, the workflow restricted the simulation role and verified that a real request was denied. It then copied the trusted version back to the same key. The restored PDF became current while the delete marker and original remained in the version history.

![S3 shows the new current version, the delete marker and the preserved original](evidence/210-document-version-history.webp)

The recovered file matched all **153,011 bytes** and the original SHA-256 digest. [Follow the recovery checks](docs/IMPLEMENTATION.md#document-recovery).

## Cross-Region disaster recovery

Before the deletion exercise, I tested a second way to recover the document. The first backup failed because its role lacked permissions for an AWS Backup-managed EventBridge rule. I narrowed the permission change to that rule and ran the backup again.

I copied the recovery point to another Region, restored the PDF into a separate private bucket and compared the files byte for byte. This tested whether we could recover the data independently of the primary bucket. The application stayed in its original Region.

![Independent file comparison after the regional restore](evidence/060-oregon-byte-comparison.png)

[Inspect the backup correction](docs/IMPLEMENTATION.md#data-protection) · [Follow the regional restore](docs/IMPLEMENTATION.md#regional-recovery)

## Security incident response

A controlled DNS query generated a severity-8 GuardDuty finding on one of the CloudOps servers. EventBridge routed the finding to the detection workflow. Security and Operations received email notifications while the incident waited for approval.

I chose to preserve the server for investigation. Detaching it without reducing desired capacity caused Auto Scaling to launch a replacement. The workflow verified the quarantine security group on the original network interface and requested an encrypted EBS snapshot.

CloudWatch recorded **one healthy target in two consecutive one-minute periods**. Within 97 seconds of approval, the workflow verified two healthy targets and a completed snapshot.

![The affected instance remained separate while the healthy peer and replacement served the application](evidence/430-ec2-fleet-three-instances.webp)

Three running instances made sense here. Two served the application. The third held evidence.

[Review the detection](docs/IMPLEMENTATION.md#threat-detection) · [Inspect containment and replacement](docs/IMPLEMENTATION.md#incident-response)

## Application recovery validation

Two healthy targets answered the infrastructure question. Could a support engineer still resolve a request?

I opened the CloudOps portal, created a Critical ticket, retrieved it and marked it resolved. The queue counters updated and the matching new-ticket notification arrived.

<p align="center">
  <a href="https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/#video"><img src="evidence/490-ec2-post-recovery-portal.webp" alt="CloudOps service desk after recovery" width="300"></a><br>
  <a href="https://aws.bysrkn.com/solutions/Resilience-Cloud/replay/#video"><strong>▶ Watch the service desk validation · 1:21</strong></a>
</p>

[See the health checks, incident records and ticket email](docs/IMPLEMENTATION.md#recovery-validation)

## Design decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Separate detection from response | A finding can trigger a review without authorizing a change to the fleet. | Operator availability affects elapsed recovery time. |
| Restore a new current version | The original and delete marker survive for investigation. | Version history requires a retention policy. |
| Maintain a regional backup | A second copy provides an independent recovery path. | Copy time and storage cost increase. |
| Detach the original host | Security retains the server while Auto Scaling restores capacity. | Redundancy falls during replacement and the retained host incurs cost. |
| Test a business transaction | A working ticket and notification exercise more of the system than a health check. | One transaction measures functionality at that moment. |

## Enterprise integration

- [CloudOps Enterprise](../CloudOps-Enterprise/README.md) supplies the service desk, fleet, target group and Operations topic.
- [Sentinel Cloud Security](../Sentinel-Cloud-Security/README.md) supplies the shared Security notification topic. GuardDuty generated the EC2 finding.
- [CloudSight Analytics](https://aws.bysrkn.com/architecture/enterprise/#view-5) reads the recovery registries and correlates the document incident with its CloudOps ticket.

[View Resilience Cloud on the enterprise map](https://aws.bysrkn.com/architecture/enterprise/#view-4)

## Illustrated implementation

[Explore the implementation](docs/IMPLEMENTATION.md) from the first backup failure to the final ticket notification. Each step includes the original evidence.

## Infrastructure and application source

[Engineering notes and test commands](docs/ENGINEERING.md) · [CloudFormation templates](infrastructure/README.md) · [Document workflow](application/document-response/response.py) · [EC2 response](application/ec2-response/respond.py)

[Return to AWS Enterprise Solutions](../../README.md)
