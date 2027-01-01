# Explore the implementation

Choose an area to see how I built and tested the service desk. Select any screenshot to open it at full size.

<p align="center">
  <a href="#deployment-and-provisioning" title="Deployment &amp; Provisioning · CloudFormation and stack setup"><img src="../assets/navigation/area-provision.png" width="276" alt="Deployment &amp; Provisioning · CloudFormation and stack setup"></a>
  <a href="#network-and-compute" title="Network &amp; Compute · VPC, load balancing and EC2"><img src="../assets/navigation/area-network.png" width="276" alt="Network &amp; Compute · VPC, load balancing and EC2"></a>
  <a href="#data-and-storage" title="Data &amp; Storage · DynamoDB, S3 and encryption"><img src="../assets/navigation/area-data.png" width="276" alt="Data &amp; Storage · DynamoDB, S3 and encryption"></a>
</p>

<p align="center">
  <a href="#application-workflow" title="Application Workflow · Tickets, files and status changes"><img src="../assets/navigation/area-workflow.png" width="276" alt="Application Workflow · Tickets, files and status changes"></a>
  <a href="#security-and-access" title="Security &amp; Access · Private access, HTTPS and WAF"><img src="../assets/navigation/area-access.png" width="276" alt="Security &amp; Access · Private access, HTTPS and WAF"></a>
  <a href="#resilience-and-operations" title="Resilience &amp; Operations · Auto Scaling and monitoring"><img src="../assets/navigation/area-recovery.png" width="276" alt="Resilience &amp; Operations · Auto Scaling and monitoring"></a>
</p>

## Deployment and Provisioning

I used CloudFormation to deploy the service desk across two Availability Zones in N. Virginia. Before I created the stack, I checked where traffic would enter the network and reviewed the resources AWS would create.

### Deployment planning

I checked the CloudFront origin-facing prefix list in N. Virginia and mapped the two Availability Zones. These checks established which source could reach the internal load balancer and where to place the servers.

<p align="center">
  <a href="../images/003-step-03-managed-prefix-lists.webp"><img src="../images/003-step-03-managed-prefix-lists.webp" alt="Regional managed prefix list inventory, including CloudFront origin-facing IPv4." width="900"></a>
</p>

<sub>003 · Regional managed prefix list inventory, including CloudFront origin-facing IPv4.</sub>

<p align="center">
  <a href="../images/004-step-03-availability-zones.webp"><img src="../images/004-step-03-availability-zones.webp" alt="CloudShell Availability Zone name and physical ID mapping." width="900"></a>
</p>

<sub>004 · CloudShell Availability Zone name and physical ID mapping.</sub>

### Stack creation

I reviewed the parameters and change set before provisioning. The planned 59 additions matched the initial deployment. The resource inventory connects the application to the network, encryption keys, logging and alerting resources created alongside it.

<p align="center">
  <a href="../images/007-step-05-stack-parameters.png"><img src="../images/007-step-05-stack-parameters.png" alt="Stack name and visible deployment parameters. Origin security group parameter blank." width="900"></a>
</p>

<sub>007 · Stack name and visible deployment parameters. Origin security group parameter blank.</sub>

<p align="center">
  <a href="../images/008-step-05-stack-tags.webp"><img src="../images/008-step-05-stack-tags.webp" alt="Stack tags and no dedicated CloudFormation service role selected." width="900"></a>
</p>

<sub>008 · Stack tags and no dedicated CloudFormation service role selected.</sub>

<p align="center">
  <a href="../images/012-step-05-change-set-ready.webp"><img src="../images/012-step-05-change-set-ready.webp" alt="Standard change set ready for execution with 59 resource additions." width="900"></a>
</p>

<sub>012 · Standard change set ready for execution with 59 resource additions.</sub>

<p align="center">
  <a href="../images/014-step-05-aws-managed-validation.webp"><img src="../images/014-step-05-aws-managed-validation.webp" alt="Supported AWS-managed deployment validations passed." width="900"></a>
</p>

<sub>014 · Supported AWS-managed deployment validations passed.</sub>

<p align="center">
  <a href="../images/017-step-05-resources-complete-01.webp"><img src="../images/017-step-05-resources-complete-01.webp" alt="Stack CREATE_COMPLETE and resource inventory (part 1)." width="900"></a>
