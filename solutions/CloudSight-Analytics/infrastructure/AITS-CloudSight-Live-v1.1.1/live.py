#!/usr/bin/env python3
"""Operator commands for the separate CloudSight live extension. CloudShell, us-east-1."""
import argparse
import json
import re
import time
from pathlib import Path
from build import ROOT, STACK, DASHBOARD, WORKGROUP, DATABASE, TABLE, KEY_PATTERN, text, render
import cloudsight_live_check as source
from cloudsight_live_check import check, Review, REGION, OPS, DR, NOTIFY, SIGHT, physical, pages

CHANGE='cloudsight-ticket-feed-v1'
START=dict(counts=dict(open=0,in_progress=2,resolved=3),recovery_ticket='resolved')
WAIT={'Delay':5,'MaxAttempts':100}


def key_id(session,cf,info,account):
    sse=info.get('SSEDescription') or {}
    key=sse.get('KMSMasterKeyArn') or ''
    kid=key.rsplit('/',1)[-1]
    check(sse.get('Status')=='ENABLED' and sse.get('SSEType')=='KMS'
          and re.fullmatch(KEY_PATTERN,kid)
          and key==f'arn:aws:kms:{REGION}:{account}:key/{kid}',
          'Ticket table key or encryption state changed')
    check(physical(cf,OPS,'DataKey','KMS::Key') in (key,kid),'CloudOps DataKey mismatch')
    meta=session.client('kms').describe_key(KeyId=key)['KeyMetadata']
    check(meta.get('Arn')==key and meta.get('KeyId')==kid and meta.get('KeyManager')=='CUSTOMER'
          and meta.get('KeyState')=='Enabled' and meta.get('KeyUsage')=='ENCRYPT_DECRYPT',
          'Check ticket key metadata')
    print('Ticket key | CloudOps DataKey matched | Customer managed | Enabled')
    return kid


def prepare(session,live=False,repair=False):
    check((ROOT/'cloudsight-live.json').read_bytes()==text().encode(),'Generated template differs from source')
    prev=source.local_file(Path.home()/source.BASE)
    check(prev.get('schema')==1 and prev.get('batch')=='capture-v1' and prev.get('baseline')==START
          and prev.get('report_sha256')==source.REPORT_DIGEST,'Check the original Phase 07 baseline')
    cf=session.client('cloudformation')
    name=physical(cf,OPS,'TicketsTable','DynamoDB::Table')
    registry=physical(cf,DR,'IncidentRegistry','DynamoDB::Table')
    info=session.client('dynamodb').describe_table(TableName=name)['Table']
    arn=info['TableArn']
    account=arn.split(':')[4]
    check(arn==f'arn:aws:dynamodb:{REGION}:{account}:table/{name}' and info['TableStatus']=='ACTIVE'
          and not info.get('Replicas') and not info.get('GlobalTableVersion'),'Expected single-Region ticket table')
    check(info.get('StreamSpecification',{}).get('StreamEnabled')
          and info['StreamSpecification']['StreamViewType']=='NEW_AND_OLD_IMAGES'
          and info['LatestStreamArn'].startswith(arn+'/stream/'),'Ticket stream or view changed')
    stream=info['LatestStreamArn']
    kid=key_id(session,cf,info,account)
    check(prev['receipt_sha256']==source.original(cf,session.client('s3'),account),'Original receipt changed')
    core,=cf.describe_stacks(StackName=SIGHT)['Stacks']
    outputs={o['OutputKey']:o['OutputValue'] for o in core['Outputs']}
    check(core['StackName']==SIGHT and core['StackStatus'] in ('CREATE_COMPLETE','UPDATE_COMPLETE')
          and outputs.get('DatabaseName')==DATABASE and outputs.get('WorkGroupName')==WORKGROUP,
          'Check CloudSight database and workgroup')
    mappings=pages(session.client('lambda'),'list_event_source_mappings',{'EventSourceArn':stream},
                   'EventSourceMappings','NextMarker','Marker')
    notify=pages(cf,'list_stack_resources',{'StackName':NOTIFY},'StackResourceSummaries')
    ids={x.get('PhysicalResourceId') for x in notify if x['ResourceType']=='AWS::Lambda::EventSourceMapping'}
    funcs={x.get('PhysicalResourceId') for x in notify if x['ResourceType']=='AWS::Lambda::Function'}
    connected=[m for m in mappings if m.get('State')=='Enabled' and
               (m.get('UUID') in ids or m['FunctionArn'].split(':function:')[-1].split(':')[0] in funcs)]
    pipes=pages(session.client('pipes'),'list_pipes',dict(SourcePrefix=stream),'Pipes')
    check(not any(x.get('Source')==stream for x in pipes) and len(connected)==1
          and len(mappings)==(2 if live else 1),'Stream consumers changed. Inspect before proceeding')
    if live:
        own=[m for m in mappings if m['FunctionArn'].endswith(':function:'+STACK+'-refresh')]
        check(len(own)==1 and own[0].get('UUID')==physical(cf,STACK,'TicketUpdates','Lambda::EventSourceMapping'),
              'Check CloudSight mapping identity')
        state=own[0].get('State')
        check(state=='Enabled' or (repair and state=='Disabled'),'Check live mapping state before testing')
        result=(own[0].get('LastProcessingResult') or '').lower()
        status='KMS issue reported' if 'kms' in result else ('OK' if result=='ok' else 'Check after ticket test')
        print('Live mapping |',state,'| Last poll |',status)
    print('Original capture: PASS | Notification mapping: ENABLED | Pipes: 0')
    print('Live baseline | Open 0 | In progress 2 | Resolved 3 | Linked ticket resolved')
    return cf,dict(TicketsName=name,IncidentsName=registry,StreamArn=stream,TicketKeyId=kid),account


