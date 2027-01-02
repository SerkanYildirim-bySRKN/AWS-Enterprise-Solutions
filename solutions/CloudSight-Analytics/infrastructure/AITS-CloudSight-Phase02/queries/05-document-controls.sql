WITH docs AS (
  SELECT document_ref, outcome FROM aits_cloudsight_analytics.operations
  WHERE batch_id = 'capture-v1' AND dataset = 'documents'
), policies AS (
  SELECT document_ref, policy_scope, protected_view FROM aits_cloudsight_analytics.operations
  WHERE batch_id = 'capture-v1' AND dataset = 'policies' AND verified = TRUE
), classifications AS (
  SELECT document_ref, classification FROM aits_cloudsight_analytics.operations
  WHERE batch_id = 'capture-v1' AND dataset = 'classifications' AND verified = TRUE
)
SELECT d.outcome, c.classification, p.policy_scope, p.protected_view, count(*) AS document_count
FROM docs d
LEFT JOIN classifications c ON d.document_ref = c.document_ref
LEFT JOIN policies p ON d.document_ref = p.document_ref
GROUP BY d.outcome, c.classification, p.policy_scope, p.protected_view;