</p>

<sub>017 · Stack CREATE_COMPLETE and resource inventory (part 1).</sub>

<p align="center">
  <a href="../images/018-step-05-resources-complete-02.webp"><img src="../images/018-step-05-resources-complete-02.webp" alt="Resource inventory including CloudFront VPC Origin, KMS, WAF and alarms." width="900"></a>
</p>

<sub>018 · Resource inventory including CloudFront VPC Origin, KMS, WAF and alarms.</sub>

<p align="center">
  <a href="../images/019-step-05-resources-complete-03.webp"><img src="../images/019-step-05-resources-complete-03.webp" alt="Resource inventory including ALB, NAT gateways, dashboard and routing." width="900"></a>
</p>

<sub>019 · Resource inventory including ALB, NAT gateways, dashboard and routing.</sub>

<p align="center">
  <a href="../images/020-step-05-resources-complete-04.webp"><img src="../images/020-step-05-resources-complete-04.webp" alt="Resource inventory including subnets, endpoints, DynamoDB, trail and WAF." width="900"></a>
</p>

<sub>020 · Resource inventory including subnets, endpoints, DynamoDB, trail and WAF.</sub>

<p align="center">
  <a href="../images/021-step-05-resources-complete-05.webp"><img src="../images/021-step-05-resources-complete-05.webp" alt="Final resource inventory rows, including VPC Flow Logs and regional WAF association." width="900"></a>
</p>

<sub>021 · Final resource inventory rows, including VPC Flow Logs and regional WAF association.</sub>

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#network-and-compute" title="Next · Network and Compute"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Network and Compute"></a>
</p>

## Network and Compute

The service desk needed a public HTTPS address while both application servers stayed private. I traced the route to the servers, then checked which targets could accept a request.

### Network boundaries

I traced the inbound path from the CloudFront prefix list to the internal load balancer on port 80. Only the load balancer security group could reach the application on port 8000. I also checked the two private route tables and their separate outbound paths.

<p align="center">
  <a href="../images/022-step-06-vpc-details-resource-map.png"><img src="../images/022-step-06-vpc-details-resource-map.png" alt="VPC details, DNS enabled and four-subnet resource map." width="900"></a>
</p>

<sub>022 · VPC details, DNS enabled and four-subnet resource map.</sub>

<p align="center">
  <a href="../images/023-step-06-expanded-resource-map.webp"><img src="../images/023-step-06-expanded-resource-map.webp" alt="CIDRs, subnet associations, route counts, NAT and gateway endpoint connections." width="900"></a>
</p>

<sub>023 · CIDRs, subnet associations, route counts, NAT and gateway endpoint connections.</sub>

<p align="center">
  <a href="../images/025-step-06-alb-inbound-rule.webp"><img src="../images/025-step-06-alb-inbound-rule.webp" alt="ALB HTTP port 80 restricted to CloudFront managed prefix list." width="900"></a>
</p>

<sub>025 · ALB HTTP port 80 restricted to CloudFront managed prefix list.</sub>

<p align="center">
  <a href="../images/026-step-06-app-inbound-rule.webp"><img src="../images/026-step-06-app-inbound-rule.webp" alt="EC2 TCP port 8000 restricted to ALB security group. No SSH rule." width="900"></a>
</p>

<sub>026 · EC2 TCP port 8000 restricted to ALB security group. No SSH rule.</sub>

### Compute and target health

I checked instance placement and target health before testing the application. I set the Auto Scaling group to maintain two instances, allow up to six and target 50% average CPU. I tested replacement after termination separately.

<p align="center">
  <a href="../images/027-step-07-ec2-instances.webp"><img src="../images/027-step-07-ec2-instances.webp" alt="Two running t3.small instances in separate AZs, 3/3 status checks, no public IPv4." width="900"></a>
</p>

<sub>027 · Two running t3.small instances in separate AZs, 3/3 status checks, no public IPv4.</sub>

<p align="center">
  <a href="../images/028-step-07-asg-capacity-launch-template.webp"><img src="../images/028-step-07-asg-capacity-launch-template.webp" alt="Auto Scaling at desired capacity 2. Minimum 2, maximum 6. Launch template v1." width="900"></a>
