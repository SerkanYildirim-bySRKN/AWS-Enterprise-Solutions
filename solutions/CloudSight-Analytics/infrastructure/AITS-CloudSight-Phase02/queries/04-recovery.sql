SELECT dataset, source_status, integrity_verified, snapshot_state, quarantine_verified,
       approval_to_validation_ms, occurrence_to_validation_ms,
       reported_approval_seconds, reported_occurrence_seconds, count(*) AS incident_count
FROM aits_cloudsight_analytics.operations
WHERE batch_id = 'capture-v1' AND dataset IN ('document_recovery', 'ec2_recovery')
GROUP BY dataset, source_status, integrity_verified, snapshot_state, quarantine_verified,
         approval_to_validation_ms, occurrence_to_validation_ms,
         reported_approval_seconds, reported_occurrence_seconds
ORDER BY dataset;
