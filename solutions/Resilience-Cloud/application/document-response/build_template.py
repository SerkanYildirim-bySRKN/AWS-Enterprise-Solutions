"""Build a self-contained CloudFormation template from the reviewable Lambda source."""
from pathlib import Path
import yaml

ROOT=Path(__file__).parent
class Literal(str): pass
class Dumper(yaml.SafeDumper): pass
Dumper.add_representer(Literal, lambda d,s:d.represent_scalar('tag:yaml.org,2002:str',s,style='|'))
Dumper.ignore_aliases=lambda *a:True
def ref(x): return {"Ref":x}
def get(x,a="Arn"):return {"Fn::GetAtt":[x,a]}
def sub(x):return {"Fn::Sub":x}
P="${ResourcePrefix}"; A="${AWS::AccountId}"; R="${AWS::Region}"; PART="${AWS::Partition}"
drill_name=sub(f"{P}-drill-{A}-us-east-1")
evidence_name=sub(f"{P}-evidence-{A}-us-east-1")
drill_arn=sub(f"arn:{PART}:s3:::{P}-drill-{A}-us-east-1")
obj_arn=sub(f"arn:{PART}:s3:::{P}-drill-{A}-us-east-1/documents/aits-public-service-overview.pdf")
evidence_arn=sub(f"arn:{PART}:s3:::{P}-evidence-{A}-us-east-1/active-incidents/*")
rule_arn=sub(f"arn:{PART}:events:{R}:{A}:rule/{P}-document-deleted")
tags=[{"Key":k,"Value":v} for k,v in [("Organization","AITS"),("Project","Resilience"),("Solution","ResilienceCloud"),("Environment","Exercise")]]
def stmt(sid,actions,resource,cond=None):
    x={"Sid":sid,"Effect":"Allow","Action":actions,"Resource":resource}
    if cond:x["Condition"]=cond
    return x
def role(service,statements,name):
    return {"Type":"AWS::IAM::Role","Properties":{"AssumeRolePolicyDocument":{"Version":"2012-10-17",
        "Statement":[{"Effect":"Allow","Principal":{"Service":service},"Action":"sts:AssumeRole"}]},
        "Policies":[{"PolicyName":name,"PolicyDocument":{"Version":"2012-10-17","Statement":statements}}],"Tags":tags}}
def logpath(suffix):return sub(f"arn:{PART}:logs:{R}:{A}:log-group:/aws/lambda/{P}-{suffix}:*")
def loggroup(suffix):return {"Type":"AWS::Logs::LogGroup","Properties":{"LogGroupName":sub(f"/aws/lambda/{P}-{suffix}"),"RetentionInDays":7}}
def function(source,suffix,role_name,logname,env):
    return {"Type":"AWS::Lambda::Function","DependsOn":logname,"Properties":{
        "FunctionName":sub(f"{P}-{suffix}"),"Runtime":"python3.12","Handler":"index.handler","MemorySize":256,"Timeout":45,
        "Role":get(role_name),"Code":{"ZipFile":Literal((ROOT/source).read_text())},"Environment":{"Variables":env},"Tags":tags}}
def param(pattern=None,default=None,description=None):
    x={"Type":"String"}
    if pattern:x["AllowedPattern"]=pattern
    if default is not None:x["Default"]=default
    if description:x["Description"]=description
    return x
params={"ResourcePrefix":param("[a-z][a-z0-9-]{2,24}","aits-resilience"),
        "TicketId":param("AITS-[A-F0-9]{12}",description="Existing CloudOps exercise ticket ID."),
        "ReportedPriority":{"Type":"String","Default":"High","AllowedValues":["Low","Medium","High","Critical"],"Description":"Reported priority of the referenced CloudOps exercise ticket, set at deployment; not a live status synchronization."},
        "BaselineVersion":param(".{1,1024}",description="Verified current S3 document version before incident."),
        "BaselineSha256":param("[A-Za-z0-9+/]{43}=",description="Base64 SHA-256 returned by S3 HeadObject."),
        "BaselineSize":{"Type":"Number","MinValue":1,"MaxValue":5242880,"Description":"Exact pre-incident document size in bytes."},
        "BaselineModified":param(".{10,45}",description="Pre-incident source version LastModified as UTC ISO timestamp."),
        "OperationsTopicArn":param("arn:[a-z0-9-]+:sns:us-east-1:[0-9]{12}:[A-Za-z0-9_.-]+"),
        "SecurityTopicArn":param("arn:[a-z0-9-]+:sns:us-east-1:[0-9]{12}:[A-Za-z0-9_.-]+")}
res={}
res["IncidentRegistry"]={"Type":"AWS::DynamoDB::Table","DeletionPolicy":"RetainExceptOnCreate","UpdateReplacePolicy":"Retain",
                         "Properties":{"BillingMode":"PAY_PER_REQUEST","AttributeDefinitions":[{"AttributeName":"IncidentId","AttributeType":"S"}],
                                       "KeySchema":[{"AttributeName":"IncidentId","KeyType":"HASH"}],"Tags":tags}}