</p>

<sub>028 · Auto Scaling at desired capacity 2. Minimum 2, maximum 6. Launch template v1.</sub>

<p align="center">
  <a href="../images/029-step-07-asg-network-health.webp"><img src="../images/029-step-07-asg-network-health.webp" alt="Private subnets, balanced AZ distribution and EC2/ELB health checks with 900-second grace period." width="900"></a>
</p>

<sub>029 · Private subnets, balanced AZ distribution and EC2/ELB health checks with 900-second grace period.</sub>

<p align="center">
  <a href="../images/030-step-07-asg-advanced.webp"><img src="../images/030-step-07-asg-advanced.webp" alt="Default cooldown 300 seconds, warmup 180 seconds, service-linked role." width="900"></a>
</p>

<sub>030 · Default cooldown 300 seconds, warmup 180 seconds, service-linked role.</sub>

<p align="center">
  <a href="../images/031-step-07-cpu-target-tracking.webp"><img src="../images/031-step-07-cpu-target-tracking.webp" alt="Enabled target tracking at 50% average CPU, warmup 180 seconds and scale-in enabled." width="900"></a>
</p>

<sub>031 · Enabled target tracking at 50% average CPU, warmup 180 seconds and scale-in enabled.</sub>

<p align="center">
  <a href="../images/032-step-07-internal-alb.webp"><img src="../images/032-step-07-internal-alb.webp" alt="Active internal IPv4 Application Load Balancer in two private subnets." width="900"></a>
</p>

<sub>032 · Active internal IPv4 Application Load Balancer in two private subnets.</sub>

<p align="center">
  <a href="../images/033-step-07-alb-listener.webp"><img src="../images/033-step-07-alb-listener.webp" alt="HTTP:80 listener forwarding 100% to target group. Stickiness off." width="900"></a>
</p>

<sub>033 · HTTP:80 listener forwarding 100% to target group. Stickiness off.</sub>

<p align="center">
  <a href="../images/034-step-07-target-group-health.webp"><img src="../images/034-step-07-target-group-health.webp" alt="HTTP:8000 target group with /health, success code 200 and two healthy targets." width="900"></a>
</p>

<sub>034 · HTTP:8000 target group with /health, success code 200 and two healthy targets.</sub>

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#data-and-storage" title="Next · Data and Storage"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Data and Storage"></a>
</p>

## Data and Storage

A technician needs the same ticket and diagnostic file regardless of which server handles the request. I stored ticket details in DynamoDB and files in Amazon S3. CloudTrail delivered audit records to a separate bucket.

### Ticket storage

I checked the key structure before writing the first request. The application reads individual records by ticket ID and builds its work queue from a secondary index ordered by creation time within each status.

<p align="center">
  <a href="../images/035-step-08-dynamodb-settings.webp"><img src="../images/035-step-08-dynamodb-settings.webp" alt="Active on-demand table with TicketID string partition key and PITR on." width="900"></a>
</p>

<sub>035 · Active on-demand table with TicketID string partition key and PITR on.</sub>

<p align="center">
  <a href="../images/036-step-08-dynamodb-encryption-throughput.webp"><img src="../images/036-step-08-dynamodb-encryption-throughput.webp" alt="Warm throughput, deletion protection off, TTL off and customer-managed KMS key." width="900"></a>
</p>

<sub>036 · Warm throughput, deletion protection off, TTL off and customer-managed KMS key.</sub>

<p align="center">
  <a href="../images/038-step-08-dynamodb-gsi.webp"><img src="../images/038-step-08-dynamodb-gsi.webp" alt="Active StatusCreatedIndex, TicketStatus partition key, CreatedAt sort key, ALL projection." width="900"></a>
</p>

<sub>038 · Active StatusCreatedIndex, TicketStatus partition key, CreatedAt sort key, ALL projection.</sub>

### Attachment storage

I checked versioning, encryption and public access settings on the bucket that held diagnostic files. The lifecycle rules also addressed incomplete uploads and older versions.

<p align="center">
  <a href="../images/040-step-08-attachments-versioning.webp"><img src="../images/040-step-08-attachments-versioning.webp" alt="Attachment bucket versioning enabled." width="900"></a>
