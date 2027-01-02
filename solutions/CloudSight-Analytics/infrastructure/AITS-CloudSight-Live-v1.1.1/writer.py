"""Live ticket snapshots. A stream record signals a refresh, never a count increment."""
import datetime
import json
import os
import time

LATEST='state/current.json'
STATUS=('open','in_progress','resolved')
FIELDS=('revision','observed_utc','open_count','in_progress_count','resolved_count',
        'ticket_total','linked_state','refresh_source')


def guard(test, code):
    if not test:
        raise ValueError(code)


def encode(row):
    return (json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode()


def error(exc):
    return getattr(exc,'response',{}).get('Error',{}).get('Code','')


def read_table(db, name, key, attribute):
    result={}
    params=dict(TableName=name,ConsistentRead=True,Limit=25,Select='SPECIFIC_ATTRIBUTES',
                ProjectionExpression='#k,#v',ExpressionAttributeNames={'#k':key,'#v':attribute})
    for _ in range(8):
        reply=db.scan(**params)
        for row in reply['Items']:
            k=row.get(key,{}).get('S')
            v=row.get(attribute,{}).get('S')
            guard(k and v and k not in result,'SOURCE_SCHEMA')
            result[k]=v
            guard(len(result)<=100,'SOURCE_LIMIT')
        if not reply.get('LastEvaluatedKey'):
            return result
        params['ExclusiveStartKey']=reply['LastEvaluatedKey']
    raise ValueError('PAGE_LIMIT')


def sample(db,env):
    tickets=read_table(db,env['TICKETS'],'TicketID','TicketStatus')
    recoveries=read_table(db,env['INCIDENTS'],'IncidentId','TicketId')
    guard(len(recoveries)==1,'RECOVERY_SCOPE')
    return tickets,next(iter(recoveries.values()))


def calculate(db,env):
    before=sample(db,env)
    after=sample(db,env)
    guard(before==after,'SOURCE_MOVED')
    tickets,link=after
    states={key:value.strip().lower().replace(' ','_') for key,value in tickets.items()}
    guard(set(states.values()).issubset(STATUS),'TICKET_STATE')
    counts={s+'_count':sum(v==s for v in states.values()) for s in STATUS}
    return dict(ticket_total=len(states),linked_state=states.get(link,'unmatched'),**counts)


def read_current(s3,bucket):
    try:
        res=s3.get_object(Bucket=bucket,Key=LATEST)
    except Exception as exc:
        if error(exc) in ('NoSuchKey','404'):
            return None,None
        raise
    raw=res['Body'].read(4097)
    guard(len(raw)<=4096,'STATE_SIZE')
    row=json.loads(raw)
    guard(set(row)==set(FIELDS) and type(row['revision'])==int and 0<row['revision']<10**10,'STATE_SCHEMA')
    return row,res['ETag']


def persist(s3,bucket,row):
    # One object per revision. A replay or interrupted call repairs the same revision.
    body=encode(row)
    key='history/%010d.jsonl'%row['revision']
    try:
        s3.put_object(Bucket=bucket,Key=key,Body=body,IfNoneMatch='*',
                      ContentType='application/x-ndjson',ServerSideEncryption='AES256')
    except Exception as exc:
        if error(exc) not in ('PreconditionFailed','412'):
            raise
        old=s3.get_object(Bucket=bucket,Key=key)['Body'].read(len(body)+1)
        guard(old==body,'HISTORY_CONFLICT')


def refresh(s3,db,env,event):
    if event=={'action':'seed'}:
        source='seed'
    else:
        records=event.get('Records') if isinstance(event,dict) else None
        guard(isinstance(records,list) and records and
              all(x.get('eventSource')=='aws:dynamodb' and x.get('eventSourceARN')==env['STREAM']
                  and x.get('eventName') in ('INSERT','MODIFY','REMOVE') for x in records),'EVENT_SOURCE')
        source='stream'
    bucket=env['BUCKET']
    for attempt in range(5):
        current,etag=read_current(s3,bucket)
        try:
            summary=calculate(db,env)
        except ValueError as exc:
            if str(exc)!='SOURCE_MOVED':
                raise
            time.sleep(.2*(attempt+1))
            continue
        if current:
            persist(s3,bucket,current)
            if all(current[k]==v for k,v in summary.items()):
                return dict(changed=False,**current)
        row=dict(revision=current['revision']+1 if current else 1,refresh_source=source,
                 observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z'),
                 **summary)
        condition={'IfMatch':etag} if current else {'IfNoneMatch':'*'}
        try:
            s3.put_object(Bucket=bucket,Key=LATEST,Body=encode(row),ServerSideEncryption='AES256',
                          ContentType='application/json',**condition)
        except Exception as exc:
            if error(exc) not in ('PreconditionFailed','ConditionalRequestConflict','409','412'):
                raise
            time.sleep(.1*(attempt+1))
            continue
        persist(s3,bucket,row)
        return dict(changed=True,**row)
    raise ValueError('RETRY_REFRESH')


def handler(event,context):
    import boto3
    try:
        response=refresh(boto3.client('s3'),boto3.client('dynamodb'),os.environ,event)
        print(json.dumps(dict(event='refresh',changed=response['changed'],revision=response['revision'])))
        return response
    except Exception as exc:
        safe=str(exc) if isinstance(exc,ValueError) and str(exc).replace('_','').isalpha() and str(exc).isupper() else type(exc).__name__
        raise RuntimeError(safe) from None
