#!/usr/bin/env python3
"""AITS CloudSight Analytics | Phase 01 | by SRKN
Run in the AITS test account, AWS CloudShell: python3 cloudsight_capture.py
Only reads CloudFormation, DynamoDB and CloudWatch Logs in us-east-1.
Creates one private ZIP in the current directory. Nothing is sent to S3.
Run with --self-test for simulated checks with no AWS calls.
"""
import datetime as dt
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid
import zipfile
from collections import Counter

REGION = 'us-east-1'
DOC = 'docflow-enterprise'
LOG = '/aws/lambda/docflow-enterprise-api'
START = '2026-12-25T00:00:00Z'
END = '2026-12-29T00:00:00Z'
UTC = dt.timezone.utc
# Each definition contains the stack, logical name, primary key and projected non-key fields.
SPECS = {
    'tickets': ('aits-cloudops-enterprise', 'TicketsTable','TicketID',
                'TicketStatus Priority CreatedAt UpdatedAt'),
    'notifications': ('aits-cloudops-ticket-notifications','NotificationLedger','EventId',
                     'Status NotificationStatus status CreatedAt UpdatedAt SentAt'),
    'documents': (DOC,'Documents','documentId',
                  'versionId uploadKey sizeBytes status attempt createdAt updatedAt completedAt scanStatus failureCode'),
    'policies': (DOC,'DocumentAccessPolicies','documentId',
                 'versionId objectKey bucketName scope accessMode viewerGroup'),
    'classifications': (DOC,'MacieClassifications','documentId versionId',
                        'objectKey bucketName source resultStatus sizeClassified identifierName classification matchCount checkedAt'),
    'sentinel': ('sentinel-cloud-security','IncidentRegistry','IncidentId',
                 'Status MonitoredProject Provenance Action FirstSeen UpdatedAt NotificationStatus'),
    'document_recovery': ('aits-resilience-incident-response','IncidentRegistry','IncidentId',
                          'Status TicketId OccurredAt DetectedAt NotifiedAt ApprovalReceivedAt ValidatedAt IntegrityVerified ObservedLocalRecoverySeconds'),
    'ec2_recovery': ('aits-resilience-ec2-incident-response','Registry','IncidentId',
                     'Status OccurredAt DetectedAt NotifiedAt ApprovalReceivedAt ValidatedAt SnapshotState QuarantineConfigurationVerified ObservedApprovalToCapacityRecoverySeconds ObservedFindingToCapacityRecoverySeconds')
}
ACTIONS = {'ORIGINAL_PREVIEW':('ALLOWED','DENIED'),'TEXT_PREVIEW':('ALLOWED','DENIED'),
           'PROTECTED_PREVIEW':('DENIED',),'ORIGINAL_DOWNLOAD':('DENIED',),
           'RESULT_EXPORT':('DENIED',),'METADATA_REQUEST':('METADATA_ALLOWED','LIMITED_METADATA')}
PUB = {'confidential_alert_published':'published','confidential_alert_publish_failed':'failed'}
DEPTS = ('IT','Finance','HR')

class Check(Exception):
    pass

def require(test, code):
    if not test:
        raise Check(code)

def error_code(ex):
    if isinstance(ex, Check):
        return str(ex)
    # No raw service exceptions, payloads or account IDs go to output.
    code = getattr(ex, 'response', {}).get('Error',{}).get('Code')
    known = {'AccessDenied','AccessDeniedException','ValidationException','ResourceNotFoundException',
             'ExpiredTokenException','ThrottlingException','InvalidParameterException','ResourceNotFound'}
    return code if code in known else type(ex).__name__

def iso(d):
    return d.astimezone(UTC).isoformat().replace('+00:00','Z')

def now():
    return iso(dt.datetime.now(UTC))

def parse(v):
    if not isinstance(v,str):
        return None
    try:
        x=dt.datetime.fromisoformat(v.replace('Z','+00:00'))
        if x.utcoffset() is not None:
            return x.astimezone(UTC)
    except (ValueError,OverflowError):
        pass
    return None

def ts(v):
    d=parse(v)
    return iso(d) if d else None

def number(v):
    if type(v) in (int,Decimal) and 0<=v<=100000000 and int(v)==v:
        return int(v)
    return None

