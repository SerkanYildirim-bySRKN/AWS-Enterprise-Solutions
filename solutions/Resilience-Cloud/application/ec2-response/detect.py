"""AITS authorized EC2 exercise only. No destructive remediation or real malware."""

import os, json, re, hashlib

from decimal import Decimal

from datetime import datetime, timezone

import boto3

from botocore.exceptions import ClientError

from botocore.config import Config

E=os.environ

ACCOUNT=E['ACCOUNT_ID']; REGION=E['AWS_REGION']; TARGET=E['TARGET']; PEER=E['PEER']; ENI=E['ENI']; VOL=E['VOLUME']; VPC=E['VPC']; APP=E['APP_GROUP']; Q=E['QUARANTINE']; GROUP=E['ASG_NAME']; GROUP_ARN=E['ASG_ARN']; TG=E['TARGET_GROUP']; DETECTOR=E['DETECTOR']; BUCKET=E['EVIDENCE_BUCKET']; TABLE=E['TABLE']; OPS=E['OPERATIONS_TOPIC']; SEC=E['SECURITY_TOPIC']; NOT_BEFORE=E['NOT_BEFORE']; MODE=E['MODE']

TYPE='Backdoor:EC2/C&CActivity.B!DNS'; DOMAIN='guarddutyc2activityb.com'; APPROVAL='APPROVE_EC2_EXERCISE_CONTAINMENT'; PURPOSE='ResilienceEC2Forensic'

G=boto3.client('guardduty'); S3=boto3.client('s3'); SNS=boto3.client('sns'); D=boto3.resource('dynamodb').Table(TABLE); EC2=boto3.client('ec2'); ASG=boto3.client('autoscaling'); ELB=boto3.client('elbv2'); EC2_WRITE=boto3.client('ec2',config=Config(retries={'total_max_attempts':1,'mode':'standard'})); ASG_WRITE=boto3.client('autoscaling',config=Config(retries={'total_max_attempts':1,'mode':'standard'}))

def now(): return datetime.now(timezone.utc).isoformat()

def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))

def require(x,msg):
    if not x: raise ValueError(msg)

def iid_valid(i): return isinstance(i,str) and bool(re.fullmatch(r'EC2-[A-F0-9]{16}',i))

def get(i):
    require(iid_valid(i),'Invalid incident ID'); x=D.get_item(Key={'IncidentId':i},ConsistentRead=True).get('Item'); require(x and x.get('InstanceId')==TARGET,'Incident not found or wrong scope'); return x

def update(i,fields,expected=None,execution=None):
    names={f'#k{n}':k for n,k in enumerate(fields)}; values={f':v{n}':v for n,v in enumerate(fields.values())}
    cond='attribute_exists(IncidentId)'
    if expected:
        names['#s']='Status'; values[':expected']=expected; cond+=' AND #s = :expected'
    if execution:
        names['#ex']='ResponseExecution'; values[':execution']=execution; cond+=' AND #ex = :execution'
    D.update_item(Key={'IncidentId':i},UpdateExpression='SET '+', '.join(f'#k{n} = :v{n}' for n in range(len(fields))),ConditionExpression=cond,ExpressionAttributeNames=names,ExpressionAttributeValues=values)

def evidence(i,name,obj):
    require(iid_valid(i),'Invalid incident ID'); path=f'active-incidents/{i}/{name}.json'
    S3.put_object(Bucket=BUCKET,Key=path,Body=json.dumps(obj,default=str,indent=2).encode(),ContentType='application/json',ServerSideEncryption='AES256'); return path

