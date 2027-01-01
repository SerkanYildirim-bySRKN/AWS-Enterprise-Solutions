# Infrastructure and source inventory

[Case study](../README.md) · [Engineering notes](../docs/ENGINEERING.md) · [Illustrated guide](../docs/IMPLEMENTATION.md)

## Deployment order and dependencies

| Template | Purpose and inputs |
|---|---|
| [Primary foundation](AITS-Resilience-Primary-Foundation-V1.0.yaml) | Private versioned document and evidence buckets, audit trail and primary vault. |
| [Recovery foundation](AITS-Resilience-Recovery-Foundation-V1.0.yaml) | Destination vault and restore bucket in the recovery Region. |
| [Backup permissions](AITS-Resilience-Backup-Permissions-V1.1.yaml) | Backup, copy and restore roles with the corrected managed-rule permissions. |
| [Document response](AITS-Resilience-Incident-Response-V1.1.yaml) | Approved version, length, digest, last modification time, ticket reference, priority and team topics. The simulator checks both recovery points. |
| [EC2 response](AITS-Resilience-EC2-Incident-Response-V1.1.yaml) | Existing CloudOps group, target group, peer and selected instance, original network configuration, encrypted volume, GuardDuty detector, event cutoff, evidence bucket and team topics. |

These templates describe the exercised environment. The source retains its regional dependencies and naming patterns. The public edition uses solution and exercise tags. No live parameter files are included. The interactive site runs independently of these templates.

## Workflow implementation

| Component | Source |
|---|---|
| Document event and recovery | [Simulator](../application/document-response/simulator.py) · [Handler](../application/document-response/response.py) · [Template generator](../application/document-response/build_template.py) |
| EC2 incident | [Registration](../application/ec2-response/detect.py) · [Response](../application/ec2-response/respond.py) · [Shared handler](../application/ec2-response/handler.py) · [Template generator](../application/ec2-response/build.py) |
| EC2 preflight | [Change set preparation](../application/ec2-response/prepare-change-set.sh) |

The EC2 preparation script reads AWS resources and can create a CloudFormation change set. Execution is a separate operator decision. The EC2 generator writes its output to this directory. Use a clean working copy when rebuilding templates.

[Run the offline tests](../docs/ENGINEERING.md#local-validation)