def flag(v):
    return v if type(v) is bool else None

def enum(v,choices):
    if isinstance(v,str):
        normalized=v.strip().lower().replace(' ','_').replace('-','_')
        if normalized in choices.split():
            return normalized
    return 'unknown'

def discovery(cf,stack):
    resources={}
    for page in cf.get_paginator('list_stack_resources').paginate(StackName=stack):
        for r in page['StackResourceSummaries']:
            if r.get('ResourceStatus') in ('CREATE_COMPLETE','UPDATE_COMPLETE','IMPORT_COMPLETE'):
                resources[r['LogicalResourceId']]=(r['ResourceType'],r.get('PhysicalResourceId'))
    return resources

def read_table(table,keys,fields):
    names={'#f'+str(i):n for i,n in enumerate((keys+' '+fields).split())}
    args=dict(ConsistentRead=True, ProjectionExpression=', '.join(names),
              ExpressionAttributeNames=names, ReturnConsumedCapacity='TOTAL')
    seen=set()
    records=[]
    capacity=0.0
    for _ in range(12):
        response=table.scan(Limit=min(25,101-len(records)), **args)
        capacity+=float(response.get('ConsumedCapacity',{}).get('CapacityUnits',0))
        for r in response['Items']:
            k=tuple(r.get(f) for f in keys.split())
            require(all(isinstance(x,str) and x for x in k),'unexpected_primary_key')
            require(k not in seen,'repeated_key_during_scan')
            seen.add(k)
            records.append(r)
            require(len(records)<=100,'table_limit_exceeded')
        cursor=response.get('LastEvaluatedKey')
        if not cursor:
            return records,capacity
        args['ExclusiveStartKey']=cursor
    raise Check('table_pagination_limit')

def clean_alerts(events,start,end):
    # Provider event bodies stay in memory. Use the request alert ID only for deduplication.
    by_id={}
    dropped=0
    duplicates=0
    for ev in events:
        try:
            obj=json.loads(ev['message'].strip())
            event=obj['event']
            action=obj['action']
            outcome=obj['outcome']
            key=obj['alertId']
            stamp=ev['timestamp']
            if (type(stamp) is not int or not start<=stamp<end or not isinstance(key,str)
                or not key.strip() or outcome not in ACTIONS[action] or event not in PUB):
                raise ValueError()
            val=(stamp,action.lower(),outcome.lower(),PUB[event])
        except (ValueError,KeyError,TypeError,AttributeError):
            dropped+=1
            continue
        if key in by_id:
            if by_id[key][1:]!=val[1:]:
                dropped+=1
                continue
            duplicates+=1
            val=min(val,by_id[key])
        by_id[key]=val
    rows=[dict(record_id='alert-%03d'%i,at_utc=iso(dt.datetime.fromtimestamp(t/1000,UTC)),
               action=a,outcome=o,publication=p)
          for i,(t,a,o,p) in enumerate(sorted(by_id.values()),1)]
    return rows,duplicates,dropped

def read_alerts(logs,group,cutoff):
    start=int(parse(START).timestamp()*1000)
    end=int(min(parse(END),parse(cutoff)).timestamp()*1000)
    require(end>start,'window_not_started')
    opts=dict(logGroupName=group,startTime=start,endTime=end-1,
              filterPattern='%confidential_alert_publish%',limit=100)
    events=[]
    tokens=set()
    for _ in range(50):
        page=logs.filter_log_events(**opts)
        events.extend(page['events'])
        require(len(events)<=500,'alert_limit_exceeded')
        token=page.get('nextToken')
        if not token:
            break
        require(token not in tokens,'repeated_log_cursor')
        tokens.add(token)
        opts['nextToken']=token
    else:
        raise Check('log_pagination_limit')
    rows,duplicates,dropped=clean_alerts(events,start,end)
    info=dict(start_utc=START,end_exclusive_utc=iso(dt.datetime.fromtimestamp(end/1000,UTC)),
              matches=len(events),duplicates=duplicates,rejected=dropped,kept=len(rows))
    require(len(rows)+duplicates+dropped==len(events),'alert_reconciliation')
    return rows,info

