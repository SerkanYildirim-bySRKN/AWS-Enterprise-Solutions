# Architecture and design decisions

[Overview](../README.md) · [Architecture](ARCHITECTURE.md) · [Tests](TESTING.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

## Why the system has two paths

A service desk lead needs a current queue. An incident reviewer needs the figures as they were at a particular review. Replacing the report each time a request changes would erase the difference between a restored file and the later closure of its ticket.

![Overview of the two reporting paths](../architecture/overview.png)

| Source | Records in the original batch | Interpretation |
| --- | ---: | --- |
| CloudOps Enterprise | 5 tickets and 4 notification ledger entries | Ticket status is known. All four delivery states were unknown. |
| DocFlow Enterprise | 15 submissions, 2 policy rows, 2 classifications and 7 alert events | Match document versions before joining policy and classification. A publication counts as an event. |
| Sentinel Cloud Security | 3 records | Separate the two AWS findings from the unverified rejected event. |
| Resilience Cloud | 2 recoveries | Only the document record had a verified ticket link. |

## Reproducible batch reporting

![Batch validation and reporting](../architecture/capture.png)

The [collector](../infrastructure/cloudsight_capture.py) reads source tables sequentially and restricts log events to the configured interval. It assigns aliases within the batch. The [processor](../infrastructure/AITS-CloudSight-Phase02/src/processor.py) validates up to 1 MiB and 1,000 records, separates malformed lines and stops on conflicting identifiers. It publishes the receipt last. On retry it compares existing bytes before accepting a previously written result.

The external Glue table maps an injected batch identifier to the curated prefix. All five SQL statements supply a literal batch value. A separate S3 bucket stores query results. The operator compares complete grouped results with SQLite and exports [the verified aggregate](../results/CloudSight-aggregates.json).

## Ticket changes

![Ticket reporting and history](../architecture/tickets.png)

CloudOps owns the ticket stream. The reporting stack adds an independent Lambda mapping and keeps the pre-existing notification mapping. The writer samples the ticket statuses and recovery link twice. If the reads differ, it retries. If aggregate fields are unchanged, the revision stays the same.

The latest object and history file use separate conditional S3 writes. A retried execution checks and, if necessary, repairs the existing revision’s history object. This is why the tests checked both the CloudWatch view and the [Athena history](../README.md#follow-a-ticket). The Glue table lives in the analytics database and points to history only.

## Alternatives and limits

| Choice | Reason | Cost or limitation |
| --- | --- | --- |
| Read bounded source snapshots | Preserve the reviewed population and avoid continuous ingestion across four systems | Sequential reads have different observation times. A new batch needs fresh validation. |
| Recalculate totals on a stream signal | Duplicate deliveries do not increment a counter twice | Two reads of each source per sample. The implementation handles at most 100 tickets and one document incident. |
| Publish only when the aggregate changes | Keep a small, queryable history | Changes can coalesce. Two edits that offset each other can leave no new revision. Changes to the recovery registry alone do not trigger the writer. |
| Read current state from S3 | A widget refresh requires no Athena query | A stale dashboard can reflect a delayed writer or an old browser view. Compare the source and stored revision first. |
| Reuse the Glue database | Both SQL tables share the reporting workgroup | The live stack must be removed before the reporting database. |

The mapping uses a one-second batching window, a batch size of 100 and five retry attempts. The template has no failure destination. Before increasing traffic, measure source read load and iterator age, add failure capture and decide whether the service requires a complete per-ticket event log.

[Writer permission repair](SECURITY.md) · [Deployment sequence](DEPLOYMENT.md) · [Explore the diagrams](https://aws.bysrkn.com/solutions/CloudSight-Analytics/architecture/)
