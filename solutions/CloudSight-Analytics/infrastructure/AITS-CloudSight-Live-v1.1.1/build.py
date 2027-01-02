"""Render the standalone CloudFormation template. No external dependencies."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
STACK='aits-cloudsight-live'
DASHBOARD='AITS-CloudSight-Live'
DATABASE='aits_cloudsight_analytics'
TABLE='ticket_snapshots'
WORKGROUP='aits-cloudsight-analytics-wg'
KEY_PATTERN='(?:[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}|mrk-[a-f0-9]{32})'


def ref(x): return {'Ref':x}
def sub(x): return {'Fn::Sub':x}
def arn(x): return {'Fn::GetAtt':[x,'Arn']}
def res(kind,**props): return {'Type':'AWS::'+kind,'Properties':props}
def allow(ops,resource,**kw):
    return dict(Effect='Allow',Action=ops,Resource=resource,**kw)
def role(stmts):
    trust=dict(Version='2012-10-17',Statement=[dict(Effect='Allow',Action='sts:AssumeRole',
                                                    Principal={'Service':'lambda.amazonaws.com'})])
    return res('IAM::Role',AssumeRolePolicyDocument=trust,Policies=[dict(PolicyName='CloudSightLive',
               PolicyDocument=dict(Version='2012-10-17',Statement=stmts))])


def render():
    resources={}
    resources['LiveBucket']=res('S3::Bucket',
        OwnershipControls={'Rules':[{'ObjectOwnership':'BucketOwnerEnforced'}]},
        BucketEncryption={'ServerSideEncryptionConfiguration':[{'ServerSideEncryptionByDefault':{'SSEAlgorithm':'AES256'}}]},
        PublicAccessBlockConfiguration=dict(BlockPublicAcls=True,BlockPublicPolicy=True,
                                           IgnorePublicAcls=True,RestrictPublicBuckets=True),
        Tags=[dict(Key='Project',Value='AITS-CloudSight-Live')])
    resources['SecureTransport']=res('S3::BucketPolicy',Bucket=ref('LiveBucket'),PolicyDocument={
        'Version':'2012-10-17','Statement':[dict(Effect='Deny',Principal='*',Action='s3:*',
          Resource=[arn('LiveBucket'),sub('${LiveBucket.Arn}/*')],
          Condition={'Bool':{'aws:SecureTransport':'false'}})]})
    writer=[allow(['dynamodb:DescribeStream','dynamodb:GetRecords','dynamodb:GetShardIterator','dynamodb:ListStreams'],
                   ref('StreamArn')),
            allow('s3:ListBucket',arn('LiveBucket')),
            allow(['s3:GetObject','s3:PutObject'],[sub('${LiveBucket.Arn}/state/current.json'),sub('${LiveBucket.Arn}/history/*.jsonl')])]
    for name,fields in [('TicketsName',['TicketID','TicketStatus']),('IncidentsName',['IncidentId','TicketId'])]:
        writer.append(allow('dynamodb:Scan',sub('arn:${AWS::Partition}:dynamodb:${AWS::Region}:${AWS::AccountId}:table/${'+name+'}'),
                    Condition={'ForAllValues:StringEquals':{'dynamodb:Attributes':fields},
                               'StringEquals':{'dynamodb:Select':'SPECIFIC_ATTRIBUTES'}}))
    writer.append(allow('kms:Decrypt',sub('arn:${AWS::Partition}:kms:${AWS::Region}:${AWS::AccountId}:key/${TicketKeyId}'),
        Sid='ReadCloudOpsTicketKeyThroughDynamoDB',
        Condition={'StringEquals':{
           'kms:ViaService':sub('dynamodb.${AWS::Region}.amazonaws.com'),
           'kms:CallerAccount':ref('AWS::AccountId'),
           'kms:EncryptionContext:aws:dynamodb:tableName':ref('TicketsName'),
           'kms:EncryptionContext:aws:dynamodb:subscriberId':ref('AWS::AccountId')}}))
    reader=[allow('s3:GetObject',sub('${LiveBucket.Arn}/state/current.json'))]
    for label,name,policy,file in [('Writer',STACK+'-refresh',writer,'writer.py'),
                                   ('Widget','customWidget-aits-cloudsight-live',reader,'widget.py')]:
        resources[label+'Logs']=res('Logs::LogGroup',LogGroupName='/aws/lambda/'+name,RetentionInDays=7)
        resources[label+'Role']=role(policy+[allow(['logs:CreateLogStream','logs:PutLogEvents'],arn(label+'Logs'))])
        env={'BUCKET':ref('LiveBucket')}
        if label=='Writer':
            env.update(TICKETS=ref('TicketsName'),INCIDENTS=ref('IncidentsName'),STREAM=ref('StreamArn'))
        resources[label]=res('Lambda::Function',FunctionName=name,Runtime='python3.13',Handler='index.handler',
             Role=arn(label+'Role'),MemorySize=256,Timeout=45 if label=='Writer' else 10,
             Environment={'Variables':env},Code={'ZipFile':(ROOT/file).read_text(encoding='utf8')})
        resources[label]['DependsOn']='SecureTransport'
    resources['TicketUpdates']=res('Lambda::EventSourceMapping',FunctionName=ref('Writer'),EventSourceArn=ref('StreamArn'),
         Enabled=True,StartingPosition='TRIM_HORIZON',BatchSize=100,MaximumBatchingWindowInSeconds=1,
         MaximumRetryAttempts=5,ParallelizationFactor=1)
    names=['revision','observed_utc','open_count','in_progress_count','resolved_count','ticket_total','linked_state','refresh_source']
    columns=[{'Name':k,'Type':'string' if k in ['observed_utc','linked_state','refresh_source'] else 'bigint'} for k in names]
    storage=dict(Location=sub('s3://${LiveBucket}/history/'),Columns=columns,
         InputFormat='org.apache.hadoop.mapred.TextInputFormat',
         OutputFormat='org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat',
         SerdeInfo={'SerializationLibrary':'org.apache.hive.hcatalog.data.JsonSerDe'})
    resources['TicketHistory']=res('Glue::Table',CatalogId=ref('AWS::AccountId'),DatabaseName=DATABASE,
          TableInput=dict(Name=TABLE,TableType='EXTERNAL_TABLE',Parameters={'classification':'json','EXTERNAL':'TRUE'},
                          PartitionKeys=[],StorageDescriptor=storage))
    widgets=[dict(type='custom',x=0,y=0,width=24,height=12,
             properties=dict(title='CloudOps  /  Ticket status',endpoint='${Widget.Arn}',
                             updateOn=dict(refresh=True,resize=True,timeRange=False),params={}))]
    for x,title,metric,stat in [(0,'Refresh function errors','Errors','Sum'),(12,'Stream processing delay (ms)','IteratorAge','Maximum')]:
        widgets.append(dict(type='metric',x=x,y=12,width=12,height=5,
                       properties=dict(title=title,region='us-east-1',view='timeSeries',stat=stat,period=60,
                       metrics=[['AWS/Lambda',metric,'FunctionName','${Writer}']])))
    resources['LiveDashboard']=res('CloudWatch::Dashboard',DashboardName=DASHBOARD,
        DashboardBody=sub(json.dumps({'start':'-PT1H','widgets':widgets},separators=(',',':'))))
    params={k:{'Type':'String'} for k in ('TicketsName','IncidentsName','StreamArn')}
    params['TicketKeyId']=dict(Type='String',AllowedPattern=KEY_PATTERN,
                               Description='Customer managed key ID verified against the CloudOps ticket table')
    return dict(AWSTemplateFormatVersion='2010-09-09',Description='AITS CloudSight live ticket reporting and aggregate history',
        Parameters=params,Resources=resources,
        Outputs={k:{'Value':ref(k)} for k in ('Writer','Widget','LiveBucket','TicketUpdates','LiveDashboard')})


def text():
    s=json.dumps(render(),indent=2)+'\n'
    if len(s.encode())>51200: raise ValueError('Template is too large')
    return s


if __name__=='__main__':
    (ROOT/'cloudsight-live.json').write_bytes(text().encode())