def normalize(raw,bucket):
    # Join approved keys in memory within this batch. Export anonymous, batch-local aliases.
    cooked={key:[] for key in raw}
    tickets={r['TicketID']:'t-%03d'%i for i,r in enumerate(raw.get('tickets',[]),1)}
    docs={r['documentId']:('d-%03d'%i,r) for i,r in enumerate(raw.get('documents',[]),1)}
    for name,rows in raw.items():
        for i,r in enumerate(rows,1):
            item={'record_id':name+'-%03d'%i}
            if name=='tickets':
                item.update(ticket_ref=tickets[r['TicketID']],
                            priority=enum(r.get('Priority'),'low medium high critical'),
                            status=enum(r.get('TicketStatus'),'open in_progress resolved'),
                            created_utc=ts(r.get('CreatedAt')),updated_utc=ts(r.get('UpdatedAt')))
            elif name=='notifications':
                # No delivery metric is inferred from a ledger entry.
                status=r.get('Status') or r.get('NotificationStatus') or r.get('status')
                item.update(status=enum(status,'pending sent published processing failed succeeded completed skipped'),
                            created_utc=ts(r.get('CreatedAt')),updated_utc=ts(r.get('UpdatedAt')),
                            sent_utc=ts(r.get('SentAt')))
            elif name=='documents':
                status=enum(r.get('status'),'pending_upload queued processing completed failed')
                scan=enum(r.get('scanStatus'),'no_threats_found threats_found unsupported access_denied failed')
                outcome=status
                if status=='failed':
                    if scan=='threats_found' and r.get('failureCode')=='MalwareDetected':
                        outcome='blocked'
                    elif r.get('failureCode')=='ValidationFailure':
                        outcome='validation_failed'
                    else:
                        outcome='other_failure'
                item.update(document_ref=docs[r['documentId']][0],status=status,outcome=outcome,
                            malware_scan=scan,attempt=number(r.get('attempt')),created_utc=ts(r.get('createdAt')),
                            updated_utc=ts(r.get('updatedAt')),completed_utc=ts(r.get('completedAt')))
            elif name in ('policies','classifications'):
                ref,d=docs.get(r['documentId'],(None,{}))
                version=r.get('versionId')
                key=r.get('objectKey')
                valid=bool(ref and bucket and bucket==r.get('bucketName') and isinstance(version,str)
                           and version and version!='null' and version==d.get('versionId')
                           and isinstance(key,str) and key.startswith('incoming/'+r['documentId']+'/')
                           and d.get('uploadKey')==key)
                if name=='classifications':
                    matches=number(r.get('matchCount'))
                    label=enum(r.get('classification'),'confidential no_match')
                    valid=bool(valid and r.get('source')=='AMAZON_MACIE'
                        and r.get('identifierName')=='AITS-Confidential-Identifier'
                        and r.get('resultStatus')=='COMPLETE'
                        and number(d.get('sizeBytes')) is not None
                        and number(r.get('sizeClassified'))==number(d.get('sizeBytes'))
                        and matches is not None and ((label=='confidential' and matches>0)
                                                      or (label=='no_match' and matches==0)))
                    item.update(classification=label if valid else 'unknown',
                                matches=matches if valid else None,checked_utc=ts(r.get('checkedAt')))
                else:
                    plain='accessMode' not in r and 'viewerGroup' not in r
                    protected=(r.get('accessMode')=='PROTECTED_VIEW' and r.get('scope')=='Shared'
                               and r.get('viewerGroup') in DEPTS)
                    valid=bool(valid and r.get('scope') in DEPTS+('Shared',) and (plain or protected))
                    item.update(scope=('shared' if r.get('scope')=='Shared' else 'department') if valid else 'unknown',
                                protected_view=protected if valid else None)
                item.update(document_ref=ref if valid else None,verified=valid)
            elif name=='sentinel':
                item.update(status=enum(r.get('Status'),'detected responding contained rejected review_required dry_run failed monitor_only'),
                            project=enum(r.get('MonitoredProject'),'docflow sentinel'),
                            provenance=enum(r.get('Provenance'),'aws_finding simulated unverified_event'),
                            action=enum(r.get('Action'),'none restrict_version_read'),
                            notification=enum(r.get('NotificationStatus'),'pending sent failed'),
                            first_seen_utc=ts(r.get('FirstSeen')),updated_utc=ts(r.get('UpdatedAt')))
            elif name in ('document_recovery','ec2_recovery'):
                item.update(status=enum(r.get('Status'),'registered detected awaiting_approval approved containing contained recovering restored local_recovered capacity_recovered validation_failed response_failed detached quarantine_configured waiting_recovery'))
                for source,field in [('OccurredAt','occurred'),('DetectedAt','detected'),('NotifiedAt','notified'),
                                     ('ApprovalReceivedAt','approved'),('ValidatedAt','validated')]:
                    item[field+'_utc']=ts(r.get(source))
                if name=='document_recovery':
                    item.update(ticket_ref=tickets.get(r.get('TicketId')),
                                integrity_verified=flag(r.get('IntegrityVerified')),
                                reported_occurrence_seconds=number(r.get('ObservedLocalRecoverySeconds')))
                else:
                    item.update(snapshot_state=enum(r.get('SnapshotState'),'pending completed error'),
                                quarantine_verified=flag(r.get('QuarantineConfigurationVerified')),
                                reported_approval_seconds=number(r.get('ObservedApprovalToCapacityRecoverySeconds')),
                                reported_occurrence_seconds=number(r.get('ObservedFindingToCapacityRecoverySeconds')))
            cooked[name].append(item)
    return cooked

