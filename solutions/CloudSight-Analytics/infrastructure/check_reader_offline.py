import os,sys,io,json,contextlib,re,types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
import cloudsight_access as a
acct='0'*12
principal=f'arn:aws:iam::{acct}:user/private-example'
role_arn=f'arn:aws:iam::{acct}:role/ReaderCheck'
sess_arn=f'arn:aws:sts::{acct}:assumed-role/ReaderCheck/CloudSightReadCheck'
main=f'arn:aws:cloudformation:{a.REGION}:{acct}:stack/{a.MAIN}/123'
temp=f'arn:aws:cloudformation:{a.REGION}:{acct}:stack/{a.TEMP}/321'
qids=['badababa-1234-1234-1234-123456789ab'+str(i) for i in (1,2)]
sql=[p.read_text().strip().rstrip(';') for p in sorted(Path('AITS-CloudSight-Phase02/queries').glob('*.sql'))[:2]]
assert [a.sql_hash(s) for s in sql]==list(a.SQL_HASH.values())
class Error(Exception):
 def __init__(self,code='AccessDenied',status=403):
    self.response={'Error':{'Code':code},'ResponseMetadata':{'HTTPStatusCode':status}}
    self.operation_name='S3Test'
    super().__init__('PRIVATE-IGNORE-ERROR')
