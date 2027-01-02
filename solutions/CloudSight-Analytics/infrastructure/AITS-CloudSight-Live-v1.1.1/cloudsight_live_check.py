#!/usr/bin/env python3
"""AITS CloudSight Analytics | Phase 07.01 | by SRKN
AWS CloudShell in us-east-1. --baseline saves an aggregate checkpoint in the
home directory. --compare reports later deltas without replacing that file.
No AWS writes, new infrastructure, subscriptions or Athena queries. The
inventory covers Lambda event source mappings and EventBridge Pipes only.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re

REGION='us-east-1'
OPS='aits-cloudops-enterprise'
DR='aits-resilience-incident-response'
NOTIFY='aits-cloudops-ticket-notifications'
SIGHT='aits-cloudsight-analytics'
BATCH='capture-v1'
REPORT_DIGEST='6ea91a2a71958d9206c16bf9ece17781fed41e2551752ba0e244a901536761ec'
STATES=('open','in_progress','resolved')
EXPECTED={'open':1,'in_progress':2,'resolved':2}
BASE='CloudSight-before.json'


class Review(Exception):
    pass


def check(ok,why):
    if not ok:
        raise Review(why)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')


def safe_code(exc):
    if isinstance(exc,Review):
        return str(exc)
    code=str(getattr(exc,'response',{}).get('Error',{}).get('Code',type(exc).__name__))
    op=str(getattr(exc,'operation_name','Check'))
    return ' / '.join(v for v in (op,code) if re.fullmatch(r'[A-Za-z][A-Za-z0-9._-]{0,55}|[0-9]{3}',v))


def physical(cf,stack,logical,kind):
    r=cf.describe_stack_resource(StackName=stack,LogicalResourceId=logical)['StackResourceDetail']
    check(r['ResourceType']=='AWS::'+kind and r['LogicalResourceId']==logical
          and r['ResourceStatus'] in ('CREATE_COMPLETE','UPDATE_COMPLETE'), 'Review source resource state')
    return r['PhysicalResourceId']


def get(s3,bucket,owner,key):
    res=s3.get_object(Bucket=bucket,ExpectedBucketOwner=owner,Key=key)
    try:
        n=res['ContentLength']
        check(0<n<=1048576 and res.get('ServerSideEncryption')=='AES256','Review S3 size or encryption')
        body=res['Body'].read(n+1)
        check(len(body)==n,'Incomplete S3 response')
        return body
    finally:
        res['Body'].close()


def original(cf,s3,acct):
    bucket=physical(cf,SIGHT,'DataBucket','S3::Bucket')
    raw_receipt=get(s3,bucket,acct,'receipts/'+BATCH+'.json')
    receipt=json.loads(raw_receipt)
    check([receipt[k] for k in ('input_rows','accepted','rejected','duplicates')]==[40,40,0,0],
          'CloudSight receipt does not match the verified run')
    body=get(s3,bucket,acct,'curated/batch_id='+BATCH+'/events.jsonl')
    check(digest(body)==receipt['curated_sha256'],'Curated digest mismatch')
    rows=[json.loads(line) for line in body.splitlines()]
    check(len(rows)==40 and len({r['dataset'] for r in rows})==9,'Capture dataset count changed')
    tickets=[row for row in rows if row['dataset']=='tickets']
    refs={row['ticket_ref']:row['source_status'] for row in tickets}
    links=[row['ticket_ref'] for row in rows if row['dataset']=='document_recovery']
    check(len(refs)==len(tickets)==5 and Counter(refs.values())==EXPECTED and len(links)==1
          and refs.get(links[0])=='in_progress','Capture ticket totals or link changed')
    return digest(raw_receipt)


def scan(table,fields,key):
    names={'#f'+str(i):f for i,f in enumerate(fields)}
    options=dict(ProjectionExpression=', '.join(names),ExpressionAttributeNames=names,
                 ConsistentRead=True,Limit=25,ReturnConsumedCapacity='TOTAL')
    rows={}
    for _ in range(8):
        page=table.scan(**options)
        for r in page['Items']:
            ident=r.get(key)
            check(isinstance(ident,str) and ident and ident not in rows,'Source changed during read')
            rows[ident]=r
            check(len(rows)<=100,'Read bound exceeded')
        if not page.get('LastEvaluatedKey'):
            return rows
        options['ExclusiveStartKey']=page['LastEvaluatedKey']
    raise Review('Read page limit reached')


def snapshot(tickets,incidents):
    rows=scan(tickets,('TicketID','TicketStatus','UpdatedAt'),'TicketID')
    links=scan(incidents,('IncidentId','TicketId'),'IncidentId')
    check(len(links)==1,'Expected one document recovery incident')
    ticket=next(iter(links.values())).get('TicketId')
    check(ticket and ticket in rows,'Recovery ticket reference needs review')
    states={k:str(row.get('TicketStatus','')).strip().lower().replace(' ','_') for k,row in rows.items()}
    check(all(s in STATES for s in states.values()),'Unexpected ticket state')
    counts=Counter(states.values())
    return (rows,links),{'counts':{k:counts[k] for k in STATES},'recovery_ticket':states[ticket]}


def pages(api,method,request,items,token='NextToken',marker='NextToken'):
    found=[]
    for _ in range(12):
        reply=getattr(api,method)(**request)
        found.extend(reply.get(items,[]))
        if not reply.get(token):
            return found
        request[marker]=reply[token]
    raise Review('Inventory page limit')


def stream_inventory(session,cf,table):
    spec=table.get('StreamSpecification') or {}
    stream=table.get('LatestStreamArn') if spec.get('StreamEnabled') else None
    print('Table topology:', 'replicated' if table.get('Replicas') or table.get('GlobalTableVersion') else 'single Region')
    if not spec.get('StreamEnabled'):
        print('Ticket stream: DISABLED | No configuration changes made')
        return
    check(stream and stream.startswith(table['TableArn']+'/stream/'),'Stream mapping not available')
    print('Ticket stream: ENABLED |',spec.get('StreamViewType','unknown'))
    try:
        mappings=pages(session.client('lambda'),'list_event_source_mappings',
                       {'EventSourceArn':stream},'EventSourceMappings','NextMarker','Marker')
        active=[m for m in mappings if m.get('State')=='Enabled']
        print('Lambda mappings:',len(mappings),'| enabled:',len(active))
        if active:
            res=pages(cf,'list_stack_resources',{'StackName':NOTIFY},'StackResourceSummaries')
            ids={r.get('PhysicalResourceId') for r in res if r.get('ResourceType')=='AWS::Lambda::EventSourceMapping'}
            funcs={r.get('PhysicalResourceId') for r in res if r.get('ResourceType')=='AWS::Lambda::Function'}
            matches=sum(bool(m.get('UUID') and m['UUID'] in ids)
                        or m.get('FunctionArn','').split(':function:')[-1].split(':')[0] in funcs for m in active)
            print('Enabled mappings linked to ticket notifications:',matches)
    except Exception as exc:
        print('Lambda or notification mapping: UNCONFIRMED |',safe_code(exc))
    try:
        pipes=pages(session.client('pipes'),'list_pipes',dict(SourcePrefix=stream),'Pipes')
        pipes=[p for p in pipes if p.get('Source')==stream]
        print('EventBridge Pipes:',len(pipes),'| running:',sum(p.get('CurrentState')=='RUNNING' for p in pipes))
    except Exception as exc:
        print('EventBridge Pipes: UNCONFIRMED |',safe_code(exc))


def status_line(counts):
    return 'Open {open} | In progress {in_progress} | Resolved {resolved}'.format(**counts)


def local_file(path):
    check(path.is_file() and not path.is_symlink() and path.stat().st_size<=1048576,'Check local checkpoint file')
    return json.loads(path.read_bytes())


def run(session,folder,compare=False):
    print('AITS CloudSight | Live readiness | us-east-1')
    cf=session.client('cloudformation')
    ddb=session.resource('dynamodb')
    name=physical(cf,OPS,'TicketsTable','DynamoDB::Table')
    registry=physical(cf,DR,'IncidentRegistry','DynamoDB::Table')
    info=session.client('dynamodb').describe_table(TableName=name)['Table']
    arn=info['TableArn'].split(':',5)
    check(arn[:4]==['arn','aws','dynamodb',REGION] and re.fullmatch('[0-9]{12}',arn[4])
          and arn[5]=='table/'+name and info['TableStatus']=='ACTIVE','Unexpected CloudOps table')
    check(info['KeySchema']==[{'AttributeName':'TicketID','KeyType':'HASH'}],'Unexpected CloudOps key')
    receipt=original(cf,session.client('s3'),arn[4])
    print('capture-v1 | 40 rows | 9 datasets | Receipt and curated checksum: PASS')
    print('Verified report |',status_line(EXPECTED))
    report=folder/'CloudSight-aggregates.json'
    if report.exists():
        check(digest(canonical(local_file(report)))==REPORT_DIGEST,'Original aggregate file differs from dashboard')
        print('Saved Athena report matches dashboard: PASS')
    else:
        print('Local aggregate absent | Reference verified from S3')
    stream_inventory(session,cf,info)
    t,dr=ddb.Table(name),ddb.Table(registry)
    first,now=snapshot(t,dr)
    second,again=snapshot(t,dr)
    check(first==second and now==again,'Sources moved during verification. Repeat when stable')
    print('Current CloudOps |',status_line(now['counts']))
    print('Recovery-linked ticket:',now['recovery_ticket'],'| Two matching reads: PASS')
    path=folder/BASE
    if path.exists() or path.is_symlink():
        saved=local_file(path)
        check(saved.get('batch')==BATCH and saved.get('schema')==1
              and saved.get('receipt_sha256')==receipt and saved.get('report_sha256')==REPORT_DIGEST,
              'Existing checkpoint belongs to a different capture')
        prior=saved['baseline']
        check(set(prior.get('counts',{}))==set(STATES) and all(type(v) is int and 0<=v<=100 for v in prior['counts'].values())
              and prior.get('recovery_ticket') in STATES,'Check existing baseline')
        print('Preserved before |',status_line(prior['counts']))
        print('Delta | Open {:+d} | In progress {:+d} | Resolved {:+d}'.format(
              *(now['counts'][k]-prior['counts'][k] for k in STATES)))
        if prior!=now:
            print('Recovery ticket |',prior['recovery_ticket'],'to',now['recovery_ticket'])
        print('BASELINE RETAINED | Existing file unchanged')
    else:
        check(not compare,'No baseline found. Use --baseline first')
        output=dict(schema=1,batch=BATCH,observed_utc=stamp(),receipt_sha256=receipt,
                    report_sha256=REPORT_DIGEST,baseline=now)
        with path.open('x',encoding='utf-8') as handle:
            os.fchmod(handle.fileno(),0o600)
            json.dump(output,handle,sort_keys=True,indent=2)
            handle.write('\n')
        check(local_file(path)==output,'Local verification failed')
        print('BASELINE SAVED | CloudSight-before.json | No AWS writes')
    if now['counts']!=EXPECTED or now['recovery_ticket']!='in_progress':
        print('Current source differs from capture-v1. Keep the original report.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    flags=parser.add_mutually_exclusive_group(required=True)
    flags.add_argument('--baseline',action='store_true',help='Save local before-state once or compare with it')
    flags.add_argument('--compare',action='store_true',help='Check changes without creating local files')
    args=parser.parse_args()
    try:
        import boto3
        run(boto3.Session(region_name=REGION),Path.home(),args.compare)
    except Exception as exc:
        raise SystemExit('REVIEW REQUIRED | '+safe_code(exc)) from None