def package(folder,batch,manifest,cooked):
    data={}
    for name,rows in cooked.items():
        content=''.join(json.dumps(r,sort_keys=True,separators=(',',':'))+'\n' for r in rows).encode()
        data[name+'.jsonl']=content
        manifest['sources'][name].update(rows=len(rows),sha256=hashlib.sha256(content).hexdigest())
    require(sum(map(len,data.values()))<=1048576,'batch_byte_limit')
    require(sum(len(v) for v in cooked.values())<=1000,'batch_record_limit')
    data['manifest.json']=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
    output=folder/('CloudSight-private-'+batch+'.zip')
    with output.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
            for key,content in data.items():
                z.writestr(key,content)
    with zipfile.ZipFile(output) as z:
        require(z.testzip() is None and all(z.read(k)==v for k,v in data.items()),'archive_check_failed')
    return output

def capture(session,folder):
    cf=session.client('cloudformation')
    ddb=session.resource('dynamodb')
    logs=session.client('logs')
    batch=dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:6]
    start=now()
    manifest=dict(schema_version=1,batch_id=batch,region=REGION,origin='aits_capture',
                  started_utc=start,sources={},issues=[])
    sources=manifest['sources']
    issues=manifest['issues']
    def review(name,code):
        issues.append(name+' / '+code)
    print('AITS CloudSight | read-only capture | '+REGION)
    stacks={}
    for stack in dict.fromkeys(s[0] for s in SPECS.values()):
        try:
            stacks[stack]=discovery(cf,stack)
        except Exception as e:
            review(stack,error_code(e))
    doc=stacks.get(DOC,{})
    bucket=doc.get('InputBucket',(None,None))[1]
    alerts=[]
    try:
        require(doc.get('ApiLogs')==('AWS::Logs::LogGroup',LOG),'api_log_mapping')
        alerts,info=read_alerts(logs,LOG,start)
        sources['alerts']=info
        if info['rejected']:
            review('alerts','unknown_or_conflicting_event')
        if not alerts:
            review('alerts','no_matching_events')
    except Exception as e:
        review('alerts',error_code(e))
    raw={}
    units=0.0
    for name,(stack,logical,keys,fields) in SPECS.items():
        try:
            kind,table=stacks.get(stack,{}).get(logical,(None,None))
            require(kind=='AWS::DynamoDB::Table' and table,'missing_table_mapping')
            before=now()
            records,used=read_table(ddb.Table(table),keys,fields)
            units+=used
            raw[name]=records
            sources[name]=dict(started_utc=before,finished_utc=now(),read_units=used)
            if not records:
                review(name,'empty_source')
        except Exception as e:
            review(name,error_code(e))
    cooked=normalize(raw,bucket)
    if 'alerts' in sources:
        cooked['alerts']=alerts
    for name in ('classifications','policies'):
        if any(not r['verified'] for r in cooked.get(name,[])):
            review(name,'verify_exact_version_or_schema')
    for name in ('tickets','documents','sentinel','document_recovery','ec2_recovery'):
        if any(r['status']=='unknown' for r in cooked.get(name,[])):
            review(name,'unrecognized_status')
    if any(r['ticket_ref'] is None for r in cooked.get('document_recovery',[])):
        review('document_recovery','ticket_not_matched')
    total=sum(len(rows) for rows in raw.values())
    manifest.update(finished_utc=now(),tables_captured=len(raw),dynamodb_rows=total,
                    status='REVIEW' if issues else 'CAPTURED')
    output=package(folder,batch,manifest,cooked)
    for name in SPECS:
        print('  %-23s %s' % (name, len(raw[name]) if name in raw else 'unavailable'))
    print('Tables read: %d/8 | rows: %d | read units: %.2f'%(len(raw),total,units))
    if 'tickets' in cooked:
        tickets=cooked['tickets']
        print('Ticket states:',dict(Counter(t['status'] for t in tickets)))
        print('Critical tickets created at EC31 time:',sum(t['priority']=='critical' and
              t['created_utc']=='2026-12-28T18:43:31Z' for t in tickets))
    if 'document_recovery' in cooked and 'tickets' in cooked:
        states={r['ticket_ref']:r['status'] for r in cooked['tickets']}
        print('Document recovery ticket:',[states.get(r['ticket_ref'],'unmatched') for r in cooked['document_recovery']])
    if 'documents' in cooked:
        print('Document outcomes:',dict(Counter(r['outcome'] for r in cooked['documents'])))
    if 'notifications' in cooked:
        print('Ledger status fields:',dict(Counter(r['status'] for r in cooked['notifications'])))
    if 'alerts' in sources:
        print('DocFlow publication events:',dict(Counter(r['publication'] for r in alerts)))
        print('Duplicate events:',sources['alerts']['duplicates'],'| excluded:',sources['alerts']['rejected'])
    for msg in issues:
        print('Review:',msg)
    print('Batch:',manifest['status'],'| ZIP integrity: PASS')
    print('Private file:',output.name)
    return 2 if issues else 0

