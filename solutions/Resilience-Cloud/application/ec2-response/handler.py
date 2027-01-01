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

def instance():
    reservations=EC2.describe_instances(InstanceIds=[TARGET])['Reservations']; rows=[x for r in reservations for x in r['Instances']]
    require(len(rows)==1,'Target not found'); x=rows[0]; require(x['InstanceId']==TARGET and x['VpcId']==VPC and x['State']['Name']=='running','Target is not the approved running instance'); require(len(x['NetworkInterfaces'])==1 and x['NetworkInterfaces'][0]['NetworkInterfaceId']==ENI,'Network interface inventory changed'); require(len(x['BlockDeviceMappings'])==1 and x['BlockDeviceMappings'][0]['Ebs']['VolumeId']==VOL,'Volume inventory changed'); return x

def interface():
    rows=EC2.describe_network_interfaces(NetworkInterfaceIds=[ENI])['NetworkInterfaces']; require(len(rows)==1,'ENI not found'); n=rows[0]; require(n['VpcId']==VPC and n.get('Attachment',{}).get('InstanceId')==TARGET,'ENI attachment changed'); return n

def groups(n): return sorted(x['GroupId'] for x in n['Groups'])
def volume():
    rows=EC2.describe_volumes(VolumeIds=[VOL])['Volumes']; require(len(rows)==1,'Volume not found'); v=rows[0]; require(v['Encrypted'] and v['State']=='in-use' and len(v['Attachments'])==1 and v['Attachments'][0]['InstanceId']==TARGET,'Volume attachment or encryption changed'); return v

def asg():
    rows=ASG.describe_auto_scaling_groups(AutoScalingGroupNames=[GROUP])['AutoScalingGroups']; require(len(rows)==1,'ASG not found'); a=rows[0]; require(a['AutoScalingGroupARN']==GROUP_ARN and a.get('TargetGroupARNs')==[TG] and a['DesiredCapacity']==2 and a['MinSize']==2 and a['MaxSize']==6,'ASG topology or capacity changed'); return a

def health():
    return {t['Target']['Id']:t['TargetHealth']['State'] for t in ELB.describe_target_health(TargetGroupArn=TG)['TargetHealthDescriptions']}

def detached():
    rows=ASG.describe_auto_scaling_instances(InstanceIds=[TARGET])['AutoScalingInstances']; require(all(x['AutoScalingGroupName']==GROUP for x in rows),'Target moved to another ASG'); return not rows

def quarantine_config():
    q=EC2.describe_security_groups(GroupIds=[Q])['SecurityGroups'][0]
    require(q['GroupId']==Q and q['VpcId']==VPC and q['IpPermissions']==[],'Quarantine ingress unexpected')
    eg=q['IpPermissionsEgress']; require(len(eg)==1 and eg[0]['IpProtocol']=='-1' and [r['CidrIp'] for r in eg[0].get('IpRanges',[])]==['127.0.0.1/32'] and not eg[0].get('Ipv6Ranges') and not eg[0].get('PrefixListIds') and not eg[0].get('UserIdGroupPairs'),'Quarantine egress unexpected')
    return True

def approved(i,execution,status):
    r=get(i); require(r['Status']==status and r.get('ResponseExecution')==execution,'Wrong response execution or incident stage'); return r

def approve(i,execution,value):
    require(value==APPROVAL and bool(execution),'Explicit operator approval required'); r=get(i); require(r['Status']=='AWAITING_APPROVAL','Incident not awaiting approval'); instance(); require(groups(interface())==[APP],'Original security group changed'); volume(); quarantine_config(); a=asg(); h=health()
    require({x['InstanceId'] for x in a['Instances']}=={TARGET,PEER} and all(x['LifecycleState']=='InService' and x['HealthStatus']=='Healthy' for x in a['Instances']) and h=={TARGET:'healthy',PEER:'healthy'},'Both approved baseline targets must be healthy and in service')
    stamp=now(); update(i,{'Status':'APPROVED','ResponseExecution':execution,'ApprovalReceivedAt':stamp,'BaselineInstances':[TARGET,PEER]},expected='AWAITING_APPROVAL'); evidence(i,'approval',{'incidentId':i,'approvedAt':stamp,'target':TARGET,'peer':PEER,'desiredCapacity':2,'health':h,'originalGroups':[APP],'volume':VOL,'eni':ENI}); return {'incidentId':i,'status':'APPROVED'}

