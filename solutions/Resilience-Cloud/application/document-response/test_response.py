"""Offline behavior tests with in-memory AWS API substitutes, no AWS calls."""
import os, sys, types, hashlib, base64, io, json, copy, unittest
from pathlib import Path
from datetime import datetime, timezone
import yaml

BODY=b"AITS synthetic recovery exercise"
SHA=base64.b64encode(hashlib.sha256(BODY).digest()).decode()
KEY="documents/aits-public-service-overview.pdf"
A="123456789012"
DRILL="aits-resilience-drill-"+A+"-us-east-1"
ARN="arn:aws:s3:::"+DRILL
PRIMARY=f"arn:aws:backup:us-east-1:{A}:recovery-point:test-primary"
WEST=f"arn:aws:backup:us-west-2:{A}:recovery-point:test-west"
os.environ.update(INCIDENT_TABLE="test",DRILL_BUCKET=DRILL,EVIDENCE_BUCKET="evidence",OBJECT_KEY=KEY,
 BASELINE_VERSION="baseline",BASELINE_SHA256=SHA,BASELINE_MODIFIED="2026-12-27T03:43:22+00:00",
 BASELINE_SIZE=str(len(BODY)),TICKET_ID="AITS-000000000001",REPORTED_PRIORITY="Critical",ACCOUNT_ID=A,AWS_REGION="us-east-1",
 SIMULATOR_ROLE_ARN=f"arn:aws:iam::{A}:role/simulator",OBJECT_ARN=ARN+"/"+KEY,
 OPERATIONS_TOPIC="operations",SECURITY_TOPIC="security",DRILL_ARN=ARN,PARTITION="aws",
 PRIMARY_VAULT="aits-resilience-primary",RECOVERY_VAULT="aits-resilience-recovery")
class ClientError(Exception):
    def __init__(self,code): self.response={"Error":{"Code":code}};super().__init__(code)
class S3:
    def reset(self):
        self.current="baseline";self.body=BODY;self.marker=None;self.evidence={};self.policy={"Version":"2012-10-17","Statement":[{"Sid":"DenyInsecureTransport","Effect":"Deny"}]};self.deletes=0
    def head_object(self,**kw):
        v=kw.get("VersionId",self.current)
        if not v:raise ClientError("403")
        data=BODY if v=="baseline" else self.body
        return {"VersionId":v,"ContentLength":len(data),"ChecksumSHA256":base64.b64encode(hashlib.sha256(data).digest()).decode()}
    def delete_object(self,**kw):
        if any(s["Sid"]=="ResilienceContainSimulationRole" for s in self.policy["Statement"]):raise ClientError("AccessDenied")
        self.deletes+=1;self.current=None;self.marker="marker-"+str(self.deletes)
        return {"DeleteMarker":True,"VersionId":self.marker}
    def put_object(self,**kw):
        k=kw["Key"]
        if k in self.evidence and kw.get("IfNoneMatch"):raise ClientError("PreconditionFailed")
        self.evidence[k]=json.loads(kw["Body"])
    def get_bucket_policy(self,**kw):return {"Policy":json.dumps(self.policy)}
    def put_bucket_policy(self,**kw):self.policy=json.loads(kw["Policy"])
    def list_object_versions(self,**kw):
        assert kw["Prefix"]==KEY
        return {"Versions":[{"Key":KEY,"IsLatest":bool(self.current),"VersionId":self.current or "baseline"}],
                "DeleteMarkers":[{"Key":KEY,"IsLatest":not self.current,"VersionId":self.marker}] if self.marker else []}
    def copy_object(self,**kw):
        assert kw["CopySource"]["VersionId"]=="baseline"
        self.current="restored";self.body=BODY
        return {"VersionId":self.current}
    def get_object(self,**kw):return {"Body":io.BytesIO(self.body),"VersionId":self.current}