def self_test():
    doc={'documentId':'test-doc','versionId':'test-v','uploadKey':'incoming/test-doc/private',
         'sizeBytes':100,'status':'FAILED','failureCode':'MalwareDetected','scanStatus':'THREATS_FOUND'}
    label=dict(documentId='test-doc',versionId='test-v',objectKey=doc['uploadKey'],bucketName='test-bucket',
               classification='NO_MATCH',matchCount=0,resultStatus='COMPLETE',sizeClassified=100,
               source='AMAZON_MACIE',identifierName='AITS-Confidential-Identifier')
    raw={'documents':[doc],'classifications':[label,dict(label,versionId='prior')],
         'tickets':[dict(TicketID='private',TicketStatus='In progress')],
         'document_recovery':[dict(TicketId='private')]}
    result=normalize(raw,'test-bucket')
    require(result['documents'][0]['outcome']=='blocked','malware')
    require(result['classifications'][0]['verified'] and not result['classifications'][1]['verified'],'versions')
    require(result['document_recovery'][0]['ticket_ref']==result['tickets'][0]['ticket_ref'],'join')
    require('private' not in json.dumps(result),'minimization')
    ev=dict(timestamp=10,message=json.dumps(dict(event='confidential_alert_published',
            alertId='private',action='ORIGINAL_DOWNLOAD',outcome='DENIED')))
    rows,dup,bad=clean_alerts([ev,ev,{}],0,11)
    require((len(rows),dup,bad)==(1,1,1) and 'private' not in json.dumps(rows),'events')

if __name__=='__main__':
    try:
        self_test()
        if sys.argv[1:]==['--self-test']:
            print('Offline checks passed. No AWS calls.')
        elif not sys.argv[1:]:
            import boto3
            os.umask(0o077)
            sys.exit(capture(boto3.Session(region_name=REGION),Path.cwd()))
        else:
            sys.exit('Usage: python3 cloudsight_capture.py [--self-test]')
    except Exception as exc:
        sys.exit('Review: '+error_code(exc)+'. Use only a ZIP with a printed integrity PASS.')
