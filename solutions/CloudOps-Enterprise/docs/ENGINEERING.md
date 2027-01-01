# CloudOps Enterprise · Engineering notes

[CloudOps overview](../README.md) · [Illustrated implementation](IMPLEMENTATION.md) · [Full system diagram](../architecture/overview.png)

## Deployment boundary

I deployed the original [V3.1 stack](../infrastructure/AITS-CloudOps-Enterprise-V3.1-VPCOrigin.yaml) under the name `AwesomeITS` in N. Virginia. Its launch template bootstrapped the application on Amazon Linux 2023. CloudFormation waited for instance signals during creation. The [standalone Flask source](../application/app.py) is available for inspection. The launch template uses its embedded copy.

The later enterprise rollout used separate CloudOps and notification stacks. The [CloudSight queue history and Athena results](../README.md#cloudsight-integration) show how changes to the service desk appeared in reporting. Deploying V3.1 alone recreates the earlier service desk design.

## Request handling

| Route | Decision | Effect |
| --- | --- | --- |
| `GET /` | Query StatusCreatedIndex by ticket status | Return the newest 50 matching items. Index updates can take time to appear. |
| `POST /tickets` | Require a title and accepted priority. Limit the whole request to 5 MiB. | Store a sanitized filename under the ticket prefix and attempt a conditional ticket insert. |
| `POST /tickets/<id>/status` | Require an existing record and an allowed status | A missing ticket returns 404 without creating a partial record. |
| `GET /tickets/<id>/attachment` | Read the ticket by ID, then look up its S3 key | Return the file through the application without exposing a public bucket. |
| `GET /health` | Return server identity and application status | Test the running process. A separate ticket write tests persistence. |

The upload happens before the database write. If the insert fails, the handler attempts an S3 delete and logs an error if that call fails. I would reconcile unreferenced objects and their versions as a separate operating task.

## Security and availability

I selected a CloudFront VPC origin so the internal load balancer could stay private. The initial security group used the CloudFront origin-facing prefix list. A dedicated origin security group would narrow that ingress further. I would also encrypt both private HTTP hops and enforce per-user ticket permissions before handling customer data.

The two gateway endpoints carried S3 and DynamoDB requests. Outbound software and management traffic used the NAT gateway in each zone. Session Manager access kept inbound SSH out of the instance rules.

The recovery captures establish a successful ticket write at 19:06:34 UTC. Measuring interruption length would require continuous probes. The 50% CPU policy was configured separately from the replacement test.

## Deployment settings

| Parameter | Demonstrated value / template behavior |
| --- | --- |
| `TeamCidr1` | Required authorized IPv4 CIDR, `/24` through `/32`. Actual value omitted. |
| `TeamCidr2`–`TeamCidr5` | Optional additional IPv4 CIDRs with blank defaults. |
| `AvailabilityZoneA`, `AvailabilityZoneB` | `us-east-1a`, `us-east-1b` |
| `InstanceType` | `t3.small` |
| `LatestAmiId` | `/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64` |
| `EnableWaf` | `true` (additional regional WAF) |
| `EnableCloudTrail` | `true` |
| `AlertEmail` | Supplied and confirmed. Private value omitted |
| `ManagedRulesMode` | `COUNT` (edge group override observed) |
| `ViewerRateLimit` | `2000` (per source IP, five-minute window) |
| `CloudFrontOriginSecurityGroupId` | Blank. Managed prefix list ingress retained |

## Diagnostic checks

The following commands are **reproducible examples** except where explicitly identified as observed. Use your own stack name, Region and authorized AWS identity. Never paste credentials into a public issue or README.

```bash
aws cloudformation describe-stacks --stack-name AwesomeITS --region us-east-1 \
  --query 'Stacks[0].{Status:StackStatus,Outputs:Outputs}'
aws cloudformation list-stack-resources --stack-name AwesomeITS --region us-east-1
```

I used these checks during the Session Manager review.

```bash
whoami
hostname
cat /etc/os-release
uptime
systemctl is-active aits
systemctl is-enabled aits
systemctl status aits --no-pager
curl -i --max-time 10 http://127.0.0.1:8000/health
```

For startup and agent issues, the following checks help isolate the failing process.

```bash
sudo tail -n 100 /var/log/aits-bootstrap.log
sudo tail -n 100 /var/log/aits/app.log
sudo systemctl status amazon-ssm-agent amazon-cloudwatch-agent --no-pager
```

A 403 at the edge calls for checking the scheme and viewer address. When the local endpoint works but the target stays unhealthy, compare the health path, port and security group source with the [recorded target configuration](IMPLEMENTATION.md#compute-and-target-health).

## Cost and lifecycle

| Choice | Cost implication | Review before changing it |
| --- | --- | --- |
| Two private t3.small instances | Continuous compute and root volumes | Compare capacity with request volume and time to replace a server. |
| One NAT gateway per zone | Two hourly gateway charges plus traffic | A single gateway would introduce a shared outbound dependency. |
| ALB, CloudFront and two web ACLs | Load balancing, delivery, rules and request charges | Review viewer restrictions and rule metrics together. |
| On-demand DynamoDB and versioned S3 | Request volume, storage and retained versions | Check recovery windows, older versions and audit retention. |

The configured AWS budget was USD 100. The December billing captures combined multiple workloads, so they do not establish a CloudOps total.

The original template applied retention policies to the ticket table, attachment and audit buckets, and their two encryption keys. Stack deletion and data retirement therefore required separate checks. In the final enterprise inventory on December 31, both CloudOps stacks had reached `DELETE_COMPLETE`. The tracked CloudOps data key was in `PendingDeletion`.

[Return to CloudOps Enterprise](../README.md)