def check_names(session):
    dashboards=pages(session.client('cloudwatch'),'list_dashboards',{'DashboardNamePrefix':DASHBOARD},'DashboardEntries')
    check(not any(x['DashboardName']==DASHBOARD for x in dashboards),'Dashboard name already in use')
    try:
        session.client('glue').get_table(DatabaseName=DATABASE,Name=TABLE)
    except Exception as exc:
        if getattr(exc,'response',{}).get('Error',{}).get('Code')!='EntityNotFoundException':
            raise
    else:
        raise Review('History table name already in use')


def inspect(cf,params):
    details=cf.describe_change_set(StackName=STACK,ChangeSetName=CHANGE)
    check(details['Status']=='CREATE_COMPLETE' and details['ExecutionStatus']=='AVAILABLE'
          and details['StackName']==STACK and not details.get('NextToken'),'Review change set state')
    check({p['ParameterKey']:p['ParameterValue'] for p in details['Parameters']}==params,
          'Source parameters changed')
    changes=[item['ResourceChange'] for item in details['Changes']]
    expected={k:v['Type'] for k,v in render()['Resources'].items()}
    check(len(changes)==len(expected) and all(c['Action']=='Add' for c in changes)
          and {c['LogicalResourceId']:c['ResourceType'] for c in changes}==expected,'Unexpected changes')
    body=cf.get_template(StackName=STACK,ChangeSetName=details['ChangeSetId'],TemplateStage='Original')['TemplateBody']
    if isinstance(body,str):
        body=json.loads(body)
    check(body==render(),'CloudFormation template mismatch')
    for key in sorted(expected):
        print(f'  Add  {key:19} {expected[key]}')
    return details['ChangeSetId']


def preview(session):
    cf,params,account=prepare(session)
    check_names(session)
    cf.validate_template(TemplateBody=text())
    print('Template: PASS | Preparing CREATE change set...',flush=True)
    cf.create_change_set(StackName=STACK,ChangeSetName=CHANGE,ChangeSetType='CREATE',
        Capabilities=['CAPABILITY_IAM'],TemplateBody=text(),Tags=[dict(Key='Project',Value='AITS-CloudSight-Live')],
        Parameters=[dict(ParameterKey=k,ParameterValue=v) for k,v in params.items()])
    try:
        cf.get_waiter('change_set_create_complete').wait(StackName=STACK,ChangeSetName=CHANGE,WaiterConfig=WAIT)
    except Exception:
        raise Review('CloudFormation preview incomplete. Inspect the live change set status privately') from None
    inspect(cf,params)
    print('PREVIEW VERIFIED | 11 additions | 0 changes | 0 deletions')
    print('No live resources deployed | Existing stream untouched')


