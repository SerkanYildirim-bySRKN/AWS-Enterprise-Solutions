# A sixth request reaches CloudWatch

[Overview](../README.md) · [Test matrix](TESTING.md) · [Evidence](IMPLEMENTATION.md)

**360 · [Watch the recorded test](https://aws.bysrkn.com/solutions/CloudSight-Analytics/journey/#video)**
CloudOps Enterprise appears on the right and the AITS-CloudSight-Live custom widget appears on the left. The 27.1-second screen recording shows both applications side by side.

| Playback time | Observation |
| --- | --- |
| 00:00 | The widget shows revision 2 with five requests. Four are resolved, one is in progress and none are open. The operator has filled in a test request. |
| 00:06–00:07 | After the operator selects **Create ticket**, CloudOps shows six requests. One is open. The widget still shows revision 2. |
| 00:16–00:20 | After a widget refresh, CloudWatch asks for permission to run the custom widget. The operator selects **Allow once**. |
| 00:24–00:27 | Revision 3 is visible. Both sides show one open, one in progress and four resolved. The linked document recovery ticket remains resolved. |

The application shows a submission time of 23:21:40 UTC at whole-second precision. CloudWatch labels the last recorded change 23:21:44.403 UTC. The recording includes time spent waiting for a refresh and approving the widget. These observations do not measure exact stream processing latency or establish an automatic screen refresh interval.

## Athena confirms the third revision

The [first Athena result](../evidence/350-athena-ticket-snapshot-history.webp) ends at revision 2. The [second result](../evidence/370-athena-three-ticket-revisions.webp) preserves both previous rows and adds revision 3 with a stream trigger. Its timestamp, counts and resolved recovery link match the final CloudWatch view. Refreshing the widget displayed the change that the stream had recorded.
