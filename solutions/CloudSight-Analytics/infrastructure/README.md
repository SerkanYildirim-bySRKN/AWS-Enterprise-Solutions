# CloudSight implementation

[Overview](../README.md) · [Runbook](../docs/DEPLOYMENT.md) · [Test matrix](../docs/TESTING.md)

| Layer | Source and configuration |
| --- | --- |
| Source capture | [Collector](cloudsight_capture.py) |
| Batch stack | [CloudFormation](AITS-CloudSight-Phase02/cloudsight.yaml) · [Template source](AITS-CloudSight-Phase02/src/stack.base.yaml) · [Processor](AITS-CloudSight-Phase02/src/processor.py) · [Builder](AITS-CloudSight-Phase02/build.py) |
| Ingestion and analysis | [Ingestion](cloudsight_ingest.py) · [Athena runner](cloudsight_athena.py) · [SQL statements](#sql-statements) |
| Controls | [Processor QA](cloudsight_controls.py) · [Access test](cloudsight_access.py) · [Reader simulations](check_reader_offline.py) |
| Live stack | [CloudFormation](AITS-CloudSight-Live-v1.1.1/cloudsight-live.json) · [Builder](AITS-CloudSight-Live-v1.1.1/build.py) · [Writer](AITS-CloudSight-Live-v1.1.1/writer.py) · [Widget](AITS-CloudSight-Live-v1.1.1/widget.py) · [History SQL](AITS-CloudSight-Live-v1.1.1/history.sql) |
| Incident review | [KMS investigation and resolution](AITS-CloudSight-Live-v1.1.1/README.md) |

The builders embed the Python source into the CloudFormation templates. Run `python3 -B build.py` inside the corresponding stack directory to regenerate a template in a working copy. The original validators intentionally check hashes and recorded data. Customization requires independent review of the expected values.

## SQL statements

- [Source totals](AITS-CloudSight-Phase02/queries/01-source-totals.sql)
- [Service followup](AITS-CloudSight-Phase02/queries/02-service-followup.sql)
- [Operating results](AITS-CloudSight-Phase02/queries/03-operating-results.sql)
- [Recovery](AITS-CloudSight-Phase02/queries/04-recovery.sql)
- [Document controls](AITS-CloudSight-Phase02/queries/05-document-controls.sql)

[Explore SQL and results](https://aws.bysrkn.com/solutions/CloudSight-Analytics/dashboard/#sql) · [Follow a ticket](https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/) · [Architecture](https://aws.bysrkn.com/solutions/CloudSight-Analytics/architecture/)

Run the portfolio interaction checks from the solution directory with `node tests/portal.cjs`. The tests use Node built-ins and local files.
