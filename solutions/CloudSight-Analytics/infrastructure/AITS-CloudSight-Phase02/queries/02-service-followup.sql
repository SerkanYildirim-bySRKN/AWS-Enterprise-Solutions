-- Keep unmatched links visible. Join only within this batch.
WITH recovery AS (
    SELECT batch_id, ticket_ref, source_status, integrity_verified
    FROM aits_cloudsight_analytics.operations
    WHERE batch_id = 'capture-v1' AND dataset = 'document_recovery'
), service_requests AS (
    SELECT batch_id, ticket_ref, source_status
    FROM aits_cloudsight_analytics.operations
    WHERE batch_id = 'capture-v1' AND dataset = 'tickets'
)
SELECT r.source_status AS recovery_state, r.integrity_verified,
       coalesce(t.source_status, 'unmatched') AS ticket_state,
       count(*) AS incident_count
FROM recovery r
LEFT JOIN service_requests t
  ON r.batch_id = t.batch_id AND r.ticket_ref = t.ticket_ref
WHERE t.source_status IS NULL OR t.source_status <> 'resolved'
GROUP BY r.source_status, r.integrity_verified, coalesce(t.source_status, 'unmatched');