class Table:
    def reset(self):self.items={}
    def get_item(self,**kw):return {"Item":copy.deepcopy(self.items.get(kw["Key"]["IncidentId"]))}
    def put_item(self,**kw):
        i=kw["Item"]["IncidentId"]
        if i in self.items:raise ClientError("ConditionalCheckFailedException")
        self.items[i]=copy.deepcopy(kw["Item"])
    def update_item(self,**kw):
        rec=self.items[kw["Key"]["IncidentId"]];names=kw["ExpressionAttributeNames"];vals=kw["ExpressionAttributeValues"]
        for expected,field in [(":expected","Status"),(":execution","ResponseExecutionArn")]:
            if expected in vals and rec.get(field)!=vals[expected]:raise ClientError("ConditionalCheckFailedException")
        for expr in kw["UpdateExpression"][4:].split(", "):
            left,right=expr.split(" = ");rec[names[left]]=vals[right]
class SNS:
    def reset(self):self.messages=[]
    def publish(self,**kw):self.messages.append(kw);return {"MessageId":str(len(self.messages))}
class Backup:
    def __init__(self,region):self.region=region
    def describe_recovery_point(self,**kw):
        return {"Status":backup_states[self.region],"ResourceType":"S3","ResourceArn":ARN,"CreationDate":datetime.fromisoformat("2026-12-27T03:50:00+00:00")}
s3=S3();table=Table();sns=SNS();backup_states={}
s3.reset();table.reset();sns.reset()
boto=types.ModuleType("boto3")
boto.client=lambda service,**kw: {"s3":s3,"sns":sns,"backup":Backup(kw.get("region_name"))}[service]
boto.resource=lambda service:types.SimpleNamespace(Table=lambda n:table)
exceptions=types.ModuleType("botocore.exceptions");exceptions.ClientError=ClientError
sys.modules.update({"boto3":boto,"botocore":types.ModuleType("botocore"),"botocore.exceptions":exceptions})
import response, simulator
def event(marker="marker-1"):
    return {"id":"event-example","source":"aws.s3","detail-type":"Object Deleted","account":A,"region":"us-east-1",
            "time":"2026-12-27T04:00:00Z","detail":{"bucket":{"name":DRILL},"object":{"key":KEY,"version-id":marker},
            "reason":"DeleteObject","deletion-type":"Delete Marker Created"}}
def delete():
    return simulator.handler({"operation":"delete","confirmation":"DELETE_ISOLATED_RECOVERY_COPY",
             "primaryRecoveryPointArn":PRIMARY,"recoveryRecoveryPointArn":WEST},None)