def verify_finding(event):
    require(event.get('source')=='aws.guardduty' and event.get('detail-type')=='GuardDuty Finding' and event.get('account')==ACCOUNT and event.get('region')==REGION,'Wrong event scope')
    d=event.get('detail',{}); fid=d.get('id',''); require(bool(re.fullmatch(r'[a-f0-9]{32}',fid)),'Invalid finding identifier')
    require(d.get('type')==TYPE and d.get('resource',{}).get('instanceDetails',{}).get('instanceId')==TARGET,'Unexpected finding target/type')
    fs=G.get_findings(DetectorId=DETECTOR,FindingIds=[fid])['Findings']; require(len(fs)==1,'Canonical finding unavailable'); f=fs[0]
    svc=f.get('Service',{}); action=svc.get('Action',{}); dns=action.get('DnsRequestAction',{}); details=f.get('Resource',{}).get('InstanceDetails',{})
    require(f.get('Id')==fid and f.get('AccountId')==ACCOUNT and f.get('Region')==REGION and f.get('Type')==TYPE and f.get('Resource',{}).get('ResourceType')=='Instance' and details.get('InstanceId')==TARGET,'Canonical finding scope mismatch')
    require(str(dns.get('Domain','')).lower().rstrip('.')==DOMAIN,'Only AWS documented test-domain finding is authorized')
    require(action.get('ActionType')=='DNS_REQUEST' and not svc.get('Archived',False),'Not active DNS finding')
    require(dt(f['CreatedAt'])>=dt(NOT_BEFORE),'Finding predates exercise authorization')
    extra=svc.get('AdditionalInfo',{}); raw=extra.get('Value','') if isinstance(extra,dict) else ''
    try: extra_data=json.loads(raw) if raw else {}
    except (ValueError,TypeError): extra_data={}
    require(not (isinstance(extra_data,dict) and str(extra_data.get('sample','false')).lower()=='true'),'Sample findings are not authorized')
    return f

def register(event):
    f=verify_finding(event); fid=f['Id']; i='EC2-'+hashlib.sha256(f'{ACCOUNT}:{REGION}:{fid}:{TARGET}'.encode()).hexdigest()[:16].upper()
    stamp=now(); item={'IncidentId':i,'InstanceId':TARGET,'FindingId':fid,'FindingType':TYPE,'Classification':'AUTHORIZED_DNS_SIMULATION','Status':'REGISTERED','FindingSeverity':Decimal(str(f['Severity'])),'OccurredAt':f['Service'].get('EventFirstSeen',f['CreatedAt']),'DetectedAt':stamp,'EvidenceKey':f'active-incidents/{i}/detection.json'}
    try: D.put_item(Item=item,ConditionExpression='attribute_not_exists(IncidentId)')
    except ClientError as ex:
        if ex.response['Error']['Code']!='ConditionalCheckFailedException': raise
        rec=get(i)
        if rec['Status']!='REGISTERED': return {'incidentId':i,'duplicate':True,'status':rec['Status']}
    evidence(i,'detection',{'incidentId':i,'classification':item['Classification'],'event':event,'canonicalFinding':f,'detectedAt':stamp}); return {'incidentId':i,'duplicate':False}

def notify(i):
    rec=get(i)
    if rec['Status']!='REGISTERED': return {'incidentId':i,'status':rec['Status']}
    msg=f'AITS Resilience Cloud: authorized GuardDuty DNS exercise detected.\nIncident: {i}\nInstance: {TARGET}\nFinding: {TYPE}\nSeverity: {rec["FindingSeverity"]}\nReview before manually approving scoped detachment, quarantine and evidence snapshot. No containment yet.'
    for k,topic in [('OperationsMessageId',OPS),('SecurityMessageId',SEC)]:
        if not get(i).get(k):
            mid=SNS.publish(TopicArn=topic,Subject=f'[AITS Resilience][EC2 EXERCISE] {i}',Message=msg)['MessageId']; update(i,{k:mid},expected='REGISTERED')
    rec=get(i); stamp=now(); evidence(i,'notification',{'incidentId':i,'notifiedAt':stamp,'operationsMessageId':rec['OperationsMessageId'],'securityMessageId':rec['SecurityMessageId']})
    update(i,{'Status':'AWAITING_APPROVAL','NotifiedAt':stamp},expected='REGISTERED'); return {'incidentId':i,'status':'AWAITING_APPROVAL'}

def handler(e,context):
    require(MODE=='detect','Invalid mode')
    if e.get('operation')=='register':return register(e['event'])
    if e.get('operation')=='notify':return notify(e['incidentId'])
    raise ValueError('Unsupported detection operation')