def outputs(cf):
    stack,=cf.describe_stacks(StackName=STACK)['Stacks']
    check(stack['StackName']==STACK and stack['StackStatus'] in ('CREATE_COMPLETE','UPDATE_COMPLETE'),'Check live stack state')
    vals={x['OutputKey']:x['OutputValue'] for x in stack['Outputs']}
    check(vals['Writer']==STACK+'-refresh' and vals['Widget']=='customWidget-aits-cloudsight-live'
          and vals['LiveDashboard']==DASHBOARD,'Unexpected stack outputs')
    return vals


def invoke(session,function,payload):
    answer=session.client('lambda').invoke(FunctionName=function,InvocationType='RequestResponse',
                                          Payload=json.dumps(payload).encode())
    body=answer['Payload'].read(32769)
    check(len(body)<=32768 and answer['StatusCode']==200,'Invocation transport')
    data=json.loads(body)
    if answer.get('FunctionError'):
        code=data.get('errorMessage') if isinstance(data,dict) else None
        if code in ('SOURCE_SCHEMA','RECOVERY_SCOPE','TICKET_STATE','SOURCE_LIMIT','HISTORY_CONFLICT',
                    'RETRY_REFRESH','ClientError','ParamValidationError','EVENT_SOURCE'):
            raise Review('Processor error | '+code)
        raise Review('Check the live Lambda log group')
    return data


def verify(session):
    cf,params,acct=prepare(session,True)
    out=outputs(cf)
    s3=session.client('s3')
    db=session.resource('dynamodb')
    tickets=db.Table(params['TicketsName'])
    incidents=db.Table(params['IncidentsName'])
    for attempt in range(8):
        _,current=source.snapshot(tickets,incidents)
        obj=source.get(s3,out['LiveBucket'],acct,'state/current.json')
        row=json.loads(obj)
        expected={s+'_count':n for s,n in current['counts'].items()}
        expected.update(ticket_total=sum(current['counts'].values()),linked_state=current['recovery_ticket'])
        if all(row.get(k)==v for k,v in expected.items()):
            break
        time.sleep(3)
    else:
        raise Review('Live snapshot differs from source. Check the stream mapping and function errors')
    key='history/%010d.jsonl'%row['revision']
    check(source.get(s3,out['LiveBucket'],acct,key)==obj,'Snapshot history mismatch')
    html=invoke(session,out['Widget'],{'widgetContext':{}})
    check(isinstance(html,str) and 'AITS CLOUDSIGHT' in html and 'Revision '+str(row['revision']) in html,
          'Widget output needs review')
    dash=session.client('cloudwatch').get_dashboard(DashboardName=DASHBOARD)
    widget=json.loads(dash['DashboardBody'])['widgets'][0]
    check(widget['type']=='custom' and widget['properties']['endpoint'].endswith(':function:'+out['Widget']),
          'Dashboard widget endpoint mismatch')
    print('Live source    | '+source.status_line(current['counts']))
    print('Recovery link  |',current['recovery_ticket'],'| Revision',row['revision'],'| Trigger',row['refresh_source'])
    print('Snapshot time  |',row['observed_utc'])
    print('SNAPSHOT VERIFIED | CloudOps = S3 = history | Widget rendered')
    print('CloudWatch dashboard | '+DASHBOARD)


def deploy(session):
    cf,params,account=prepare(session)
    check_names(session)
    cid=inspect(cf,params)
    print('Executing the reviewed live stack...',flush=True)
    cf.execute_change_set(StackName=STACK,ChangeSetName=cid)
    cf.get_waiter('stack_create_complete').wait(StackName=STACK,WaiterConfig=WAIT)
    print('Live stack | CREATE_COMPLETE')
    invoke(session,outputs(cf)['Writer'],{'action':'seed'})
    verify(session)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step',choices=('preview','deploy','verify'))
    args=parser.parse_args()
    import boto3
    session=boto3.Session(region_name=REGION)
    print('AITS CloudSight | Live tickets | us-east-1 | '+args.step,flush=True)
    {'preview':preview,'deploy':deploy,'verify':verify}[args.step](session)


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit('REVIEW REQUIRED | '+source.safe_code(exc)) from None
