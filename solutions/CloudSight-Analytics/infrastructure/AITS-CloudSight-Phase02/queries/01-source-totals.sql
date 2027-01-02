-- Future Athena check after receipt verification. Compare these nine groups to Figure 040.
SELECT dataset, count(*) AS row_count
FROM aits_cloudsight_analytics.operations
WHERE batch_id = 'capture-v1'
GROUP BY dataset
ORDER BY dataset;
