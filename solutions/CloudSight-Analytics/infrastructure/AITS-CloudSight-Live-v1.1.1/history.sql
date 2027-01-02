SELECT revision, observed_utc, open_count, in_progress_count, resolved_count,
       ticket_total, linked_state, refresh_source
FROM aits_cloudsight_analytics.ticket_snapshots
ORDER BY revision DESC
LIMIT 20
