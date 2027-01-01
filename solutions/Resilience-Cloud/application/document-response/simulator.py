"""Dedicated simulation role: delete one isolated object, never an original DocFlow object."""
import os, re
from datetime import datetime
import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")
table = boto3.resource("dynamodb").Table(os.environ["INCIDENT_TABLE"])
DRILL = os.environ["DRILL_BUCKET"]
KEY = os.environ["OBJECT_KEY"]
BASELINE = os.environ["BASELINE_VERSION"]
SHA = os.environ["BASELINE_SHA256"]
BASE_TIME = datetime.fromisoformat(os.environ["BASELINE_MODIFIED"].replace("Z", "+00:00"))
DRILL_ARN = os.environ["DRILL_ARN"]
ACCOUNT = os.environ["ACCOUNT_ID"]
PARTITION = os.environ["PARTITION"]
PRIMARY_VAULT = os.environ["PRIMARY_VAULT"]
RECOVERY_VAULT = os.environ["RECOVERY_VAULT"]

def check_point(arn, region, vault):
    prefix = f"arn:{PARTITION}:backup:{region}:{ACCOUNT}:recovery-point:"
    if not isinstance(arn, str) or not arn.startswith(prefix):
        raise ValueError("Invalid recovery point ARN for region")
    backup = boto3.client("backup", region_name=region)
    rec = backup.describe_recovery_point(BackupVaultName=vault, RecoveryPointArn=arn)
    if rec.get("Status") != "COMPLETED" or rec.get("ResourceType") != "S3" or rec.get("ResourceArn") != DRILL_ARN:
        raise ValueError("Recovery point is not a completed backup of the approved drill bucket")
    created = rec.get("CreationDate")
    if not isinstance(created, datetime) or created.tzinfo is None or created < BASE_TIME:
        raise ValueError("Recovery point must have been created after the document baseline")
    return True

def handler(event, context):
    op = event.get("operation")
    if op == "delete":
        if event.get("confirmation") != "DELETE_ISOLATED_RECOVERY_COPY":
            raise ValueError("Explicit simulation confirmation required")
        check_point(event.get("primaryRecoveryPointArn"), "us-east-1", PRIMARY_VAULT)
        check_point(event.get("recoveryRecoveryPointArn"), "us-west-2", RECOVERY_VAULT)
        current = s3.head_object(Bucket=DRILL, Key=KEY, ChecksumMode="ENABLED")
        if current.get("VersionId") != BASELINE or current.get("ChecksumSHA256") != SHA:
            raise ValueError("Current document does not match the pre-incident baseline")
        # No version ID is supplied, so versioned S3 creates a delete marker.
        result = s3.delete_object(Bucket=DRILL, Key=KEY)
        if result.get("DeleteMarker") is not True or not result.get("VersionId"):
            raise RuntimeError("Expected versioned delete marker was not returned")
        return {"simulated": True, "key": KEY, "deleteMarkerVersionId": result["VersionId"]}
    if op == "verify":
        iid = event.get("incidentId")
        if not isinstance(iid, str) or not re.fullmatch(r"RES-[0-9A-F]{16}", iid):
            raise ValueError("Invalid incident ID")
        rec = table.get_item(Key={"IncidentId": iid}, ConsistentRead=True).get("Item", {})
        if rec.get("Status") != "CONTAINED" or rec.get("ResponseExecutionArn") != event.get("execution"):
            raise ValueError("Containment must be applied before verification")
        try:
            # Expected to fail. If unexpectedly allowed, this creates only
            # another marker in the isolated versioned bucket, never a version deletion.
            result = s3.delete_object(Bucket=DRILL, Key=KEY)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("AccessDenied", "403"):
                return {"denied": True, "code": "AccessDenied", "incidentId": iid}
            raise
        return {"denied": False, "incidentId": iid, "unexpectedMarker": result.get("VersionId")}
    raise ValueError("Unsupported simulation operation")
