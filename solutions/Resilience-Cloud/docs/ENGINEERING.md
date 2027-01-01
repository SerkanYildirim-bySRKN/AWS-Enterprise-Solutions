# Engineering notes

[Case study](../README.md) · [Illustrated implementation](IMPLEMENTATION.md) · [Source inventory](../infrastructure/README.md)

## Recovery measurements

| Interval | Start | Stop | Observed |
|---|---|---|---|
| Regional copy | AWS Backup copy job creation | Job completion | 463 s |
| Regional restore | Restore job creation | Job completion | 255.531 s |
| Document detection | Step Functions execution start | Detection execution stop | 1.450 s |
| Document recovery | Recorded approval | Retrieved bytes validated | 2.230 s |
| Document incident | S3 deletion event | Retrieved bytes validated | 1,881 s |
| EC2 response | Recorded approval | Replacement, peer, quarantine and snapshot verified | 97 s |
| EC2 incident | DNS activity | Same capacity check | 29,661 s |

I used the registry timestamps to separate human review from automation. The EC2 measurement starts at the triggering activity even though the original workflow field is named `observedFindingToCapacityRecoverySeconds`. The finding was created later. These measurements describe one exercise. The later ticket transaction has its own recording.

### Reading the alarm

The load balancer reported a minimum of one healthy target in two successive one-minute periods. The alarm reached Operations after the response workflow had confirmed two healthy targets. The notification evaluated those earlier samples. I used the [target group](IMPLEMENTATION.md#verify-target-registration) to check recovery and the [alarm](IMPLEMENTATION.md#understand-the-alarm) to investigate reduced redundancy. The samples do not establish continuous availability.

## Recovery boundaries

### Document

The [simulation function](../application/document-response/simulator.py) checks both recovery points and the approved document baseline. The test object lives in a dedicated bucket. Its version history provides the fast local path. A separate backup vault and restore bucket provide the independent regional path.

The [document responder](../application/document-response/response.py) checks the incident and execution, preserves unrelated policy statements and verifies the restriction against the simulation principal. An unexpected latest marker or a checksum mismatch blocks a successful recovery result. The approved SHA-256 value is `8761d5c7bd69d38691faf0f90bcd098d76f4906c2472de27614d5a231b592252`.

### Compute

EventBridge can start detection. A separately authorized operator starts the response. The approval input confirms intent while IAM controls who has permission to start the workflow. The response checks the target, peer, network interface, volume and fleet before changing them.

Detachment preserves the instance. The quarantine check reads back the attached security group. Additional response work in a production environment would include investigation of active sessions and instance credentials. The snapshot covers the disk. The GuardDuty malware scan finished before approval and reported no detected threats.

### Delivery and evidence

The EventBridge dead-letter queue covers delivery to the target. Workflow task failures require separate monitoring. DynamoDB holds conditional incident transitions. The evidence bucket holds five records for the document and seven for EC2. The [document](IMPLEMENTATION.md#retain-the-incident-history) and [EC2](IMPLEMENTATION.md#inspect-the-evidence-trail) captures show the inventories. Raw incident payloads stay private.

The document registry links to the existing CloudOps request. The later Critical ticket was a separate application check. Recovering an object and closing a support ticket are independent events.

## Local validation

From the solution directory, run the test suites with Python 3 and PyYAML. Both suites use local AWS substitutes. The replay test uses Node.js 18 or newer and a small DOM fixture.

```powershell
python -m pip install -r application/requirements.txt
python application/document-response/test_response.py
python application/ec2-response/test_handler.py
node tests/replay.cjs
```

The document tests cover duplicate delivery, incorrect approval, unexpected markers, integrity failures and the template. The EC2 suite checks event scope, preflight, execution identity and replacement checks. Live queue delivery failures and automatic regional application failover were outside the exercises.

[Read document tests](../application/document-response/test_response.py) · [Read EC2 tests](../application/ec2-response/test_handler.py) · [Read replay tests](../tests/replay.cjs)

## Operating sequence

1. Review the baseline versions, two recovery points, target health, network groups, encrypted volume and team subscriptions.
2. Review the event and registry record together. Check the scope before approving a separate response execution.
3. If validation fails, preserve the execution history and investigate the mismatch before retrying. Check the active execution and the existing marker or detached instance first.
4. Compare the recovered bytes or serving targets with their expected values. Confirm the transaction independently.
5. Retain the records required by the investigation. Review detached instances, snapshots, retained tables, versioned objects and backup recovery points separately during cleanup.

The original AWS deployment was subsequently torn down. The replay uses the captured evidence and makes no AWS requests.