class Tests(unittest.TestCase):
    def setUp(self):
        s3.reset();table.reset();sns.reset()
        backup_states.update({"us-east-1":"COMPLETED","us-west-2":"COMPLETED"})
    def ready(self):
        delete();iid=response.register(event())["incidentId"];response.notify({"incidentId":iid})
        return iid,{"incidentId":iid,"execution":"approved-execution","approval":"APPROVE_CONTAIN_AND_RESTORE"}
    def test_backup_safety_gate(self):
        backup_states["us-west-2"]="CREATING"
        with self.assertRaises(ValueError):delete()
        self.assertEqual(s3.deletes,0)
        backup_states["us-west-2"]="COMPLETED";self.assertTrue(delete()["simulated"])
        self.assertEqual(s3.deletes,1)
    def test_filter_and_duplicate(self):
        invalid=event();invalid["detail"]["object"]["key"]="other"
        with self.assertRaises(ValueError):response.register(invalid)
        first=response.register(event());second=response.register(event())
        self.assertEqual(first["incidentId"],second["incidentId"]);self.assertTrue(second["duplicate"])
        self.assertEqual(len(s3.evidence),1)
    def test_delivery(self):
        iid,_=self.ready();self.assertEqual(len(sns.messages),2)
        self.assertEqual(response.get_record(iid)["Status"],"AWAITING_APPROVAL")
        response.notify({"incidentId":iid});self.assertEqual(len(sns.messages),2)
    def test_reported_priority(self):
        iid,_=self.ready()
        self.assertEqual(response.get_record(iid)["ReportedPriority"],"Critical")
        detection=s3.evidence["active-incidents/"+iid+"/detection.json"]
        self.assertEqual(detection["reportedPriority"],"Critical")
        self.assertEqual(detection["ticketId"],"AITS-000000000001")
        self.assertEqual(response.get_record(iid)["Severity"],"SIMULATION")
        for message in sns.messages:
            self.assertIn("[CRITICAL]",message["Subject"])
            self.assertIn("Reported priority: CRITICAL",message["Message"])
            self.assertIn("AITS-000000000001",message["Message"])
    def test_approval_and_full_recovery(self):
        iid,e=self.ready()
        with self.assertRaises(ValueError):response.contain({**e,"approval":"no"})
        self.assertEqual(len(s3.policy["Statement"]),1)
        response.contain(e)
        self.assertEqual(s3.policy["Statement"][0]["Sid"],"DenyInsecureTransport")
        self.assertEqual(s3.policy["Statement"][1]["Resource"],ARN+"/"+KEY)
        with self.assertRaises(ValueError):response.recover({**e,"denied":False})
        check=simulator.handler({**e,"operation":"verify"},None);self.assertTrue(check["denied"])
        self.assertEqual(s3.deletes,1)
        response.recover({**e,"denied":True});final=response.validate(e)
        self.assertTrue(final["integrityVerified"]);self.assertEqual(response.get_record(iid)["Status"],"LOCAL_RECOVERED")
        self.assertEqual(s3.current,"restored")
        self.assertEqual(len(s3.evidence),5)
    def test_unexpected_marker_refused(self):
        iid,e=self.ready();response.contain(e);s3.marker="unrelated"
        with self.assertRaises(RuntimeError):response.recover({**e,"denied":True})
        self.assertIsNone(s3.current)
    def test_tampered_restore(self):
        iid,e=self.ready();response.contain(e);response.recover({**e,"denied":True});s3.body=b"changed"
        with self.assertRaises(RuntimeError):response.validate(e)
        self.assertEqual(response.get_record(iid)["Status"],"VALIDATION_FAILED")
    def test_wrong_execution_rejected(self):
        iid,e=self.ready();response.contain(e)
        with self.assertRaises(ValueError):simulator.handler({**e,"operation":"verify","execution":"unknown"},None)
        with self.assertRaises(ValueError):response.recover({**e,"execution":"unknown","denied":True})
    def test_template(self):
        import build_template
        root=Path(__file__).parent
        template=root/"AITS-Resilience-Incident-Response-V1.1.yaml"
        if not template.exists():template=root.parent.parent/"infrastructure"/"AITS-Resilience-Incident-Response-V1.1.yaml"
        t=yaml.safe_load(template.read_text())
        self.assertEqual(len(t["Resources"]),14)
        self.assertEqual(t["Parameters"]["ReportedPriority"]["Default"],"High")
        self.assertEqual(t["Parameters"]["ReportedPriority"]["AllowedValues"],["Low","Medium","High","Critical"])
        self.assertEqual(t["Resources"]["ResponseFunction"]["Properties"]["Environment"]["Variables"]["REPORTED_PRIORITY"],{"Ref":"ReportedPriority"})
        for name,file in (("ResponseFunction","response.py"),("SimulationFunction","simulator.py")):
            self.assertEqual(t["Resources"][name]["Properties"]["Code"]["ZipFile"],(root/file).read_text())
        for name in ("DetectionWorkflow","ResponseWorkflow"):
            p=t["Resources"][name]["Properties"];self.assertEqual(p["StateMachineType"],"STANDARD")
            d=p["Definition"];states=d["States"];self.assertIn(d["StartAt"],states)
            for state in states.values():
                for dest in ([state["Next"]] if "Next" in state else [])+([state["Default"]] if "Default" in state else [])+[c["Next"] for c in state.get("Choices",[])+state.get("Catch",[])]:
                    self.assertIn(dest,states)
        self.assertLess(template.stat().st_size,51200)
if __name__=="__main__":unittest.main(verbosity=2)
