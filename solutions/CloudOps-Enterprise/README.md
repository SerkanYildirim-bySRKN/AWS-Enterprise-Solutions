<p align="center">
  <img src="assets/cloudops.png" alt="CloudOps Enterprise, a multi-AZ service desk on AWS, by SRKN" width="100%">
</p>

# CloudOps Enterprise

CloudOps Enterprise is an IT service desk I designed and deployed on AWS for Awesome IT Support (AITS). It gives technicians a shared queue where they can prioritize requests, review diagnostic files and track each incident from the first report through resolution.

Two requirements shaped the architecture. The support team needed to keep working during a server failure, and the application servers had to stay private. I distributed the workload across two Availability Zones and stored ticket records in DynamoDB and attachments in Amazon S3.

**[Explore the illustrated implementation guide](docs/IMPLEMENTATION.md)**

[Architecture](#architecture) · [Design decisions](#design-decisions) · [Ticket workflow](#ticket-workflow) · [Recovery test](#recovery-test) · [CloudSight integration](#cloudsight-integration) · [Operations](#operations) · [Source and evidence](#source-and-evidence)

## Architecture

An approved user reached CloudFront over HTTPS. A VPC origin connected CloudFront to an internal Application Load Balancer. From there, either private EC2 instance could handle the request and access the same ticket records and attachments.

<p align="center">
  <a href="architecture/ticket-path.png"><img src="architecture/ticket-path.png" alt="CloudFront routes ticket requests through an internal load balancer to either of two private EC2 instances sharing DynamoDB and S3" width="100%"></a>
</p>

**[Architecture explorer](https://serkanyildirim-bysrkn.github.io/AWS-Enterprise-Solutions/solutions/CloudOps-Enterprise/architecture/)** · [Network](architecture/network.png) · [Data](architecture/data.png) · [Operations diagram](architecture/operations.png)

The explorer traces requests, network routes, data access and monitoring across four views. Open `architecture/index.html` in a browser to explore the design offline.

## Design decisions

| Service desk requirement | Implementation | What I verified |
| --- | --- | --- |
| Keep the servers private | CloudFront VPC origin and an internal load balancer across two Availability Zones | [Neither EC2 instance had a public IPv4 address.](images/027-step-07-ec2-instances.webp) |
| Route work to a healthy server | The load balancer checked `/health` on port 8000. Auto Scaling maintained two instances. | [Both targets were healthy before the test.](images/034-step-07-target-group-health.webp) |
| Find open work quickly | A DynamoDB index grouped requests by status and ordered them by creation time. | [Updating one ticket left the other open.](images/065-step-09-ticket-status-dynamodb.webp) |
| Protect diagnostic files | A private, versioned S3 bucket held the files. DynamoDB stored their keys. | [The uploaded file used SSE-KMS encryption.](images/062-step-09-s3-object-encryption.webp) |

The original CloudFormation deployment in N. Virginia created **59 resources** and exposed **18 outputs**. The outputs linked the application URL, load balancer, ticket table and attachment bucket to the same deployment.

## Ticket workflow

I submitted a high-priority VPN incident with a diagnostic file. The queue already held a computer support request. Only the VPN incident offered a download, which let me check whether the application associated the file with the right ticket.

<p align="center">
  <a href="images/059-step-09-second-ticket.webp"><img src="images/059-step-09-second-ticket.webp" alt="Two open requests. The VPN incident has the only download link." width="900"></a>
</p>

<sub>The Open queue shows the VPN incident above the earlier computer request.</sub>

I followed ticket `AITS-D1960F5E5A62` from the queue to DynamoDB and S3. The [database record](images/060-step-09-attachment-metadata-dynamodb.webp) stored the object key. The same ticket ID appeared in the S3 prefix for the 443-byte diagnostic file.

<p align="center">
  <a href="images/062-step-09-s3-object-encryption.webp"><img src="images/062-step-09-s3-object-encryption.webp" alt="S3 object settings for the VPN ticket show server-side encryption with AWS KMS and a bucket key." width="900"></a>
</p>

<sub>The object properties confirm SSE-KMS encryption on the uploaded file itself.</sub>

I downloaded the file, checked its contents and moved the incident to **In progress**. The original request stayed **Open**.

One failure case shaped the code. If the database write failed after an upload, the application attempted to remove the uploaded object. The [ticket handler](application/app.py) logs cleanup failures for follow-up.

[Trace the upload, download and status change](docs/IMPLEMENTATION.md#ticket-workflow)

## Recovery test

On December 15, 2026, I terminated the instance in `us-east-1a`. A health check alone would have told me only that the application responded. I submitted a new service request to test whether the remaining server could still write to the queue.

| Observation | Evidence |
| --- | --- |
| One server left the fleet | [The instance in us-east-1b remained running.](images/090-step-13-instance-terminated.png) |
| The service desk accepted a write | [The surviving instance displayed ticket AITS-D1FA3CF1FAE9 at 19:06:34 UTC.](images/091-step-13-application-available-after-instance-termination.png) |
| Auto Scaling launched a replacement | [A new instance appeared in us-east-1a with checks initializing.](images/092-step-13-automatic-instance-replacement.png) |

<p align="center">
  <a href="images/093-step-14-cloudwatch-target-health-metrics.png"><img src="images/093-step-14-cloudwatch-target-health-metrics.png" alt="CloudWatch HealthyHostCount drops to one and returns to two while UnHealthyHostCount returns to zero." width="900"></a>
</p>

<sub>CloudWatch recorded two healthy targets again. The successful ticket submission establishes what a user could do during recovery.</sub>

[Review the recovery sequence](docs/IMPLEMENTATION.md#instance-recovery) · [Inspect monitoring and audit evidence](docs/IMPLEMENTATION.md#monitoring-and-audit)

## CloudSight integration

On December 28, 2026, I used CloudSight Analytics to compare open work with the total number of tickets. A DynamoDB Streams consumer updated the counts as tickets changed. I queried the three recorded snapshots in Amazon Athena.

| Time (UTC) | Queue activity | Open | In progress | Resolved | Total |
| --- | --- | ---: | ---: | ---: | ---: |
| 23:01:25 | Initial reading | 0 | 2 | 3 | 5 |
| 23:05:58 | One ticket resolved | 0 | 1 | 4 | 5 |
| 23:21:44 | New ticket submitted | 1 | 1 | 4 | 6 |

The first two snapshots both show five tickets. Resolving one of them cut the active queue from two requests to one. The next submission brought it back to two.

<p align="center">
  <a href="evidence/athena-ticket-history.webp"><img src="evidence/athena-ticket-history.webp" alt="Athena query results for three CloudOps queue snapshots, with the latest revision first" width="900"></a>
</p>

<sub>Amazon Athena returned the newest revision first. The initial snapshot appears in the bottom row, followed by two updates from DynamoDB Streams.</sub>

## Operations

**Access.** The HTTPS health request returned 200. Plain HTTP returned 403. I administered both servers through Session Manager. The original application relied on network access controls. I would add individual sign-in and ticket ownership checks before handling customer data.

**Availability and cost.** I kept one NAT gateway in each Availability Zone so outbound traffic could stay in its own zone. That choice increased the hourly baseline. Gateway endpoints carried application traffic to S3 and DynamoDB. [Review costs and lifecycle](docs/ENGINEERING.md#cost-and-lifecycle).

**Lifecycle.** The December 31, 2026 verification recorded deletion of both the CloudOps Enterprise and ticket notification stacks. The application encryption key was pending deletion at that check.

## Source and evidence

| Resource | What to look for |
| --- | --- |
| [Illustrated implementation](docs/IMPLEMENTATION.md) | Deployment, network isolation, storage, application tests and recovery |
| [Engineering notes](docs/ENGINEERING.md) | Deployment parameters, request handling, security decisions and operating costs |
| [CloudFormation template](infrastructure/AITS-CloudOps-Enterprise-V3.1-VPCOrigin.yaml) | Original V3.1 infrastructure and embedded application |
| [Flask application](application/app.py) · [Dependencies](application/requirements.txt) | Ticket routes, conditional writes and file handling |

**CloudOps Enterprise · by SRKN**