def request_detach(i,execution):
    approved(i,execution,'APPROVED'); a=asg(); h=health(); instance(); require(groups(interface())==[APP],'Target security groups changed'); require({x['InstanceId'] for x in a['Instances']}=={TARGET,PEER} and all(x['LifecycleState']=='InService' and x['HealthStatus']=='Healthy' for x in a['Instances']) and h=={TARGET:'healthy',PEER:'healthy'},'Health changed after approval; abort')
    # Record intent before non-idempotent call. No workflow retry for this task.
    update(i,{'Status':'DETACH_REQUESTED','DetachRequestedAt':now()},expected='APPROVED',execution=execution)
    result=ASG_WRITE.detach_instances(InstanceIds=[TARGET],AutoScalingGroupName=GROUP,ShouldDecrementDesiredCapacity=False)
    evidence(i,'detach-request',{'incidentId':i,'target':TARGET,'shouldDecrementDesiredCapacity':False,'activities':result.get('Activities',[])})
    return {'incidentId':i,'status':'DETACH_REQUESTED'}

def check_detach(i,execution):
    rec=approved(i,execution,'DETACH_REQUESTED'); require((dt(now())-dt(rec['DetachRequestedAt'])).total_seconds()<600,'Detachment exceeded ten minutes'); a=asg(); instance(); h=health(); require(h.get(PEER)=='healthy','Surviving peer not healthy; review')
    ready=detached() and TARGET not in [x['InstanceId'] for x in a['Instances']]
    if ready:
        update(i,{'Status':'DETACHED','DetachedAt':now()},expected='DETACH_REQUESTED',execution=execution)
    return {'incidentId':i,'ready':ready,'targetHealth':h.get(TARGET,'not-registered')}

def isolate(i,execution):
    approved(i,execution,'DETACHED'); require(detached(),'Instance is still in ASG'); instance(); quarantine_config(); require(groups(interface())==[APP],'Original SG association changed'); update(i,{'Status':'QUARANTINE_REQUESTED','QuarantineRequestedAt':now()},expected='DETACHED',execution=execution)
    EC2_WRITE.modify_network_interface_attribute(NetworkInterfaceId=ENI,Groups=[Q]); return {'incidentId':i,'status':'QUARANTINE_REQUESTED'}

def verify_isolation(i,execution):
    approved(i,execution,'QUARANTINE_REQUESTED'); instance(); require(detached(),'Instance rejoined ASG'); quarantine_config(); actual=groups(interface()); require(actual==[Q],'Quarantine not exclusively attached'); stamp=now(); evidence(i,'quarantine',{'incidentId':i,'verifiedAt':stamp,'eni':ENI,'originalGroups':[APP],'observedGroups':actual,'ingress':'none','egress':'loopback only','limitation':'Configuration verification only; tracked connections, DNS resolver and existing credentials are not proven blocked.'}); update(i,{'Status':'QUARANTINE_CONFIGURED','QuarantineVerifiedAt':stamp},expected='QUARANTINE_REQUESTED',execution=execution); return {'incidentId':i,'status':'QUARANTINE_CONFIGURED','quarantineConfigurationVerified':True}

def snapshot(i,execution):
    approved(i,execution,'QUARANTINE_CONFIGURED'); require(detached() and groups(interface())==[Q],'No verified quarantine'); volume(); update(i,{'Status':'SNAPSHOT_REQUESTED','SnapshotRequestedAt':now()},expected='QUARANTINE_CONFIGURED',execution=execution)
    r=EC2_WRITE.create_snapshot(VolumeId=VOL,Description=f'AITS authorized EC2 drill evidence {i}',TagSpecifications=[{'ResourceType':'snapshot','Tags':[{'Key':'Project','Value':'AITS'},{'Key':'Purpose','Value':PURPOSE},{'Key':'IncidentId','Value':i}]}]); sid=r['SnapshotId']; update(i,{'Status':'WAITING_RECOVERY','SnapshotId':sid},expected='SNAPSHOT_REQUESTED',execution=execution); evidence(i,'snapshot-request',{'incidentId':i,'snapshotId':sid,'sourceVolume':VOL,'requestedAt':now(),'type':'EBS point-in-time disk snapshot; not memory acquisition'}); return {'incidentId':i,'snapshotId':sid,'status':'WAITING_RECOVERY'}

