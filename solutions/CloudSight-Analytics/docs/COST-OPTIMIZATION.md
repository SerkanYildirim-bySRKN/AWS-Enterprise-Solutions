# Cost controls and retention

[Overview](../README.md) · [Architecture](ARCHITECTURE.md) · [Tests](TESTING.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

## Measured use

The original capture reported 32 read units for eight table reads. Five Athena SELECT statements scanned 76,120 bytes in total. Two later history queries displayed 0.35 KB and 0.53 KB. These are query statistics. Billing depends on service pricing and metering, including rounding and minimums. No charge or credit balance is inferred from the screenshots.

| Driver | Implemented control | Operator check |
| --- | --- | --- |
| Athena | Workgroup requires a separate result location and a 10,000,000-byte scan cutoff for each query | Watch frequency and total bytes. A per-query setting cannot cap the monthly bill. |
| S3 | Results have a seven-day lifecycle rule and incomplete uploads under its scope have a one-day abort rule | The data and snapshot buckets retain their contents until deliberately cleared. Review QA inputs and history growth. |
| Lambda and data reads | Projected attributes, bounded source reads and conditional writes | A refresh still reads both sources twice. Watch invocation count, duration, retries and source consumption. |
| CloudWatch | Seven-day log retention on all three function log groups | Review dashboard use, custom metrics, log volume and widget invocation frequency. |
| Glue and KMS | Two external tables use one catalog database. The live writer uses the existing CloudOps ticket key. | Check catalog and key usage separately from the four source applications. |

Use Billing and Cost Management to review the time window by service and Region. Compare costs before and after approved removal once usage has posted. Keep the existing source platforms separate when attributing costs.

[Athena pricing](https://aws.amazon.com/athena/pricing/) · [S3 pricing](https://aws.amazon.com/s3/pricing/) · [Lambda pricing](https://aws.amazon.com/lambda/pricing/) · [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/) · [Teardown order](CLEANUP.md)