</p>

<sub>040 · Attachment bucket versioning enabled.</sub>

<p align="center">
  <a href="../images/041-step-08-attachments-encryption-tags.webp"><img src="../images/041-step-08-attachments-encryption-tags.webp" alt="Attachment bucket SSE-KMS, Bucket Key enabled and project tags." width="900"></a>
</p>

<sub>041 · Attachment bucket SSE-KMS, Bucket Key enabled and project tags.</sub>

<p align="center">
  <a href="../images/042-step-08-attachments-block-public-access.webp"><img src="../images/042-step-08-attachments-block-public-access.webp" alt="Attachment bucket Block all public access on." width="900"></a>
</p>

<sub>042 · Attachment bucket Block all public access on.</sub>

<p align="center">
  <a href="../images/043-step-08-attachments-bucket-policy.webp"><img src="../images/043-step-08-attachments-bucket-policy.webp" alt="DenyInsecureTransport policy for the bucket and objects." width="900"></a>
</p>

<sub>043 · DenyInsecureTransport policy for the bucket and objects.</sub>

<p align="center">
  <a href="../images/045-step-08-attachments-acl-redacted.webp"><img src="../images/045-step-08-attachments-acl-redacted.webp" alt="S3 Object Ownership was set to Bucket owner enforced. There were no public ACL grants." width="900"></a>
</p>

<sub>045 · S3 Object Ownership was set to Bucket owner enforced. There were no public ACL grants.</sub>

<p align="center">
  <a href="../images/046-step-08-attachments-lifecycle.webp"><img src="../images/046-step-08-attachments-lifecycle.webp" alt="Two enabled lifecycle rules for noncurrent versions and incomplete multipart uploads." width="900"></a>
</p>

<sub>046 · Two enabled lifecycle rules for noncurrent versions and incomplete multipart uploads.</sub>

### Audit storage

I reviewed the audit bucket separately. Its policy gave CloudTrail a scoped delivery path, and its versioning and retention settings differed from those of the attachment bucket.

<p align="center">
  <a href="../images/047-step-08-audit-versioning.webp"><img src="../images/047-step-08-audit-versioning.webp" alt="Audit bucket versioning enabled." width="900"></a>
</p>

<sub>047 · Audit bucket versioning enabled.</sub>

<p align="center">
  <a href="../images/048-step-08-audit-encryption-tags.webp"><img src="../images/048-step-08-audit-encryption-tags.webp" alt="Audit bucket SSE-S3 default encryption, Bucket Key disabled and project tags." width="900"></a>
</p>

<sub>048 · Audit bucket SSE-S3 default encryption, Bucket Key disabled and project tags.</sub>

<p align="center">
  <a href="../images/049-step-08-audit-block-public-access.webp"><img src="../images/049-step-08-audit-block-public-access.webp" alt="Audit bucket Block all public access on." width="900"></a>
</p>

<sub>049 · Audit bucket Block all public access on.</sub>

<p align="center">
  <a href="../images/050-step-08-audit-policy-cloudtrail.webp"><img src="../images/050-step-08-audit-policy-cloudtrail.webp" alt="CloudTrail service permissions scoped to source trail and account log path." width="900"></a>
</p>

<sub>050 · CloudTrail service permissions scoped to source trail and account log path.</sub>

<p align="center">
  <a href="../images/051-step-08-audit-policy-secure-transport.webp"><img src="../images/051-step-08-audit-policy-secure-transport.webp" alt="Bucket owner full control condition and denial of insecure transport." width="900"></a>
</p>

<sub>051 · Bucket owner full control condition and denial of insecure transport.</sub>

<p align="center">
  <a href="../images/053-step-08-audit-lifecycle-replication.webp"><img src="../images/053-step-08-audit-lifecycle-replication.webp" alt="No lifecycle or replication rules configured." width="900"></a>
</p>

<sub>053 · No lifecycle or replication rules configured.</sub>

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#application-workflow" title="Next · Application Workflow"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Application Workflow"></a>
</p>

## Application Workflow

I followed two support requests through the queue to see how the service desk handled attachments and status changes for individual tickets.

### Ticket workflow