class Cloud:
 def __init__(self,mode='normal',reader=False):
    self.mode=mode
    self.reader=reader
    self.created=self.removed=self.waited=False
    self.grants=[]
    self.count=0
 def client(self,name):
    assert name in ['sts','iam','s3','cloudformation','cloudwatch','glue','athena']
    return self
 def get_caller_identity(self):
    if self.reader:
        return dict(Account=acct,Arn=sess_arn if self.mode!='wrongrole' else principal)
    if self.mode=='assumed':
        return dict(Account=acct,Arn=f'arn:aws:sts::{acct}:assumed-role/Owner/Session',UserId='owner:Session')
    return dict(Account=acct,Arn=principal,UserId='owner')
 def get_role(self,RoleName):
    assert RoleName=='Owner'
    return dict(Role=dict(Arn=f'arn:aws:iam::{acct}:role/path/Owner',RoleId='owner'))
 def describe_stacks(self,StackName):
    assert StackName in [a.MAIN,temp]
    items={'WorkGroupName':a.WG,'DatabaseName':a.DB,'TableName':a.TABLE,'DataBucketName':'private-input','ResultsBucketName':'private-output'}
    if StackName==temp:items={'ReaderArn':role_arn}
    return dict(Stacks=[dict(StackName=a.MAIN if StackName==a.MAIN else a.TEMP,StackId=main if StackName==a.MAIN else temp,StackStatus='CREATE_COMPLETE',Outputs=[dict(OutputKey=k,OutputValue=v) for k,v in items.items()])])
 def get_work_group(self,WorkGroup):
    assert WorkGroup==a.WG
    return dict(WorkGroup=dict(Name=a.WG,State='ENABLED',Configuration=dict(EnforceWorkGroupConfiguration=True,PublishCloudWatchMetricsEnabled=True,BytesScannedCutoffPerQuery=10000000,ResultConfiguration=dict(OutputLocation='s3://private-output/results/'))))
 def list_query_executions(self,WorkGroup,MaxResults):
    assert not self.reader and WorkGroup==a.WG
    return dict(QueryExecutionIds=qids[:1] if self.mode=='noquery' else qids)
 def get_query_execution(self,QueryExecutionId):
    return dict(QueryExecution=dict(WorkGroup=a.WG,Status=dict(State='SUCCEEDED'),Query=sql[qids.index(QueryExecutionId)],ResultConfiguration=dict(OutputLocation='s3://private-output/results/'+QueryExecutionId+'.csv')))
 def get_table(self,CatalogId,DatabaseName,Name):
    assert self.reader and CatalogId==acct and Name==a.TABLE and DatabaseName==a.DB
    return dict(Table=dict(Name=Name,DatabaseName=DatabaseName))
 def get_object(self,Bucket,Key,Range,ExpectedBucketOwner):
    assert ExpectedBucketOwner==acct and Range=='bytes=0-0'
    self.count+=1
    if not self.reader and self.mode=='missing' and Key.startswith('quarantine/'):raise Error('NoSuchKey',404)
    if self.reader and 'arn:aws:s3:::'+Bucket+'/'+Key not in self.grants:
        if self.mode=='404':raise Error('NoSuchKey',404)
        if self.mode=='generic':raise Error('Forbidden',403)
        if self.mode!='leak':raise Error()
    return dict(ResponseMetadata=dict(HTTPStatusCode=206),Body=io.BytesIO(b'1'),ETag='tag' if self.reader or self.mode!='drift' or self.count<=6 else 'drift')
 def get_metric_statistics(self,**kw):
    if self.mode=='metric':raise Error()
    return dict(Datapoints=[dict(Sum=2)])
 def create_stack(self,**kw):
    assert not self.reader and kw['StackName']==a.TEMP and kw['Capabilities']==['CAPABILITY_IAM']
    if self.mode=='exists':raise Error('AlreadyExistsException',400)
    self.created=True
    body=json.loads(kw['TemplateBody'])
    assert list(body['Resources'])==['ReportReader']
    props=body['Resources']['ReportReader']['Properties']
    trust=props['AssumeRolePolicyDocument']['Statement'][0]
    assert trust['Principal']['AWS']==(f'arn:aws:iam::{acct}:role/path/Owner' if self.mode=='assumed' else principal)
    assert trust['Condition']['StringEquals']['aws:userid']==self.get_caller_identity()['UserId']
    rules=props['Policies'][0]['PolicyDocument']['Statement']
    assert [r['Action'] for r in rules]==['s3:GetObject','athena:GetWorkGroup','glue:GetTable']
    assert all('DateLessThan' in r['Condition'] for r in rules)
    self.grants=rules[0]['Resource']
    assert self.grants==['arn:aws:s3:::private-input/curated/batch_id=capture-v1/events.jsonl','arn:aws:s3:::private-output/results/'+qids[0]+'.csv']
    return dict(StackId=temp)
 def get_waiter(self,name):
    self.waiter=name
    return self
 def wait(self,StackName,WaiterConfig):
    assert StackName==temp
    if self.waiter=='stack_create_complete' and self.mode=='rollback':raise Error('WaiterError',400)
    if self.waiter=='stack_delete_complete':self.waited=True
 def assume_role(self,RoleArn,RoleSessionName,DurationSeconds):
    assert RoleArn==role_arn and DurationSeconds==900
    if self.mode=='sts':raise Error()
    return dict(Credentials=dict(AccessKeyId='PRIVATE-EXAMPLE',SecretAccessKey='PRIVATE-SECRET',SessionToken='PRIVATE-TOKEN'),AssumedRoleUser=dict(Arn=sess_arn))
 def factory(self,**kw):
    r=Cloud(self.mode,True)
    r.grants=self.grants
    return r
 def delete_stack(self,StackName,ClientRequestToken):
    assert StackName==temp and self.created and not self.reader
    if self.mode=='cleanup':raise Error()
    self.removed=True
for test in ['normal','assumed','check','metric','noquery','exists','missing','404','generic','wrongrole','leak','drift','sts','rollback','cleanup']:
    cf=Cloud(test)
    with patch.object(a.time,'sleep',lambda x:None), contextlib.redirect_stdout(io.StringIO()) as out:
        try:
            a.run(cf,cf.factory,test!='check')
            assert test in ('check','normal','metric','assumed')
        except (a.Review,Error) as e:
            assert test not in ('check','normal','metric','assumed')
            assert 'PRIVATE-' not in a.reason(e)
    log=out.getvalue()
    assert ('ACCESS VERIFIED' in log)==(test in ('normal','assumed','metric'))
    assert all(s not in log for s in ['arn:aws','PRIVATE-',acct,'private-input','private-output',*qids])
    assert cf.created==(test not in ('check','noquery','exists','missing'))
    assert (cf.removed and cf.waited)==(cf.created and test!='cleanup')
    assert ('CLEANUP UNCONFIRMED' in log)==(test=='cleanup')
    print(test, 'passed')
