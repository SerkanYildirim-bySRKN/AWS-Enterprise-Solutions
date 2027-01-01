import os, sys, types, unittest, json, copy, pathlib, yaml, importlib.util
from datetime import datetime, timezone
from unittest.mock import Mock
from decimal import Decimal
ENV={'ACCOUNT_ID':'111122223333','AWS_REGION':'us-east-1','TARGET':'i-0123456789abcdef0','PEER':'i-0123456789abcdef1','ENI':'eni-0123456789abcdef0','VOLUME':'vol-0123456789abcdef0','VPC':'vpc-0123456789abcdef0','APP_GROUP':'sg-0123456789abcdef0','QUARANTINE':'sg-0123456789abcdef1','ASG_NAME':'test-asg','ASG_ARN':'arn:aws:autoscaling:us-east-1:111122223333:autoScalingGroup:group:autoScalingGroupName/test-asg','TARGET_GROUP':'test-target-group','DETECTOR':'a'*32,'EVIDENCE_BUCKET':'test-bucket','TABLE':'test-table','OPERATIONS_TOPIC':'test-operations','SECURITY_TOPIC':'test-security','NOT_BEFORE':'2020-01-01T00:00:00Z','MODE':'detect'}
os.environ.update(ENV)
class ClientError(Exception):
 def __init__(self,code):self.response={'Error':{'Code':code}}
class Table:
 def __init__(self):self.data={}
 def get_item(self,Key,**kw):return {'Item':copy.deepcopy(self.data[Key['IncidentId']])} if Key['IncidentId'] in self.data else {}
 def put_item(self,Item,**kw):
  i=Item['IncidentId']
  if i in self.data:raise ClientError('ConditionalCheckFailedException')
  self.data[i]=copy.deepcopy(Item)
 def update_item(self,Key,UpdateExpression,ConditionExpression,ExpressionAttributeNames,ExpressionAttributeValues):
  row=self.data[Key['IncidentId']]; vals=ExpressionAttributeValues; names=ExpressionAttributeNames
  if ':expected' in vals and row['Status']!=vals[':expected']:raise ClientError('ConditionalCheckFailedException')
  if ':execution' in vals and row.get('ResponseExecution')!=vals[':execution']:raise ClientError('ConditionalCheckFailedException')
  for k,v in names.items():
   if k.startswith('#k'):row[v]=copy.deepcopy(vals[':v'+k[2:]])