I used the HTTPS application URL and synthetic tickets to check the complete request path. After confirming the first record, I attached a diagnostic file to a second ticket, inspected its storage, downloaded it and changed that ticket’s status.

<p align="center">
  <a href="../images/054-step-09-live-application.webp"><img src="../images/054-step-09-live-application.webp" alt="CloudFront-hosted application loaded with serving instance in AZ B." width="900"></a>
</p>

<sub>054 · CloudFront-hosted application loaded with serving instance in AZ B.</sub>

<p align="center">
  <a href="../images/055-step-09-cloudformation-outputs.webp"><img src="../images/055-step-09-cloudformation-outputs.webp" alt="Stack CREATE_COMPLETE, 18 outputs and application HTTPS endpoint." width="900"></a>
</p>

<sub>055 · Stack CREATE_COMPLETE, 18 outputs and application HTTPS endpoint.</sub>

<p align="center">
  <a href="../images/056-step-09-first-ticket.png"><img src="../images/056-step-09-first-ticket.png" alt="First synthetic support ticket shown under Open." width="900"></a>
</p>

<sub>056 · First synthetic support ticket shown under Open.</sub>

<p align="center">
  <a href="../images/057-step-09-first-ticket-dynamodb.webp"><img src="../images/057-step-09-first-ticket-dynamodb.webp" alt="First ticket persisted in DynamoDB. Scan returned one item." width="900"></a>
</p>

<sub>057 · First ticket persisted in DynamoDB. Scan returned one item.</sub>

#### Attach a diagnostic file

<p align="center">
  <a href="../images/058-step-09-attachment-form.webp"><img src="../images/058-step-09-attachment-form.webp" alt="Second synthetic ticket form with a file selected and serving instance in AZ A." width="900"></a>
</p>

<sub>058 · Second synthetic ticket form with a file selected and serving instance in AZ A.</sub>

<p align="center">
  <a href="../images/059-step-09-second-ticket.webp"><img src="../images/059-step-09-second-ticket.webp" alt="The VPN incident and the original computer request were open at the same time. Only the incident had a file." width="900"></a>
</p>

<sub>059 · The VPN incident and the original computer request were open at the same time. Only the incident had a file.</sub>

<p align="center">
  <a href="../images/060-step-09-attachment-metadata-dynamodb.webp"><img src="../images/060-step-09-attachment-metadata-dynamodb.webp" alt="Two persisted tickets. AttachmentKey and AttachmentName present for VPN ticket." width="900"></a>
</p>

<sub>060 · Two persisted tickets. AttachmentKey and AttachmentName present for VPN ticket.</sub>

<p align="center">
  <a href="../images/061-step-09-s3-uploaded-object.webp"><img src="../images/061-step-09-s3-uploaded-object.webp" alt="443-byte attachment stored under ticket-specific S3 key." width="900"></a>
</p>

<sub>061 · 443-byte attachment stored under ticket-specific S3 key.</sub>

<p align="center">
  <a href="../images/062-step-09-s3-object-encryption.webp"><img src="../images/062-step-09-s3-object-encryption.webp" alt="Actual uploaded object uses SSE-KMS, Bucket Key enabled, S3 Standard and CRC32." width="900"></a>
</p>

<sub>062 · Actual uploaded object uses SSE-KMS, Bucket Key enabled, S3 Standard and CRC32.</sub>

<p align="center">
  <a href="../images/063-step-09-attachment-download.webp"><img src="../images/063-step-09-attachment-download.webp" alt="Application download opened in text editor. Visible synthetic diagnostic contents match." width="900"></a>
</p>

<sub>063 · Application download opened in text editor. Visible synthetic diagnostic contents match.</sub>

#### Update the ticket status

<p align="center">
  <a href="../images/064-step-09-ticket-status-filter.png"><img src="../images/064-step-09-ticket-status-filter.png" alt="The In progress filter returned the VPN ticket with its download link intact." width="900"></a>
</p>

<sub>064 · The In progress filter returned the VPN ticket with its download link intact.</sub>

<p align="center">
  <a href="../images/065-step-09-ticket-status-dynamodb.webp"><img src="../images/065-step-09-ticket-status-dynamodb.webp" alt="Updated ticket status persisted. First ticket remained Open." width="900"></a>