res["ResponseLogs"]=loggroup("incident-response");res["SimulationLogs"]=loggroup("incident-simulation")
res["SimulationRole"]=role("lambda.amazonaws.com",[
    stmt("SimulationLogs",["logs:CreateLogStream","logs:PutLogEvents"],logpath("incident-simulation")),
    stmt("SingleDrillObject",["s3:GetObject","s3:DeleteObject"],obj_arn),
    stmt("ReadIncidentForContainmentTest","dynamodb:GetItem",get("IncidentRegistry")),
    stmt("VerifyRecoveryPoints","backup:DescribeRecoveryPoint",[
        sub(f"arn:{PART}:backup:us-east-1:{A}:recovery-point:*"),
        sub(f"arn:{PART}:backup:us-west-2:{A}:recovery-point:*")])],"ScopedSimulation")
res["ResponseRole"]=role("lambda.amazonaws.com",[
    stmt("ResponseLogs",["logs:CreateLogStream","logs:PutLogEvents"],logpath("incident-response")),
    stmt("IncidentRecords",["dynamodb:GetItem","dynamodb:PutItem","dynamodb:UpdateItem"],get("IncidentRegistry")),
    stmt("PreserveEvidence","s3:PutObject",evidence_arn),
    stmt("ScopedBucketContainment",["s3:GetBucketPolicy","s3:PutBucketPolicy"],drill_arn),
    stmt("ListExactDocumentVersions","s3:ListBucketVersions",drill_arn,{"StringEquals":{"s3:prefix":"documents/aits-public-service-overview.pdf"}}),
    stmt("SingleObjectRecovery",["s3:GetObject","s3:GetObjectVersion","s3:GetObjectVersionTagging","s3:PutObject","s3:PutObjectTagging"],obj_arn),
    stmt("EnterpriseNotifications","sns:Publish",[ref("OperationsTopicArn"),ref("SecurityTopicArn")])],"ScopedIncidentResponse")
common={"INCIDENT_TABLE":ref("IncidentRegistry"),"DRILL_BUCKET":drill_name,"OBJECT_KEY":"documents/aits-public-service-overview.pdf",
        "BASELINE_VERSION":ref("BaselineVersion"),"BASELINE_SHA256":ref("BaselineSha256"),"BASELINE_MODIFIED":ref("BaselineModified"),"ACCOUNT_ID":ref("AWS::AccountId")}
res["SimulationFunction"]=function("simulator.py","incident-simulation","SimulationRole","SimulationLogs",{
    **common,"DRILL_ARN":drill_arn,"PARTITION":ref("AWS::Partition"),"PRIMARY_VAULT":sub(f"{P}-primary"),"RECOVERY_VAULT":sub(f"{P}-recovery")})
res["ResponseFunction"]=function("response.py","incident-response","ResponseRole","ResponseLogs",{
    **common,"EVIDENCE_BUCKET":evidence_name,"BASELINE_MODIFIED":ref("BaselineModified"),"BASELINE_SIZE":ref("BaselineSize"),
    "TICKET_ID":ref("TicketId"),"REPORTED_PRIORITY":ref("ReportedPriority"),"SIMULATOR_ROLE_ARN":get("SimulationRole"),"OBJECT_ARN":obj_arn,
    "OPERATIONS_TOPIC":ref("OperationsTopicArn"),"SECURITY_TOPIC":ref("SecurityTopicArn")})
res["WorkflowRole"]=role("states.amazonaws.com",[stmt("InvokeOnlyResponseFunctions","lambda:InvokeFunction",[get("ResponseFunction"),get("SimulationFunction")])],"ScopedWorkflow")
def task(fn,parameters,next_state=None,end=False,result=None,retry=True,catch=False):
    t={"Type":"Task","Resource":get(fn),"Parameters":parameters,"TimeoutSeconds":55}
    if next_state:t["Next"]=next_state
    if end:t["End"]=True
    if result:t["ResultPath"]=result
    if retry:t["Retry"]=[{"ErrorEquals":["Lambda.ServiceException","Lambda.AWSLambdaException","Lambda.SdkClientException","Lambda.TooManyRequestsException"],"IntervalSeconds":2,"MaxAttempts":3,"BackoffRate":2}]
    if catch:t["Catch"]=[{"ErrorEquals":["States.ALL"],"ResultPath":"$.failure","Next":"RecordFailure"}]
    return t
det={"Comment":"Detect and notify; no automatic containment.","StartAt":"RegisterIncident","TimeoutSeconds":300,"States":{
    "RegisterIncident":task("ResponseFunction",{"operation":"register","event.$":"$"},"DuplicateCheck"),
    "DuplicateCheck":{"Type":"Choice","Choices":[{"Variable":"$.duplicate","BooleanEquals":True,"Next":"DuplicateIgnored"}],"Default":"NotifyTeams"},
    "DuplicateIgnored":{"Type":"Succeed"},
    "NotifyTeams":task("ResponseFunction",{"operation":"notify","incidentId.$":"$.incidentId"},end=True)}}