def completion(i,execution):
    rec=approved(i,execution,'WAITING_RECOVERY'); require((dt(now())-dt(rec['ApprovalReceivedAt'])).total_seconds()<1620,'Recovery polling exceeded 27 minutes'); require(detached() and groups(interface())==[Q] and quarantine_config(),'Quarantine configuration no longer matches'); a=asg(); h=health(); sid=rec['SnapshotId']; snaps=EC2.describe_snapshots(SnapshotIds=[sid],OwnerIds=[ACCOUNT])['Snapshots']; require(len(snaps)==1,'Snapshot unavailable'); s=snaps[0]; require(s['VolumeId']==VOL and s['Encrypted'] and s['State']!='error','Snapshot scope/encryption/state incorrect')
    members={x['InstanceId']:x for x in a['Instances']}; require(TARGET not in members,'Affected target still in ASG'); require(h.get(PEER)=='healthy' and PEER in members,'Baseline healthy peer no longer healthy; review')
    new=[x for x,y in members.items() if x not in (TARGET,PEER) and y['LifecycleState']=='InService' and y['HealthStatus']=='Healthy' and h.get(x)=='healthy']; healthy={x for x,y in h.items() if y=='healthy'}
    capacity_ok=(len(members)==2 and len(new)==1 and healthy=={PEER,new[0]} and TARGET not in h)
    ready=capacity_ok and s['State']=='completed'; result={'incidentId':i,'ready':ready,'desiredCapacity':a['DesiredCapacity'],'healthyTargets':sorted(healthy),'replacementInstanceId':new[0] if len(new)==1 else None,'snapshotId':sid,'snapshotState':s['State'],'quarantineConfigurationVerified':True,'targetDeregistered':TARGET not in h}
    if ready:
        stamp=now(); result.update({'status':'CAPACITY_RECOVERED','validatedAt':stamp,'observedApprovalToCapacityRecoverySeconds':int((dt(stamp)-dt(rec['ApprovalReceivedAt'])).total_seconds()),'observedFindingToCapacityRecoverySeconds':int((dt(stamp)-dt(rec['OccurredAt'])).total_seconds()),'interpretation':'ALB/ASG capacity and snapshot readiness verified; no proof of continuous application availability, no production RTO, no proof all connections or credentials blocked.'}); evidence(i,'recovery-validation',result); update(i,{'Status':'CAPACITY_RECOVERED','ValidatedAt':stamp,'ReplacementInstanceId':new[0],'SnapshotState':'completed','QuarantineConfigurationVerified':True,'ObservedApprovalToCapacityRecoverySeconds':result['observedApprovalToCapacityRecoverySeconds'],'ObservedFindingToCapacityRecoverySeconds':result['observedFindingToCapacityRecoverySeconds']},expected='WAITING_RECOVERY',execution=execution)
    return result

def fail(i,execution,failure):
    try:r=get(i)
    except ValueError:return {'recorded':False}
    if r.get('ResponseExecution')!=execution or r['Status']=='CAPACITY_RECOVERED':return {'recorded':False}
    evidence(i,'response-failure',{'incidentId':i,'failedAt':now(),'stage':r['Status'],'error':str(failure.get('Error','Unknown'))[:160],'operatorAction':'Do not rerun without reviewing real resource state.'}); update(i,{'Status':'RESPONSE_FAILED','FailureStage':r['Status'],'FailedAt':now()},expected=r['Status'],execution=execution); return {'recorded':True}

def handler(e,context):
    op=e.get('operation'); i=e.get('incidentId'); ex=e.get('execution')
    if MODE=='detect':
        if op=='register':return register(e['event'])
        if op=='notify':return notify(i)
        raise ValueError('Unsupported detection operation')
    require(MODE=='respond','Invalid function mode')
    if op=='approve':return approve(i,ex,e.get('approval'))
    if op=='fail':return fail(i,ex,e.get('failure',{}))
    funcs={'detach':request_detach,'check_detach':check_detach,'quarantine':isolate,'verify_quarantine':verify_isolation,'snapshot':snapshot,'check_completion':completion}
    require(op in funcs,'Unsupported response operation'); return funcs[op](i,ex)