</p>

<sub>065 · Updated ticket status persisted. First ticket remained Open.</sub>

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#security-and-access" title="Next · Security and Access"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Security and Access"></a>
</p>

## Security and Access

I checked three points of access. Administrators needed a private route to the servers, users needed HTTPS, and the web access rules needed to restrict incoming requests.

### Private administration

I used Session Manager to reach both servers. I checked the process, local health endpoint and monitoring agent. This let me separate an application startup problem from a routing or load balancer problem.

<p align="center">
  <a href="../images/066-step-10-session-manager-connection.png"><img src="../images/066-step-10-session-manager-connection.png" alt="Browser Session Manager shell connected to private EC2 in AZ A." width="900"></a>
</p>

<sub>066 · Browser Session Manager shell connected to private EC2 in AZ A.</sub>

<p align="center">
  <a href="../images/067-step-10-ec2-os-verification.png"><img src="../images/067-step-10-ec2-os-verification.png" alt="ssm-user, private hostname, Amazon Linux 2023 and uptime." width="900"></a>
</p>

<sub>067 · ssm-user, private hostname, Amazon Linux 2023 and uptime.</sub>

<p align="center">
  <a href="../images/068-step-10-application-systemd-service.png"><img src="../images/068-step-10-application-systemd-service.png" alt="aits.service active and enabled. Gunicorn master and two workers on port 8000." width="900"></a>
</p>

<sub>068 · aits.service active and enabled. Gunicorn master and two workers on port 8000.</sub>

<p align="center">
  <a href="../images/069-step-10-local-health-endpoint.png"><img src="../images/069-step-10-local-health-endpoint.png" alt="Local /health returned HTTP 200, JSON status ok and security headers." width="900"></a>
</p>

<sub>069 · Local /health returned HTTP 200, JSON status ok and security headers.</sub>

<p align="center">
  <a href="../images/070-step-10-ssm-cloudwatch-agent-verification.png"><img src="../images/070-step-10-ssm-cloudwatch-agent-verification.png" alt="SSM and CloudWatch agents active. Configured CloudWatch agent running." width="900"></a>
</p>

<sub>070 · SSM and CloudWatch agents active. Configured CloudWatch agent running.</sub>

<p align="center">
  <a href="../images/071-step-10-second-ec2-instance-verification.png"><img src="../images/071-step-10-second-ec2-instance-verification.png" alt="Second private EC2 instance accessible through Session Manager. Application service verified." width="900"></a>
</p>

<sub>071 · Second private EC2 instance accessible through Session Manager. Application service verified.</sub>

### Viewer and origin protocols

I compared the public health endpoint over HTTPS and HTTP. The viewer required HTTPS. The private origin used HTTP to reach the internal load balancer, which forwarded requests to port 8000.

<p align="center">
  <a href="../images/073-step-11-external-https-health-verification.png"><img src="../images/073-step-11-external-https-health-verification.png" alt="HTTPS health endpoint returns HTTP 200 via CloudFront." width="900"></a>
</p>

<sub>073 · HTTPS health endpoint returns HTTP 200 via CloudFront.</sub>

<p align="center">
  <a href="../images/074-step-11-http-access-rejected.png"><img src="../images/074-step-11-http-access-rejected.png" alt="HTTP request rejected with 403 under HTTPS-only viewer policy." width="900"></a>
</p>

<sub>074 · HTTP request rejected with 403 under HTTPS-only viewer policy.</sub>

<p align="center">
  <a href="../images/075-step-11-cloudfront-viewer-protocol-policy.png"><img src="../images/075-step-11-cloudfront-viewer-protocol-policy.png" alt="CloudFront HTTPS-only viewer protocol policy." width="900"></a>
</p>

<sub>075 · CloudFront HTTPS-only viewer protocol policy.</sub>

<p align="center">
  <a href="../images/076b-step-12-cloudfront-origin-configuration-full-view.png"><img src="../images/076b-step-12-cloudfront-origin-configuration-full-view.png" alt="CloudFront VPC origin configuration and private HTTP origin settings." width="900"></a>
</p>

<sub>076b · CloudFront VPC origin configuration and private HTTP origin settings.</sub>

