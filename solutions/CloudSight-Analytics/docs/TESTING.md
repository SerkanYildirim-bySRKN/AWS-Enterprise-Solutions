# Acceptance tests

[Overview](../README.md) · [Evidence](IMPLEMENTATION.md) · [Operations](OPERATIONS.md)

The [illustrated implementation](IMPLEMENTATION.md) groups the original evidence by topic.

| Test ID | Requirement or scenario | Expected result | Actual result | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| 01 | Capture the four source systems | Account for all nine datasets | 33 table records and 7 publications | 040–050 | Passed |
| 02 | Provision the batch stack | Reviewed additions reach completion | All 11 resources completed | 060–090 | Passed |
| 03 | Reconcile ingestion | Receipt and data match local reference | 40 accepted, zero rejected or duplicated | 100 | Passed |
| 04 | Verify Athena results | All five comparisons match | 5 matched, 76,120 bytes scanned | 110–120 | Passed |
| 05 | Inspect governance and recovery | Preserve the linked ticket status and both recovery intervals | One verified restore had an in-progress request at capture time | 140–190 | Passed |
| 06.01 | Check storage and controlled failures | Protect both buckets, isolate malformed rows and handle replay safely | Controls passed, one duplicate and one rejection. Replay matched. Conflicting IDs produced no outputs | 200 | Passed |
| 06.02 | Restrict an analyst to two designated objects | Two permitted reads, four denials and temporary role removal | Two reads allowed, four AccessDenied responses, six matching ETags and a deleted test stack | [380](../evidence/380-cloudsight-operator-preflight.webp) · [390](../evidence/390-cloudsight-reader-verified.webp) | Passed |
| 06.03 | Observe rejected records | Nonzero metric after the QA test | The operator found a positive RejectedRecords sum within 24 hours. The sample covers the full window | [380](../evidence/380-cloudsight-operator-preflight.webp) | Passed |
| 07.01 | Compare current and captured state | Preserve the original report and identify consumer dependencies | Recovery request already resolved in CloudOps. Existing notification mapping enabled | 210 | Passed |
| 07.02 | Preview the independent live stack | No source replacements or deletions | 11 additions | 220 | Passed |
| 07.03 | Initialize live storage | Current snapshot appears | Stack created, writer failed, no current object | 230–240 | Failed initially |
| 07.04 | Diagnose and contain the change | Identify the denied action and review all dependencies | KMS denial identified. First preview stopped. Second review verified the role reference | 240–260 | Passed |
| 07.05 | Restore writer access | Initialize without replacing code or changing role binding | Update complete, seed matched, later poll OK | 270–290 | Recovered |
| 07.06 | Check baseline | Dashboard matches stored snapshot | Five total, two in progress and three resolved | 280–290 | Passed |
| 07.07 | Resolve one in-progress ticket | Total stays at five, resolved increases by one | One in progress and four resolved | 310–320 | Passed |
| 07.08 | Verify the stream path | Source, current snapshot, history and widget agree | Revision 2 reported a stream trigger and matching data | 320 | Passed |
| 07.09 | Select reporting workgroup | Run in the dedicated workgroup | Switched from primary to the project workgroup | 330–340 | Passed |
| 07.10 | Query the two recorded revisions | Match the verifier timestamps and totals | One seed and one stream row, five tickets each | [350](../evidence/350-athena-ticket-snapshot-history.webp) | Passed |
| 07.11 | Create a new ticket | Open and total increase by one | Both screens showed 1 open, 1 in progress and 4 resolved after refresh | [360](RECORDING.md) | Passed |
| 07.12 | Confirm the third history row | Revision 3, six total, recovery resolved, stream source | Athena returned all three revisions. The stream row at 23:21:44.403 UTC matches the recording and both earlier rows are unchanged | [370](../evidence/370-athena-three-ticket-revisions.webp) | Passed |
| Cleanup | Verify resource removal | Both CloudSight stacks and owned resources removed, sources preserved | Temporary reader stack deleted. Operator reported teardown after validation. This record covers the earlier tests | [Sequence](CLEANUP.md) | Operator report |

## Offline regression checks

From the project’s `infrastructure` directory, run the following in a Bash shell with Python 3. The batch suite ran eight tests and the live suite ran 34. Another 15 simulated reader scenarios cover identity checks, data changes, denied reads and temporary stack cleanup. The capture and quality checks use local fixtures.

```bash
python3 -B cloudsight_capture.py --self-test
python3 -B cloudsight_controls.py
python3 -B check_reader_offline.py
python3 -B AITS-CloudSight-Phase02/tests.py
(cd AITS-CloudSight-Live-v1.1.1 && python3 -B -m unittest discover -p 'tests*.py')
```

## Portfolio interactions

From the solution root, run `node tests/portal.cjs` with Node.js 18 or later. The test loads each published script with a small DOM fixture and checks five architecture views, 40 component details, seven dashboard sections, five SQL replays and eight steps in the ticket journey.

The fixture checks state changes and local references. It cannot verify browser layout or video playback. The original screenshots show the interfaces used during AWS validation. The current portfolio renders those recorded results locally.
