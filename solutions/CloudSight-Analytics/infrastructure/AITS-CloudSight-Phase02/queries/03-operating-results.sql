-- Read each source at its own grain. No cross-source grand total or delivery rate.
SELECT dataset, source_status, outcome, publication, event_action, provenance,
       classification, policy_scope, protected_view, count(*) AS row_count
FROM aits_cloudsight_analytics.operations
WHERE batch_id = 'capture-v1'
GROUP BY dataset, source_status, outcome, publication, event_action, provenance,
         classification, policy_scope, protected_view
ORDER BY dataset, source_status, outcome, publication, event_action, provenance;