<p align="center">
  <a href="../images/077-step-12-vpc-origin-resource-details.png"><img src="../images/077-step-12-vpc-origin-resource-details.png" alt="CloudFront VPC origin deployed and linked to internal ALB." width="900"></a>
</p>

<sub>077 · CloudFront VPC origin deployed and linked to internal ALB.</sub>

### Web access controls

I checked the two web ACLs independently. At the edge, the source restriction and rate rule could block requests. The managed rule groups ran in Count mode. The aggregate metrics showed a block without identifying its terminating rule.

<p align="center">
  <a href="../images/078-step-12-cloudfront-waf-association.png"><img src="../images/078-step-12-cloudfront-waf-association.png" alt="Global WAF enabled on CloudFront distribution." width="900"></a>
</p>

<sub>078 · Global WAF enabled on CloudFront distribution.</sub>

<p align="center">
  <a href="../images/078b-step-12-waf-request-metrics.png"><img src="../images/078b-step-12-waf-request-metrics.png" alt="WAF request summary: 28 total, 27 allowed and one blocked. Blocking rule not established." width="900"></a>
</p>

<sub>078b · WAF request summary: 28 total, 27 allowed and one blocked. Blocking rule not established.</sub>

<p align="center">
  <a href="../images/081-step-12-cloudfront-waf-rule-configuration.png"><img src="../images/081-step-12-cloudfront-waf-rule-configuration.png" alt="Global WAF rule order, actions and capacity." width="900"></a>
</p>

<sub>081 · Global WAF rule order, actions and capacity.</sub>

<p align="center">
  <a href="../images/082-step-12-waf-viewer-ip-restriction-rule.png"><img src="../images/082-step-12-waf-viewer-ip-restriction-rule.png" alt="Block rule uses NOT viewer IP set. Source IP inspection." width="900"></a>
</p>

<sub>082 · Block rule uses NOT viewer IP set. Source IP inspection.</sub>

<p align="center">
  <a href="../images/083-step-12-waf-viewer-rate-limiting-complete.png"><img src="../images/083-step-12-waf-viewer-rate-limiting-complete.png" alt="Rate-based blocking threshold: 2,000 requests per IP per five minutes." width="900"></a>
</p>

<sub>083 · Rate-based blocking threshold: 2,000 requests per IP per five minutes.</sub>

<p align="center">
  <a href="../images/084-step-12-aws-managed-common-rules.png"><img src="../images/084-step-12-aws-managed-common-rules.png" alt="Global AWS-managed Core Rule Set, 700 WCU, Count override." width="900"></a>
</p>

<sub>084 · Global AWS-managed Core Rule Set, 700 WCU, Count override.</sub>

<p align="center">
  <a href="../images/085-step-12-global-waf-default-action.png"><img src="../images/085-step-12-global-waf-default-action.png" alt="Global Web ACL default Allow and 703 WCU total capacity." width="900"></a>
</p>

<sub>085 · Global Web ACL default Allow and 703 WCU total capacity.</sub>

<p align="center">
  <a href="../images/086-step-12-regional-alb-waf-rules.png"><img src="../images/086-step-12-regional-alb-waf-rules.png" alt="Regional WAF rule inventory. One Count rule, 700 WCU." width="900"></a>
</p>

<sub>086 · Regional WAF rule inventory. One Count rule, 700 WCU.</sub>

<p align="center">
  <a href="../images/087-step-12-regional-waf-managed-rule-group.png"><img src="../images/087-step-12-regional-waf-managed-rule-group.png" alt="Regional AWS-managed Core Rule Set and Count override." width="900"></a>
</p>

<sub>087 · Regional AWS-managed Core Rule Set and Count override.</sub>

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
  <a href="#resilience-and-operations" title="Next · Resilience and Operations"><img src="../assets/navigation/go-next.png" width="149" alt="Next · Resilience and Operations"></a>
</p>

## Resilience and Operations

Would the queue still accept a ticket with one server offline? I tested the write during a server failure and compared the result with the recovery timeline in CloudWatch.

### Instance recovery

I terminated the instance in us-east-1a and submitted a new ticket. The surviving instance handled the write. In the next EC2 capture a replacement was already running with its checks still initializing.

