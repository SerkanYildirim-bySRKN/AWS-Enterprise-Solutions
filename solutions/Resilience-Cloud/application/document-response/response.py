"""Isolated incident detection, approval, containment, and version recovery."""
import base64, hashlib, json, os, re
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")
sns = boto3.client("sns")
table = boto3.resource("dynamodb").Table(os.environ["INCIDENT_TABLE"])
DRILL = os.environ["DRILL_BUCKET"]
EVIDENCE = os.environ["EVIDENCE_BUCKET"]
KEY = os.environ["OBJECT_KEY"]
KNOWN = os.environ["BASELINE_VERSION"]
SHA = os.environ["BASELINE_SHA256"]
BASE_TIME = os.environ["BASELINE_MODIFIED"]
SIZE = int(os.environ["BASELINE_SIZE"])
TICKET = os.environ["TICKET_ID"]
PRIORITY = os.environ["REPORTED_PRIORITY"]
if PRIORITY not in ("Low", "Medium", "High", "Critical"):
    raise ValueError("Unsupported reported priority")
ACCOUNT = os.environ["ACCOUNT_ID"]
REGION = os.environ["AWS_REGION"]
SIM = os.environ["SIMULATOR_ROLE_ARN"]
OBJECT_ARN = os.environ["OBJECT_ARN"]
TOPICS = {"Operations": os.environ["OPERATIONS_TOPIC"], "Security": os.environ["SECURITY_TOPIC"]}
ID_PATTERN = re.compile(r"RES-[0-9A-F]{16}\Z")
DENY_SID = "ResilienceContainSimulationRole"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def dt(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Expected UTC-aware timestamp")
    return parsed


def seconds(later, earlier):
    return max(0, int((dt(later) - dt(earlier)).total_seconds()))


def incident_id(bucket, key, marker):
    return "RES-" + hashlib.sha256((bucket + "\0" + key + "\0" + marker).encode()).hexdigest()[:16].upper()


def evidence(iid, name, value, unique=True):
    key = "active-incidents/" + iid + "/" + name + ".json"
    args = dict(Bucket=EVIDENCE, Key=key, Body=json.dumps(value, default=str, sort_keys=True, indent=2).encode(),
                ContentType="application/json", ChecksumAlgorithm="SHA256")
    if unique:
        args["IfNoneMatch"] = "*"
    try:
        s3.put_object(**args)
    except ClientError as exc:
        if unique and exc.response["Error"]["Code"] in ("PreconditionFailed", "412"):
            return key
        raise
    return key


def get_record(iid):
    if not isinstance(iid, str) or not ID_PATTERN.fullmatch(iid):
        raise ValueError("Invalid incident ID")
    item = table.get_item(Key={"IncidentId": iid}, ConsistentRead=True).get("Item")
    if not item:
        raise ValueError("Incident not found")
    return item


def update(iid, values, expected=None, execution=None):
    keys = {f"#k{i}": k for i, k in enumerate(values)}
    vals = {f":v{i}": v for i, v in enumerate(values.values())}
    condition = "attribute_exists(IncidentId)"
    if expected is not None:
        keys["#s"] = "Status"
        vals[":expected"] = expected
        condition += " AND #s = :expected"
    if execution is not None:
        keys["#e"] = "ResponseExecutionArn"
        vals[":execution"] = execution
        condition += " AND #e = :execution"
    return table.update_item(Key={"IncidentId": iid},
        UpdateExpression="SET " + ", ".join(f"{k} = :v{i}" for i, k in enumerate(list(keys)[:len(values)])),
        ConditionExpression=condition, ExpressionAttributeNames=keys, ExpressionAttributeValues=vals)


def register(event):
    detail = event.get("detail") or {}
    obj = detail.get("object") or {}
    bucket = (detail.get("bucket") or {}).get("name")
    marker = obj.get("version-id")
    if not (event.get("source") == "aws.s3" and event.get("detail-type") == "Object Deleted"
            and event.get("account") == ACCOUNT and event.get("region") == REGION
            and bucket == DRILL and obj.get("key") == KEY
            and detail.get("deletion-type") == "Delete Marker Created"
            and detail.get("reason") == "DeleteObject"
            and isinstance(marker, str) and 0 < len(marker) <= 1024):
        raise ValueError("Rejected event outside the recovery exercise scope")
    occurred = event.get("time")
    dt(occurred)
    iid = incident_id(bucket, KEY, marker)
    detected = now()
    baseline = {"VersionId": KNOWN, "ChecksumSHA256": SHA, "Size": SIZE, "LastModified": BASE_TIME}
    path = evidence(iid, "detection", {"event": event, "baseline": baseline, "ticketId": TICKET,
                                      "incidentId": iid, "reportedPriority": PRIORITY, "recordedAt": detected})
    item = {"IncidentId": iid, "Status": "DETECTED", "TicketId": TICKET, "Title": "Controlled document deletion",
            "ReportedPriority": PRIORITY, "Severity": "SIMULATION", "DocumentKey": KEY,
            "Bucket": DRILL, "DeleteMarkerVersionId": marker, "EventId": event.get("id", ""),
            "OccurredAt": occurred, "DetectedAt": detected, "BaselineVersion": KNOWN,
            "BaselineSha256": SHA, "BaselineSize": SIZE, "BaselineModified": BASE_TIME, "EvidenceKey": path}
    try:
        table.put_item(Item=item, ConditionExpression="attribute_not_exists(IncidentId)")
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return {"incidentId": iid, "duplicate": True}
        raise
    return {"incidentId": iid, "duplicate": False}


def notify(e):
    iid = e["incidentId"]
    item = get_record(iid)
    if item["Status"] == "AWAITING_APPROVAL":
        evidence(iid, "notification", {"incidentId": iid, "status": item["Status"], "operationsMessageId": item.get("OperationsMessageId"), "securityMessageId": item.get("SecurityMessageId"), "notifiedAt": item.get("NotifiedAt")})
        return {"incidentId": iid, "status": item["Status"]}
    if item["Status"] not in ("DETECTED", "NOTIFICATION_FAILED"):
        raise ValueError("Incident is not awaiting notifications")
    priority = item["ReportedPriority"].upper()
    msg = (
        "AITS Resilience Cloud - Controlled incident detected\n\n"
        f"Incident: {iid}\nCloudOps reference: {TICKET}\n"
        f"Affected document: {KEY}\nEvent time (UTC): {item['OccurredAt']}\n"
        f"Reported priority: {priority}\nClassification: Authorized synthetic exercise\n"
        "A versioned S3 document delete marker was detected. The original DocFlow document is untouched.\n"
        "Next action: Review preserved evidence, approve scoped containment and validate recovery.\n"
        "No automatic containment or restore has been performed."
    )
    try:
        for label, topic in TOPICS.items():
            field = label + "MessageId"
            if not item.get(field):
                result = sns.publish(TopicArn=topic, Subject=f"[AITS Resilience][{priority}] {iid} document deletion", Message=msg)
                update(iid, {field: result["MessageId"]})
        update(iid, {"Status": "AWAITING_APPROVAL", "NotifiedAt": now()})
    except Exception as exc:
        update(iid, {"Status": "NOTIFICATION_FAILED", "NotificationError": type(exc).__name__})
        raise
    rec = get_record(iid)
    evidence(iid, "notification", {"incidentId": iid, "status": rec["Status"],
             "operationsMessageId": rec.get("OperationsMessageId"), "securityMessageId": rec.get("SecurityMessageId"),
             "notifiedAt": rec.get("NotifiedAt")})
    return {"incidentId": iid, "status": "AWAITING_APPROVAL"}


def containment_statement():
    return {"Sid": DENY_SID, "Effect": "Deny", "Principal": "*",
            "Action": ["s3:DeleteObject", "s3:DeleteObjectVersion", "s3:PutObject"],
            "Resource": OBJECT_ARN, "Condition": {"ArnEquals": {"aws:PrincipalArn": SIM}}}


def contain(e):
    iid, execution = e["incidentId"], e["execution"]
    if e.get("approval") != "APPROVE_CONTAIN_AND_RESTORE":
        raise ValueError("Explicit operator approval is required")
    rec = get_record(iid)
    if rec.get("ResponseExecutionArn") == execution and rec["Status"] == "CONTAINED":
        return {"incidentId": iid, "status": "CONTAINED"}
    if rec["Status"] == "AWAITING_APPROVAL":
        update(iid, {"Status": "CONTAINING", "ApprovalReceivedAt": now(),
                     "ResponseExecutionArn": execution}, expected="AWAITING_APPROVAL")
    elif rec.get("ResponseExecutionArn") != execution or rec["Status"] != "CONTAINING":
        raise ValueError("Incident not available for this response execution")
    current = json.loads(s3.get_bucket_policy(Bucket=DRILL)["Policy"])
    statements = current.get("Statement")
    if not isinstance(statements, list) or not any(x.get("Sid") == "DenyInsecureTransport" for x in statements):
        raise RuntimeError("Unexpected drill bucket policy; refusing to modify")
    deny = containment_statement()
    matching = [x for x in statements if x.get("Sid") == DENY_SID]
    if matching and matching != [deny]:
        raise RuntimeError("Existing containment statement differs; review required")
    if not matching:
        # Keep every pre-existing statement. This intentionally changes only
        # the Resilience drill bucket's runtime policy after operator approval.
        statements.append(deny)
        s3.put_bucket_policy(Bucket=DRILL, Policy=json.dumps(current))
    confirm = json.loads(s3.get_bucket_policy(Bucket=DRILL)["Policy"])
    # AWS may normalize single-element arrays; our deny uses three actions.
    matching = [x for x in confirm["Statement"] if x.get("Sid") == DENY_SID]
    if not matching or matching[0].get("Condition") != deny["Condition"] or matching[0].get("Effect") != "Deny":
        raise RuntimeError("Containment policy not confirmed")
    stamp = now()
    evidence(iid, "containment", {"incidentId": iid, "execution": execution,
                                  "approvedAt": get_record(iid)["ApprovalReceivedAt"],
                                  "appliedAt": stamp, "statement": deny})
    update(iid, {"Status": "CONTAINED", "ContainedAt": stamp}, expected="CONTAINING", execution=execution)
    return {"incidentId": iid, "status": "CONTAINED"}


def recover(e):
    iid, execution = e["incidentId"], e["execution"]
    rec = get_record(iid)
    if rec.get("ResponseExecutionArn") == execution and rec["Status"] == "RESTORED":
        evidence(iid, "restore", {"incidentId": iid, "restoredVersion": rec["RestoredVersion"], "baselineVersion": KNOWN,
                                 "restoredAt": rec["RestoredAt"], "method": "Copy known-good S3 version to current version"})
        return {"incidentId": iid, "status": "RESTORED", "version": rec["RestoredVersion"]}
    if e.get("denied") is not True or rec.get("ResponseExecutionArn") != execution or rec["Status"] not in ("CONTAINED", "RECOVERING"):
        raise ValueError("Verified containment and approval required")
    if rec["Status"] == "CONTAINED":
        update(iid, {"Status": "RECOVERING", "ContainmentVerifiedAt": now()}, expected="CONTAINED", execution=execution)
    # Verify the approved known-good version is intact before any restore.
    original = s3.head_object(Bucket=DRILL, Key=KEY, VersionId=KNOWN, ChecksumMode="ENABLED")
    if original.get("ChecksumSHA256") != SHA or original["ContentLength"] != SIZE:
        raise RuntimeError("Known-good version does not match approved baseline")
    # A previous retry may have completed the copy; reuse only an exact match.
    # List only the exercise key's versions; do not interpret an access denial
    # from HeadObject as absence of data.
    listing = s3.list_object_versions(Bucket=DRILL, Prefix=KEY, MaxKeys=20)
    current = [v for v in listing.get("Versions", []) if v["Key"] == KEY and v["IsLatest"]]
    markers = [v for v in listing.get("DeleteMarkers", []) if v["Key"] == KEY and v["IsLatest"]]
    if len(current) == 1 and not markers:
        head = s3.head_object(Bucket=DRILL, Key=KEY, ChecksumMode="ENABLED")
        if head.get("ChecksumSHA256") != SHA or head["ContentLength"] != SIZE or head["VersionId"] != current[0]["VersionId"]:
            raise RuntimeError("Unexpected current object; refusing to overwrite")
        version = head["VersionId"]
    elif not current and len(markers) == 1 and markers[0]["VersionId"] == rec["DeleteMarkerVersionId"]:
        result = s3.copy_object(Bucket=DRILL, Key=KEY,
            CopySource={"Bucket": DRILL, "Key": KEY, "VersionId": KNOWN},
            MetadataDirective="COPY", ChecksumAlgorithm="SHA256")
        version = result["VersionId"]
    else:
        raise RuntimeError("Expected incident delete marker is not current; review required")
    stamp = now()
    update(iid, {"Status": "RESTORED", "RestoredVersion": version, "RestoredAt": stamp},
           expected="RECOVERING", execution=execution)
    evidence(iid, "restore", {"incidentId": iid, "restoredVersion": version, "baselineVersion": KNOWN,
                             "restoredAt": stamp, "method": "Copy known-good S3 version to current version"})
    return {"incidentId": iid, "status": "RESTORED", "version": version}


def validate(e):
    iid, execution = e["incidentId"], e["execution"]
    rec = get_record(iid)
    if rec.get("ResponseExecutionArn") == execution and rec["Status"] == "LOCAL_RECOVERED":
        return {"incidentId": iid, "status": "LOCAL_RECOVERED", "integrityVerified": True, "observedLocalRecoverySeconds": int(rec["ObservedLocalRecoverySeconds"])}
    if rec["Status"] != "RESTORED" or rec.get("ResponseExecutionArn") != execution:
        raise ValueError("No approved local restoration to validate")
    result = s3.get_object(Bucket=DRILL, Key=KEY, ChecksumMode="ENABLED")
    body = result["Body"].read(SIZE + 1)
    observed = base64.b64encode(hashlib.sha256(body).digest()).decode()
    valid = (observed == SHA and len(body) == SIZE and result.get("VersionId") == rec["RestoredVersion"])
    stamp = now()
    summary = {"incidentId": iid, "ticketId": TICKET, "status": "LOCAL_RECOVERED" if valid else "VALIDATION_FAILED",
               "occurredAt": rec["OccurredAt"], "validatedAt": stamp, "restoredVersion": rec["RestoredVersion"],
               "expectedSha256": SHA, "observedSha256": observed, "expectedSize": SIZE, "observedSize": len(body),
               "integrityVerified": valid, "observedLocalRecoverySeconds": seconds(stamp, rec["OccurredAt"]),
               "recoveredPointAgeSeconds": seconds(rec["OccurredAt"], BASE_TIME),
               "recoveryPointInterpretation": "Age of recovered version at the simulated incident; not a proof of production RPO."}
    path = evidence(iid, "local-validation", summary)
    update(iid, {"Status": summary["status"], "ValidatedAt": stamp,
                 "ObservedLocalRecoverySeconds": summary["observedLocalRecoverySeconds"],
                 "RecoveredPointAgeSeconds": summary["recoveredPointAgeSeconds"],
                 "IntegrityVerified": valid, "ValidationEvidence": path}, expected="RESTORED", execution=execution)
    if not valid:
        raise RuntimeError("Recovered document integrity verification failed")
    return summary


def failed(e):
    iid, execution = e.get("incidentId"), e.get("execution")
    try:
        rec = get_record(iid)
    except ValueError:
        return {"recorded": False}
    if rec.get("ResponseExecutionArn") != execution:
        return {"recorded": False}
    if rec["Status"] in ("LOCAL_RECOVERED", "VALIDATION_FAILED"):
        return {"recorded": False}
    stamp = now()
    reason = str((e.get("failure") or {}).get("Error", "ResponseFailed"))[:200]
    update(iid, {"Status": "RESPONSE_FAILED", "FailedAt": stamp, "FailureType": reason}, execution=execution)
    evidence(iid, "response-failure", {"incidentId": iid, "failedAt": stamp, "error": reason, "execution": execution})
    return {"recorded": True}


def handler(event, context):
    op = event.get("operation")
    if op == "register":
        return register(event["event"])
    fn = {"notify": notify, "contain": contain, "recover": recover, "validate": validate, "failed": failed}.get(op)
    if fn is None:
        raise ValueError("Unsupported operation")
    return fn(event)
