from pathlib import Path
import yaml, ast
HERE=Path(__file__).resolve().parent
class Literal(str): pass
class Dumper(yaml.SafeDumper):
    # CloudFormation rejects YAML aliases; expand all reused objects.
    def ignore_aliases(self, data):
        return True
Dumper.add_representer(Literal,lambda d,v:d.represent_scalar('tag:yaml.org,2002:str',v,style='|'))
def ref(n):return {'Ref':n}
def sub(s):return {'Fn::Sub':s}
def att(n,key='Arn'):return {'Fn::GetAtt':[n,key]}
def par(regex,desc,default=None):
 x={'Type':'String','AllowedPattern':regex,'Description':desc}
 if default is not None:x['Default']=default
 return x
P='${AWS::Partition}'; R='${AWS::Region}'; A='${AWS::AccountId}'; prefix='aits-resilience-ec2'; ARN=f'arn:{P}'
params={
 'TargetInstanceId':par(r'i-[0-9a-f]{8,17}','Exact authorized exercise instance; never substitute a different instance without review.'),
 'HealthyPeerInstanceId':par(r'i-[0-9a-f]{8,17}','Existing healthy peer; must remain in service.'),
 'VpcId':{'Type':'AWS::EC2::VPC::Id','Description':'Existing CloudOps VPC'},
 'TargetEniId':par(r'eni-[0-9a-f]{8,17}','Single network interface of approved instance'),
 'TargetVolumeId':par(r'vol-[0-9a-f]{8,17}','Single encrypted EBS volume of approved instance'),
 'OriginalSecurityGroupId':{'Type':'AWS::EC2::SecurityGroup::Id','Description':'Existing shared application security group (read only)'},
 'AutoScalingGroupName':par(r'[A-Za-z0-9_.:/+=,@-]{1,255}','Exact CloudOps ASG name'),
 'AutoScalingGroupArn':par(r'arn:[^:]+:autoscaling:us-east-1:[0-9]{12}:autoScalingGroup:[^:]+:autoScalingGroupName/.+','Exact CloudOps ASG ARN'),
 'TargetGroupArn':par(r'arn:[^:]+:elasticloadbalancing:us-east-1:[0-9]{12}:targetgroup/.+','Exact application target group ARN'),
 'DetectorId':par(r'[a-f0-9]{32}','Existing enabled GuardDuty detector ID in us-east-1'),
 'EvidenceBucketName':par(r'aits-resilience-evidence-[0-9]{12}-us-east-1','Existing private Resilience Cloud evidence bucket'),
 'OperationsTopicArn':par(r'arn:[^:]+:sns:us-east-1:[0-9]{12}:.+','Existing confirmed operations SNS topic'),
 'SecurityTopicArn':par(r'arn:[^:]+:sns:us-east-1:[0-9]{12}:.+','Existing confirmed security SNS topic'),
 'ExerciseNotBeforeUtc':par(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z','New findings must be created on or after this UTC timestamp')}
tags=[{'Key':'Organization','Value':'AITS'},{'Key':'Project','Value':'Resilience'},{'Key':'Purpose','Value':'ControlledEC2Exercise'}]
res={}
res['QuarantineGroup']={'Type':'AWS::EC2::SecurityGroup','DeletionPolicy':'RetainExceptOnCreate','UpdateReplacePolicy':'Retain','Properties':{'GroupDescription':'AITS EC2 drill quarantine; no ingress, loopback-only egress','VpcId':ref('VpcId'),'SecurityGroupEgress':[{'IpProtocol':'-1','CidrIp':'127.0.0.1/32','Description':'Explicit loopback rule removes default allow-all egress'}],'Tags':tags+[{'Key':'Name','Value':prefix+'-quarantine'}]}}
res['Registry']={'Type':'AWS::DynamoDB::Table','DeletionPolicy':'RetainExceptOnCreate','UpdateReplacePolicy':'Retain','Properties':{'BillingMode':'PAY_PER_REQUEST','AttributeDefinitions':[{'AttributeName':'IncidentId','AttributeType':'S'}],'KeySchema':[{'AttributeName':'IncidentId','KeyType':'HASH'}],'Tags':tags}}
for suffix,key in [('detect','DetectionLogs'),('respond','ResponseLogs')]:res[key]={'Type':'AWS::Logs::LogGroup','Properties':{'LogGroupName':f'/aws/lambda/{prefix}-{suffix}','RetentionInDays':7}}
def pol(actions,resource,condition=None):
 s={'Effect':'Allow','Action':actions,'Resource':resource}
 if condition:s['Condition']=condition
 return s
region={'StringEquals':{'aws:RequestedRegion':R}}
# Intrinsic in condition values must be resolved in CloudFormation.
region={'StringEquals':{'aws:RequestedRegion':ref('AWS::Region')}}
common=[pol(['dynamodb:GetItem','dynamodb:PutItem','dynamodb:UpdateItem'],att('Registry')),pol(['s3:PutObject'],sub(f'{ARN}:s3:::${{EvidenceBucketName}}/active-incidents/EC2-*/*'))]
def log_policy(suffix):return pol(['logs:CreateLogStream','logs:PutLogEvents'],sub(f'{ARN}:logs:{R}:{A}:log-group:/aws/lambda/{prefix}-{suffix}:*'))
def role(principal,stmts,condition=None):
 t={'Effect':'Allow','Principal':{'Service':principal},'Action':'sts:AssumeRole'}
 if condition:t['Condition']=condition
 return {'Type':'AWS::IAM::Role','Properties':{'AssumeRolePolicyDocument':{'Version':'2012-10-17','Statement':[t]},'Policies':[{'PolicyName':'ScopedExercise','PolicyDocument':{'Version':'2012-10-17','Statement':stmts}}],'Tags':tags}}
res['DetectionRole']=role('lambda.amazonaws.com',[*common,log_policy('detect'),pol(['guardduty:GetFindings'],'*',region),pol(['sns:Publish'],[ref('OperationsTopicArn'),ref('SecurityTopicArn')])])
response_common=[pol(['dynamodb:GetItem','dynamodb:UpdateItem'],att('Registry')),common[1]]
volume_arn=sub(f'{ARN}:ec2:{R}:{A}:volume/${{TargetVolumeId}}'); snapshot_arn=sub(f'{ARN}:ec2:{R}::snapshot/*'); eni_arn=sub(f'{ARN}:ec2:{R}:{A}:network-interface/${{TargetEniId}}')
# Only exact ENI and quarantine SG. If AWS requires SG resource evaluation, allow the created group; never grant rule edits.
q_arn=sub(f'{ARN}:ec2:{R}:{A}:security-group/${{QuarantineGroup}}')
tag_cond={'StringEquals':{'aws:RequestTag/Project':'AITS','aws:RequestTag/Purpose':'ResilienceEC2Forensic'},'StringLike':{'aws:RequestTag/IncidentId':'EC2-*'}}
res['ResponseRole']=role('lambda.amazonaws.com',[*response_common,log_policy('respond'),pol(['ec2:DescribeInstances','ec2:DescribeNetworkInterfaces','ec2:DescribeVolumes','ec2:DescribeSecurityGroups','ec2:DescribeSnapshots','autoscaling:DescribeAutoScalingGroups','autoscaling:DescribeAutoScalingInstances','elasticloadbalancing:DescribeTargetHealth'],'*',region),pol(['autoscaling:DetachInstances'],ref('AutoScalingGroupArn')),pol(['ec2:ModifyNetworkInterfaceAttribute'],[eni_arn,q_arn]),pol(['ec2:CreateSnapshot'],volume_arn),pol(['ec2:CreateSnapshot'],snapshot_arn,tag_cond),pol(['ec2:CreateTags'],snapshot_arn,{'StringEquals':{'ec2:CreateAction':'CreateSnapshot','aws:RequestTag/Project':'AITS','aws:RequestTag/Purpose':'ResilienceEC2Forensic'}})])
vars={k:ref(v) for k,v in {'ACCOUNT_ID':'AWS::AccountId','TARGET':'TargetInstanceId','PEER':'HealthyPeerInstanceId','ENI':'TargetEniId','VOLUME':'TargetVolumeId','VPC':'VpcId','APP_GROUP':'OriginalSecurityGroupId','QUARANTINE':'QuarantineGroup','ASG_NAME':'AutoScalingGroupName','ASG_ARN':'AutoScalingGroupArn','TARGET_GROUP':'TargetGroupArn','DETECTOR':'DetectorId','EVIDENCE_BUCKET':'EvidenceBucketName','TABLE':'Registry','OPERATIONS_TOPIC':'OperationsTopicArn','SECURITY_TOPIC':'SecurityTopicArn','NOT_BEFORE':'ExerciseNotBeforeUtc'}.items()}
source=(HERE/'handler.py').read_text(); lines=source.splitlines(keepends=True); tree=ast.parse(source); common_funcs={'now','dt','require','iid_valid','get','update','evidence'}; detect_funcs={'verify_finding','register','notify'}
def code_for(suffix):
    chunks=[]; seen=set()
    for node in tree.body:
        if isinstance(node,ast.FunctionDef):
            if node.name=='handler':continue
            if suffix=='detect' and node.name not in common_funcs|detect_funcs:continue
            if suffix=='respond' and node.name in detect_funcs:continue
        span=(node.lineno,node.end_lineno)
        if span in seen:continue
        seen.add(span);chunks.append(''.join(lines[node.lineno-1:node.end_lineno]))
    if suffix=='detect':
        chunks.append("def handler(e,context):\n    require(MODE=='detect','Invalid mode')\n    if e.get('operation')=='register':return register(e['event'])\n    if e.get('operation')=='notify':return notify(e['incidentId'])\n    raise ValueError('Unsupported detection operation')\n")
    else:
        chunks.append("def handler(e,context):\n    require(MODE=='respond','Invalid mode')\n    op=e.get('operation'); i=e.get('incidentId'); ex=e.get('execution')\n    if op=='approve':return approve(i,ex,e.get('approval'))\n    if op=='fail':return fail(i,ex,e.get('failure',{}))\n    funcs={'detach':request_detach,'check_detach':check_detach,'quarantine':isolate,'verify_quarantine':verify_isolation,'snapshot':snapshot,'check_completion':completion}\n    require(op in funcs,'Unsupported response operation'); return funcs[op](i,ex)\n")
    code='\n'.join(chunks); compile(code,'index.py','exec'); (HERE/(suffix+'.py')).write_text(code); return Literal(code)

for kind,suffix in [('Detection','detect'),('Response','respond')]:
 res[kind+'Function']={'Type':'AWS::Lambda::Function','DependsOn':kind+'Logs','Properties':{'FunctionName':prefix+'-'+suffix,'Runtime':'python3.12','Handler':'index.handler','Code':{'ZipFile':code_for(suffix)},'Role':att(kind+'Role'),'Timeout':45,'MemorySize':256,'Environment':{'Variables':{**vars,'MODE':suffix}},'Tags':tags}}
 name=prefix+'-'+suffix
 res[kind+'WorkflowRole']=role('states.amazonaws.com',[pol(['lambda:InvokeFunction'],att(kind+'Function'))],{'StringEquals':{'aws:SourceAccount':ref('AWS::AccountId')},'ArnLike':{'aws:SourceArn':sub(f'{ARN}:states:{R}:{A}:stateMachine:{name}')}})

def task(f,op,params,next_state=None,catch=False,end=False,retry=False):
 x={'Type':'Task','Resource':att(f),'Parameters':{'operation':op,**params},'TimeoutSeconds':55}
 if next_state:x['Next']=next_state
 if end:x['End']=True
 if catch:x['Catch']=[{'ErrorEquals':['States.ALL'],'ResultPath':'$.failure','Next':'RecordFailure'}]
 if retry:x['Retry']=[{'ErrorEquals':['Lambda.ServiceException','Lambda.AWSLambdaException','Lambda.SdkClientException','Lambda.TooManyRequestsException'],'IntervalSeconds':2,'MaxAttempts':2,'BackoffRate':2}]
 return x
D='DetectionFunction'; F='ResponseFunction'; b={'incidentId.$':'$.incidentId','execution.$':'$$.Execution.Id'}
det={'StartAt':'RegisterFinding','TimeoutSeconds':180,'States':{'RegisterFinding':task(D,'register',{'event.$':'$'},'DuplicateCheck',retry=True),'DuplicateCheck':{'Type':'Choice','Choices':[{'Variable':'$.duplicate','BooleanEquals':True,'Next':'DuplicateIgnored'}],'Default':'NotifyTeams'},'NotifyTeams':task(D,'notify',{'incidentId.$':'$.incidentId'},end=True,retry=True),'DuplicateIgnored':{'Type':'Succeed'}}}
# Deliberately no retries on mutating response tasks. Poll reads only, bounded by workflow timeout.
response={'StartAt':'ApproveAndPreflight','TimeoutSeconds':1800,'States':{
 'ApproveAndPreflight':task(F,'approve',{**b,'approval.$':'$.approval'},'DetachAndReplace',catch=True),
 'DetachAndReplace':task(F,'detach',b,'CheckDetached',catch=True),
 'CheckDetached':task(F,'check_detach',b,'DetachDecision',catch=True),
 'DetachDecision':{'Type':'Choice','Choices':[{'Variable':'$.ready','BooleanEquals':True,'Next':'ApplyQuarantine'}],'Default':'WaitForDetachment'},
 'WaitForDetachment':{'Type':'Wait','Seconds':15,'Next':'CheckDetached'},
 'ApplyQuarantine':task(F,'quarantine',b,'VerifyQuarantine',catch=True),
 'VerifyQuarantine':task(F,'verify_quarantine',b,'PreserveEncryptedSnapshot',catch=True),
 'PreserveEncryptedSnapshot':task(F,'snapshot',b,'CheckReplacementAndSnapshot',catch=True),
 'CheckReplacementAndSnapshot':task(F,'check_completion',b,'RecoveryDecision',catch=True),
 'RecoveryDecision':{'Type':'Choice','Choices':[{'Variable':'$.ready','BooleanEquals':True,'Next':'RecoveryVerified'}],'Default':'WaitForRecovery'},
 'WaitForRecovery':{'Type':'Wait','Seconds':20,'Next':'CheckReplacementAndSnapshot'},
 'RecoveryVerified':{'Type':'Succeed'},
 'RecordFailure':task(F,'fail',{**b,'failure.$':'$.failure'},'ResponseFailed'),
 'ResponseFailed':{'Type':'Fail','Error':'EC2ExerciseResponseFailed','Cause':'Review actual resource state; do not blindly rerun.'}}}
for kind,suffix,definition in [('Detection','detect',det),('Response','respond',response)]:res[kind+'Workflow']={'Type':'AWS::StepFunctions::StateMachine','Properties':{'StateMachineName':prefix+'-'+suffix,'StateMachineType':'STANDARD','RoleArn':att(kind+'WorkflowRole'),'Definition':definition,'Tags':[{'Key':t['Key'],'Value':t['Value']} for t in tags]}}
rule_name=prefix+'-finding'; rule_arn=sub(f'{ARN}:events:{R}:{A}:rule/{rule_name}')
res['DeliveryQueue']={'Type':'AWS::SQS::Queue','Properties':{'MessageRetentionPeriod':604800,'SqsManagedSseEnabled':True,'Tags':tags}}
res['DeliveryPolicy']={'Type':'AWS::SQS::QueuePolicy','Properties':{'Queues':[ref('DeliveryQueue')],'PolicyDocument':{'Version':'2012-10-17','Statement':[{'Effect':'Allow','Principal':{'Service':'events.amazonaws.com'},'Action':'sqs:SendMessage','Resource':att('DeliveryQueue'),'Condition':{'ArnEquals':{'aws:SourceArn':rule_arn},'StringEquals':{'aws:SourceAccount':ref('AWS::AccountId')}}}]}}}
res['DeliveryRole']=role('events.amazonaws.com',[pol(['states:StartExecution'],ref('DetectionWorkflow'))],{'StringEquals':{'aws:SourceAccount':ref('AWS::AccountId')},'ArnEquals':{'aws:SourceArn':rule_arn}})
res['FindingRule']={'Type':'AWS::Events::Rule','DependsOn':'DeliveryPolicy','Properties':{'Name':rule_name,'State':'ENABLED','EventPattern':{'source':['aws.guardduty'],'detail-type':['GuardDuty Finding'],'account':[ref('AWS::AccountId')],'region':[ref('AWS::Region')],'detail':{'type':['Backdoor:EC2/C&CActivity.B!DNS'],'resource':{'resourceType':['Instance'],'instanceDetails':{'instanceId':[ref('TargetInstanceId')]}}}},'Targets':[{'Id':'DetectionOnly','Arn':ref('DetectionWorkflow'),'RoleArn':att('DeliveryRole'),'RetryPolicy':{'MaximumEventAgeInSeconds':3600,'MaximumRetryAttempts':5},'DeadLetterConfig':{'Arn':att('DeliveryQueue')}}]}}
outputs={'QuarantineGroupId':ref('QuarantineGroup'),'IncidentTableName':ref('Registry'),'DetectionWorkflowArn':ref('DetectionWorkflow'),'ResponseWorkflowArn':ref('ResponseWorkflow'),'ResponseRoleArn':att('ResponseRole'),'DetectionRoleArn':att('DetectionRole'),'DeliveryRoleArn':att('DeliveryRole'),'FindingRuleName':ref('FindingRule'),'DeliveryQueueArn':att('DeliveryQueue')}
t={'AWSTemplateFormatVersion':'2010-09-09','Description':'AITS Resilience Cloud Scenario 02 | single-instance authorized GuardDuty exercise, approved detachment, quarantine and encrypted snapshot; no existing AITS stack changes.','Parameters':params,'Resources':res,'Outputs':{k:{'Value':v} for k,v in outputs.items()}}
path=HERE.parent.parent/'infrastructure'/'AITS-Resilience-EC2-Incident-Response-V1.1.yaml'; path.write_text(yaml.dump(t,Dumper=Dumper,sort_keys=False,width=150)); print(path.name,path.stat().st_size,'bytes',len(res),'resources')