<p align="center">
  <a href="../images/089-step-13-instance-termination-confirmation.png"><img src="../images/089-step-13-instance-termination-confirmation.png" alt="One EC2 instance selected for termination. Irreversible action confirmation." width="900"></a>
</p>

<sub>089 · One EC2 instance selected for termination. Irreversible action confirmation.</sub>

<p align="center">
  <a href="../images/090-step-13-instance-terminated.png"><img src="../images/090-step-13-instance-terminated.png" alt="The first instance was terminated. The server in us-east-1b remained running." width="900"></a>
</p>

<sub>090 · The first instance was terminated. The server in us-east-1b remained running.</sub>

<p align="center">
  <a href="../images/091-step-13-application-available-after-instance-termination.png"><img src="../images/091-step-13-application-available-after-instance-termination.png" alt="The new request appeared at 19:06:34 UTC, served by the instance in us-east-1b." width="900"></a>
</p>

<sub>091 · The new request appeared at 19:06:34 UTC, served by the instance in us-east-1b.</sub>

<p align="center">
  <a href="../images/092-step-13-automatic-instance-replacement.png"><img src="../images/092-step-13-automatic-instance-replacement.png" alt="Auto Scaling launched the replacement in us-east-1a. Its status checks were still initializing." width="900"></a>
</p>

<sub>092 · Auto Scaling launched the replacement in us-east-1a. Its status checks were still initializing.</sub>

### Monitoring and audit

I compared the change in healthy targets with the replacement sequence. CloudWatch showed recovery to two. I then checked alarms, CloudTrail delivery and the SNS subscription. Subscription confirmation alone did not establish alarm email delivery.

<p align="center">
  <a href="../images/093-step-14-cloudwatch-target-health-metrics.png"><img src="../images/093-step-14-cloudwatch-target-health-metrics.png" alt="HealthyHostCount returned to two and UnHealthyHostCount returned to zero." width="900"></a>
</p>

<sub>093 · HealthyHostCount returned to two and UnHealthyHostCount returned to zero.</sub>

<p align="center">
  <a href="../images/094-step-14-cloudwatch-alarms.png"><img src="../images/094-step-14-cloudwatch-alarms.png" alt="Six alarm states and thresholds. Scale-in alarm active and four action warnings visible." width="900"></a>
</p>

<sub>094 · Six alarm states and thresholds. Scale-in alarm active and four action warnings visible.</sub>

<p align="center">
  <a href="../images/095-step-14-cloudtrail-audit-logging.png"><img src="../images/095-step-14-cloudtrail-audit-logging.png" alt="Multi-region CloudTrail logging, recent delivery, validation and SSE-KMS enabled." width="900"></a>
</p>

<sub>095 · Multi-region CloudTrail logging, recent delivery, validation and SSE-KMS enabled.</sub>

<p align="center">
  <a href="../images/096c-step-14-sns-subscription-confirmed.png"><img src="../images/096c-step-14-sns-subscription-confirmed.png" alt="SNS email subscription confirmation succeeded." width="900"></a>
</p>

<sub>096c · SNS email subscription confirmation succeeded.</sub>

<p align="center">
  <a href="../images/096d-step-14-sns-console-confirmed-subscription.png"><img src="../images/096d-step-14-sns-console-confirmed-subscription.png" alt="SNS console confirms the email subscription." width="900"></a>
</p>

<sub>096d · SNS console confirms the email subscription.</sub>

### VPN access check

A separate request over VPN returned HTTP 403. To attribute that denial to a particular WAF rule, I would correlate the request with its terminating rule in the web ACL logs.

<p align="center">
  <a href="../images/097-waf-vpn-access-denied.png"><img src="../images/097-waf-vpn-access-denied.png" alt="CloudFront returned HTTP 403 during a VPN access attempt. Exact blocking rule not independently confirmed." width="900"></a>
</p>

<sub>097 · CloudFront returned HTTP 403 during a VPN access attempt. Exact blocking rule not independently confirmed.</sub>

<p align="center"><sub>CloudOps Enterprise · by SRKN</sub></p>

<p align="center">
  <a href="#explore-the-implementation"><img src="../assets/navigation/go-top.png" width="149" alt="Back to Top"></a>
</p>