clients={k:Mock() for k in ['ec2','autoscaling','guardduty','s3','sns','elbv2']}; table=Table()
boto=types.ModuleType('boto3'); boto.client=lambda name,**kw:clients[name]; boto.resource=lambda name:types.SimpleNamespace(Table=lambda n:table)
sys.modules['boto3']=boto; botocore=types.ModuleType('botocore'); sys.modules['botocore']=botocore; exc=types.ModuleType('botocore.exceptions');exc.ClientError=ClientError;sys.modules['botocore.exceptions']=exc; config=types.ModuleType('botocore.config');config.Config=lambda **kw:kw;sys.modules['botocore.config']=config
import handler as H
T,P,Q,A=H.TARGET,H.PEER,H.Q,H.APP; NEW='i-0123456789abcdef2'; I='EC2-'+'1'*16; X='execution-1'
def member(i):return {'InstanceId':i,'LifecycleState':'InService','HealthStatus':'Healthy'}
class Tests(unittest.TestCase):
 def setUp(self):
  table.data.clear()
  for c in clients.values():c.reset_mock(side_effect=True,return_value=True)
  self.finding={'Id':'b'*32,'AccountId':H.ACCOUNT,'Region':H.REGION,'Type':H.TYPE,'Severity':8.0,'CreatedAt':H.now(),'Resource':{'ResourceType':'Instance','InstanceDetails':{'InstanceId':T}},'Service':{'EventFirstSeen':H.now(),'Archived':False,'Action':{'ActionType':'DNS_REQUEST','DnsRequestAction':{'Domain':H.DOMAIN}}}}
  self.event={'source':'aws.guardduty','detail-type':'GuardDuty Finding','account':H.ACCOUNT,'region':H.REGION,'detail':{'id':'b'*32,'type':H.TYPE,'resource':{'resourceType':'Instance','instanceDetails':{'instanceId':T}}}}
  H.G.get_findings.return_value={'Findings':[self.finding]}; H.SNS.publish.side_effect=[{'MessageId':'ops'},{'MessageId':'security'}]
  self.x={'InstanceId':T,'VpcId':H.VPC,'State':{'Name':'running'},'NetworkInterfaces':[{'NetworkInterfaceId':H.ENI}],'BlockDeviceMappings':[{'Ebs':{'VolumeId':H.VOL}}]}; H.EC2.describe_instances.return_value={'Reservations':[{'Instances':[self.x]}]}
  self.eni={'VpcId':H.VPC,'Attachment':{'InstanceId':T},'Groups':[{'GroupId':A}]};H.EC2.describe_network_interfaces.return_value={'NetworkInterfaces':[self.eni]}
  H.EC2.describe_volumes.return_value={'Volumes':[{'Encrypted':True,'State':'in-use','Attachments':[{'InstanceId':T}]}]}
  H.EC2.describe_security_groups.return_value={'SecurityGroups':[{'GroupId':Q,'VpcId':H.VPC,'IpPermissions':[],'IpPermissionsEgress':[{'IpProtocol':'-1','IpRanges':[{'CidrIp':'127.0.0.1/32'}]}]}]}
  self.asg={'AutoScalingGroupARN':H.GROUP_ARN,'TargetGroupARNs':[H.TG],'DesiredCapacity':2,'MinSize':2,'MaxSize':6,'Instances':[member(T),member(P)]};H.ASG.describe_auto_scaling_groups.return_value={'AutoScalingGroups':[self.asg]}; H.ASG.detach_instances.return_value={'Activities':[]};H.ASG.describe_auto_scaling_instances.return_value={'AutoScalingInstances':[{'AutoScalingGroupName':H.GROUP}]}
  self.health({T:'healthy',P:'healthy'}); H.EC2.create_snapshot.return_value={'SnapshotId':'snap-123'}
  table.data[I]={'IncidentId':I,'InstanceId':T,'Status':'AWAITING_APPROVAL','OccurredAt':H.now()}
 def health(self,d): H.ELB.describe_target_health.return_value={'TargetHealthDescriptions':[{'Target':{'Id':i},'TargetHealth':{'State':s}} for i,s in d.items()]}
 def approve_detach(self):H.approve(I,X,H.APPROVAL);H.request_detach(I,X)
 def quarantine(self):
  self.approve_detach(); self.asg['Instances']=[member(P),member(NEW)];H.ASG.describe_auto_scaling_instances.return_value={'AutoScalingInstances':[]};self.health({P:'healthy',NEW:'initial'});self.assertTrue(H.check_detach(I,X)['ready']);H.isolate(I,X);self.eni['Groups']=[{'GroupId':Q}];H.verify_isolation(I,X)
 def test_canonical_register_notify_and_duplicate(self):
  result=H.register(self.event);self.assertFalse(result['duplicate']);i=result['incidentId'];self.assertEqual(H.notify(i)['status'],'AWAITING_APPROVAL');self.assertEqual(H.SNS.publish.call_count,2);self.assertTrue(H.register(self.event)['duplicate'])
 def test_wrong_finding_instance(self):
  self.finding['Resource']['InstanceDetails']['InstanceId']=P
  with self.assertRaises(ValueError):H.register(self.event)
 def test_wrong_domain_sample_and_old_finding(self):
  self.finding['Service']['Action']['DnsRequestAction']['Domain']='example.invalid'
  with self.assertRaises(ValueError):H.register(self.event)
  self.finding['Service']['Action']['DnsRequestAction']['Domain']=H.DOMAIN;self.finding['Service']['AdditionalInfo']={'Value':'{"sample":true}'}
  with self.assertRaises(ValueError):H.register(self.event)
  self.finding['Service'].pop('AdditionalInfo');self.finding['CreatedAt']='2019-01-01T00:00:00Z'
  with self.assertRaises(ValueError):H.register(self.event)
 def test_approval_wrong_and_peer_unhealthy(self):
  with self.assertRaises(ValueError):H.approve(I,X,'wrong')
  self.health({T:'healthy',P:'unhealthy'})
  with self.assertRaises(ValueError):H.approve(I,X,H.APPROVAL)
  H.ASG.detach_instances.assert_not_called()
 def test_changed_eni_volume_or_capacity_refused(self):
  self.x['NetworkInterfaces'].append({'NetworkInterfaceId':'other'})
  with self.assertRaises(ValueError):H.approve(I,X,H.APPROVAL)
  self.x['NetworkInterfaces'].pop();self.asg['DesiredCapacity']=3
  with self.assertRaises(ValueError):H.approve(I,X,H.APPROVAL)
 def test_detach_exact_and_wait(self):
  self.approve_detach(); H.ASG.detach_instances.assert_called_once_with(InstanceIds=[T],AutoScalingGroupName=H.GROUP,ShouldDecrementDesiredCapacity=False);self.assertFalse(H.check_detach(I,X)['ready']);H.EC2.modify_network_interface_attribute.assert_not_called()
  with self.assertRaises(ValueError):H.isolate(I,X)
 def test_quarantine_refuses_remaining_app_sg(self):
  self.approve_detach();self.asg['Instances']=[member(P),member(NEW)];H.ASG.describe_auto_scaling_instances.return_value={'AutoScalingInstances':[]};H.check_detach(I,X);H.isolate(I,X)
  with self.assertRaises(ValueError):H.verify_isolation(I,X)
  H.EC2.create_snapshot.assert_not_called()
 def test_successful_capacity_and_snapshot(self):
  self.quarantine();H.EC2.modify_network_interface_attribute.assert_called_once_with(NetworkInterfaceId=H.ENI,Groups=[Q]);H.snapshot(I,X);self.assertEqual(H.EC2.create_snapshot.call_args.kwargs['VolumeId'],H.VOL)
  H.EC2.describe_snapshots.return_value={'Snapshots':[{'VolumeId':H.VOL,'Encrypted':True,'State':'pending'}]};self.assertFalse(H.completion(I,X)['ready']);self.health({P:'healthy',NEW:'healthy'});self.assertFalse(H.completion(I,X)['ready']);H.EC2.describe_snapshots.return_value['Snapshots'][0]['State']='completed';r=H.completion(I,X);self.assertTrue(r['ready']);self.assertEqual(r['replacementInstanceId'],NEW);self.assertEqual(table.data[I]['Status'],'CAPACITY_RECOVERED')
 def test_wrong_execution_no_mutation(self):
  H.approve(I,X,H.APPROVAL)
  with self.assertRaises(ValueError):H.request_detach(I,'other')
  H.ASG.detach_instances.assert_not_called()
 def test_template_no_anchors_or_aliases(self):
  p=pathlib.Path(__file__).parent.parent.parent/'infrastructure'/'AITS-Resilience-EC2-Incident-Response-V1.1.yaml'
  invalid=(yaml.tokens.AnchorToken,yaml.tokens.AliasToken)
  self.assertFalse(any(isinstance(t,invalid) for t in yaml.scan(p.read_text())), 'CloudFormation YAML must not emit anchors or aliases')
 def test_template(self):
  p=pathlib.Path(__file__).parent.parent.parent/'infrastructure'/'AITS-Resilience-EC2-Incident-Response-V1.1.yaml';d=yaml.safe_load(p.read_text());self.assertLess(p.stat().st_size,51200); rs=d['Resources']; self.assertEqual(len(rs),16)
  for k in ['DetectionFunction','ResponseFunction']:compile(rs[k]['Properties']['Code']['ZipFile'],'index.py','exec')
  self.assertEqual(rs['FindingRule']['Properties']['Targets'][0]['Arn'],{'Ref':'DetectionWorkflow'});self.assertNotIn('Retry',rs['ResponseWorkflow']['Properties']['Definition']['States']['DetachAndReplace']);self.assertNotIn('Retry',rs['ResponseWorkflow']['Properties']['Definition']['States']['PreserveEncryptedSnapshot'])
  for k in ['DetectionWorkflow','ResponseWorkflow']:
   wf=rs[k]['Properties']['Definition']; states=wf['States']; self.assertIn(wf['StartAt'],states)
   for val in states.values():
    for n in [val.get('Next'),val.get('Default'),*[x.get('Next') for x in val.get('Choices',[])],*[x.get('Next') for x in val.get('Catch',[])]]:
     if n:self.assertIn(n,states)
if __name__=='__main__':unittest.main(verbosity=2)
