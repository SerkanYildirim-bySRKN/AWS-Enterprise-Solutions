# Infrastructure source

Each version includes the template source, generated CloudFormation template, Lambda code, scripts and local tests. Apply all three versions to the same stack, `docflow-enterprise`, in order.

| Folder | Phase | Defined template resources | Workflow states |
|---|---|---:|---:|
| `docflow-enterprise` | Foundation + IAM client, controlled fault injection | 39 | 14 |
| `docflow-enterprise-security-upgrade` | GuardDuty S3 malware protection and fail-closed scan gate | 41 | 22 |
| `docflow-enterprise-portal` | Final endpoint, Cognito, private S3 portal, CloudFront and owner checks | 58 | 22 |

See [deployment](../docs/IMPLEMENTATION.md). Resource counts are definitions in the supplied templates; actual created counts depend on conditions. The final version includes four IAM routes and six JWT routes. The earlier versions preserve the deployment sequence. Apply updates in order and avoid downgrading the portal stack.
