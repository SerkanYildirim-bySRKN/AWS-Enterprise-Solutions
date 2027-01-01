# Operational considerations

[Project overview](../README.md)

The deployment was retired during enterprise cleanup. The [recorded monitoring sequence](IMPLEMENTATION.md#security-monitoring) shows how I reviewed a confidential activity alert.

## Security review

Use the identified employee, document, action, outcome, timestamp and event ID in an approved notification. Correlate these with CloudWatch's pseudonymous principal reference, document identifier and relevant server-side decisions. Review current classification and entitlement before considering a policy change. Avoid exposing document contents or credentials in investigation records.

The following is the Logs Insights query pattern used to review publication outcomes. Choose the authorized API log group in CloudWatch.

```sql
fields @timestamp, principalRef, event, action, outcome, alertId
| filter event in ["confidential_alert_published", "confidential_alert_publish_failed"]
| sort @timestamp desc
| limit 30
```

The notification audience must be authorized to see employee names and filenames. Lambda authorization must not be weakened to resolve a notification error.

## Lifecycle and cost decisions

- Keep Macie discovery deliberately scoped to approved objects. Broader or recurring discovery changes coverage, cost and review requirements.
- Preserve security evidence in private storage; establish retention based on business requirements. Review S3 version retention, CloudTrail logs, CloudWatch ingestion/storage, KMS key usage, Lambda rendering and SNS/SQS delivery costs.
- Treat the audit and discovery evidence repositories as separate dependencies. Review KMS key usage and evidence access before any removal.
- Use a measured rollback or migration plan for security changes; never delete or downgrade the existing DocFlow platform as part of unrelated Sentinel cleanup.
- For a larger deployment, design durable event delivery, retry monitoring, deduplication or rate control for page-based notifications and an approved recipient policy.

## When a notification is missing

1. Verify which document version and action the employee requested. Ordinary shared downloads do not produce a confidentiality alert.
2. Match the request to the API decision. A denied download and a successful metadata request can both warrant investigation.
3. Look for a publish success or failure using the query above. If publication failed, check the API role’s permission to publish to the intended topic.
4. If SNS accepted the message, check the subscription and recipient separately. A publish event alone cannot prove delivery.
5. Record the outcome without copying document contents, tokens or download links into a ticket.