# Retry transient notification exceptions after recording partial delivery.
det["States"]["NotifyTeams"]["Retry"].append({"ErrorEquals":["States.TaskFailed"],"IntervalSeconds":5,"MaxAttempts":2,"BackoffRate":2})
base={"incidentId.$":"$.incidentId","execution.$":"$$.Execution.Id"}
response={"Comment":"Operator-approved containment, real deny test, local version recovery and checksum validation.",
    "StartAt":"ApplyContainment","TimeoutSeconds":600,"States":{
    "ApplyContainment":task("ResponseFunction",{**base,"operation":"contain","approval.$":"$.approval"},"VerifyContainment",result="$.containment",catch=True),
    "VerifyContainment":task("SimulationFunction",{**base,"operation":"verify"},"ContainmentDecision",result="$.verification",catch=True),
    "ContainmentDecision":{"Type":"Choice","Choices":[{"Variable":"$.verification.denied","BooleanEquals":True,"Next":"RecoverVersion"}],"Default":"ContainmentNotVerified"},
    "ContainmentNotVerified":{"Type":"Pass","Result":{"Error":"ContainmentVerificationFailed"},"ResultPath":"$.failure","Next":"RecordFailure"},
    "RecoverVersion":task("ResponseFunction",{**base,"operation":"recover","denied.$":"$.verification.denied"},"ValidateRecoveredDocument",result="$.recovery",catch=True),
    "ValidateRecoveredDocument":task("ResponseFunction",{**base,"operation":"validate"},end=True,catch=True),
    "RecordFailure":task("ResponseFunction",{**base,"operation":"failed","failure.$":"$.failure"},"ResponseFailed",retry=False),
    "ResponseFailed":{"Type":"Fail","Error":"AITSResponseFailed","Cause":"Review incident registry, S3 evidence and execution history."}}}
def sf(suffix,definition):return {"Type":"AWS::StepFunctions::StateMachine","Properties":{
    "StateMachineName":sub(f"{P}-{suffix}"),"RoleArn":get("WorkflowRole"),"StateMachineType":"STANDARD","Definition":definition,"Tags":tags}}
res["DetectionWorkflow"]=sf("detect",det)
res["ResponseWorkflow"]=sf("respond",response)
res["EventDeliveryRole"]=role("events.amazonaws.com",[stmt("StartDetectionOnly","states:StartExecution",ref("DetectionWorkflow"))],"ScopedDetectionDelivery")
res["EventDeliveryQueue"]={"Type":"AWS::SQS::Queue","Properties":{"MessageRetentionPeriod":604800,"SqsManagedSseEnabled":True,"Tags":tags}}
res["EventDeliveryQueuePolicy"]={"Type":"AWS::SQS::QueuePolicy","Properties":{"Queues":[ref("EventDeliveryQueue")],
    "PolicyDocument":{"Version":"2012-10-17","Statement":[{"Sid":"AllowExactRuleDelivery","Effect":"Allow","Principal":{"Service":"events.amazonaws.com"},
    "Action":"sqs:SendMessage","Resource":get("EventDeliveryQueue"),"Condition":{"ArnEquals":{"aws:SourceArn":rule_arn}}}]}}}
res["DocumentDeletionRule"]={"Type":"AWS::Events::Rule","DependsOn":"EventDeliveryQueuePolicy","Properties":{
    "Name":sub(f"{P}-document-deleted"),"State":"ENABLED",
    "Description":"Route only the controlled isolated document delete-marker event; never watch DocFlow or CloudOps buckets.",
    "EventPattern":{"source":["aws.s3"],"detail-type":["Object Deleted"],"account":[ref("AWS::AccountId")],"region":["us-east-1"],
      "detail":{"bucket":{"name":[drill_name]},"object":{"key":["documents/aits-public-service-overview.pdf"]},"reason":["DeleteObject"],"deletion-type":["Delete Marker Created"]}},
    "Targets":[{"Id":"DetectionWorkflow","Arn":ref("DetectionWorkflow"),"RoleArn":get("EventDeliveryRole"),"RetryPolicy":{"MaximumEventAgeInSeconds":3600,"MaximumRetryAttempts":10},"DeadLetterConfig":{"Arn":get("EventDeliveryQueue")}}]}}
out={"IncidentTableName":{"Value":ref("IncidentRegistry")},"SimulationFunctionName":{"Value":ref("SimulationFunction")},
     "DetectionWorkflowArn":{"Value":ref("DetectionWorkflow")},"ResponseWorkflowArn":{"Value":ref("ResponseWorkflow")},
     "EventRuleName":{"Value":ref("DocumentDeletionRule")},"DeliveryFailureQueueUrl":{"Value":ref("EventDeliveryQueue")},
     "SimulatorRoleArn":{"Value":get("SimulationRole")}}
template={"AWSTemplateFormatVersion":"2010-09-09","Description":"AITS Resilience Cloud V1.1 | Isolated incident detection, configurable reported priority, notifications, approved containment and local version recovery. Does not initiate any incident.",
          "Parameters":params,"Resources":res,"Outputs":out}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args()
    Path(a.out).write_text(yaml.dump(template,Dumper=Dumper,sort_keys=False,width=120))
    print("Wrote",a.out,len(res),"resources",Path(a.out).stat().st_size,"bytes")
