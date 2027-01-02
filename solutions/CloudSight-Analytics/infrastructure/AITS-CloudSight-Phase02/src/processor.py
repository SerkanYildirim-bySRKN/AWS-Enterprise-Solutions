"""AITS CloudSight v1 — standard-library transform and synchronous AWS Lambda handler."""
import datetime as dt
import hashlib
import json
import os
import re

MAX_BYTES = 1048576
SCHEMA = {
    'tickets': 'ticket_ref priority status created_utc updated_utc',
    'notifications': 'status created_utc updated_utc sent_utc',
    'documents': 'document_ref status outcome malware_scan attempt created_utc updated_utc completed_utc',
    'policies': 'scope protected_view document_ref verified',
    'classifications': 'classification matches checked_utc document_ref verified',
    'sentinel': 'status project provenance action notification first_seen_utc updated_utc',
    'document_recovery': 'status occurred_utc detected_utc notified_utc approved_utc validated_utc ticket_ref integrity_verified reported_occurrence_seconds',
    'ec2_recovery': 'status occurred_utc detected_utc notified_utc approved_utc validated_utc snapshot_state quarantine_verified reported_approval_seconds reported_occurrence_seconds',
    'alerts': 'at_utc action outcome publication'
}
STATUS = {
    'tickets': 'open in_progress resolved',
    'notifications': 'pending sent published processing failed succeeded completed skipped unknown',
    'documents': 'pending_upload queued processing completed failed',
    'sentinel': 'detected responding contained rejected review_required dry_run failed monitor_only',
    'document_recovery': 'registered detected awaiting_approval approved containing contained recovering restored local_recovered validation_failed response_failed',
    'ec2_recovery': 'registered detected awaiting_approval approved capacity_recovered validation_failed response_failed detached quarantine_configured waiting_recovery'
}
ENUM = {
    'priority': 'low medium high critical unknown',
    'outcome': 'pending_upload queued processing completed blocked validation_failed other_failure allowed denied metadata_allowed limited_metadata',
    'malware_scan': 'no_threats_found threats_found unsupported access_denied failed unknown',
    'scope': 'shared department unknown',
    'classification': 'confidential no_match unknown',
    'project': 'docflow sentinel unknown',
    'provenance': 'aws_finding simulated unverified_event unknown',
    'action': 'none restrict_version_read unknown original_preview text_preview protected_preview original_download result_export metadata_request',
    'notification': 'pending sent failed unknown',
    'snapshot_state': 'pending completed error unknown',
    'publication': 'published failed'
}
BOOL = {'verified','protected_view','integrity_verified','quarantine_verified'}
INT = {'attempt','matches','reported_occurrence_seconds','reported_approval_seconds',
       'approval_to_validation_ms','occurrence_to_validation_ms'}
RENAME = {'status':'source_status','action':'event_action','scope':'policy_scope','matches':'match_count'}
COLUMNS = {'record_id':'string','dataset':'string'}
for fields in SCHEMA.values():
    for field in fields.split():
        COLUMNS[RENAME.get(field,field)]='bigint' if field in INT else 'boolean' if field in BOOL else 'string'
COLUMNS.update(approval_to_validation_ms='bigint',occurrence_to_validation_ms='bigint')

def check(ok,code):
    if not ok:
        raise ValueError(code)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(obj):
    return (json.dumps(obj,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()

def unique(pairs):
    check(len(pairs)==len(dict(pairs)),'DUPLICATE_FIELD')
    return dict(pairs)

def decode(line):
    return json.loads(line.decode('utf-8'),object_pairs_hook=unique)

def time_utc(v):
    check(isinstance(v,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z',v),'UTC')
    return dt.datetime.fromisoformat(v[:-1]+'+00:00')

def convert(r):
    check(type(r) is dict and type(r.get('dataset')) is str,'DATASET')
    src=r['dataset']
    check(src in SCHEMA and set(r)=={'dataset','record_id',*SCHEMA[src].split()},'SCHEMA')
    prefix='alert' if src=='alerts' else src
    check(type(r['record_id']) is str and re.fullmatch(prefix+r'-[0-9]{3}',r['record_id']),'RECORD_ID')
    times={}
    for k in SCHEMA[src].split():
        v=r[k]
        if k.endswith('_utc'):
            if v is not None:
                times[k]=time_utc(v)
        elif k in BOOL:
            check(type(v) is bool or (k!='verified' and v is None),'FLAG')
        elif k in INT:
            check(v is None or (type(v) is int and 0<=v<=100000000),'NUMBER')
        elif k.endswith('_ref'):
            pat=r'd-\d{3}' if k=='document_ref' else r't-\d{3}'
            check((v is None and src not in ('tickets','documents')) or
                  (type(v) is str and re.fullmatch(pat,v)),'ALIAS')
        else:
            allowed=STATUS[src] if k=='status' else ENUM[k]
            check(type(v) is str and v in allowed.split(),'CATEGORY')
    if src=='documents':
        terminal=r['status']=='failed'
        check((terminal and r['outcome'] in ('blocked','validation_failed','other_failure')) or
              (not terminal and r['outcome']==r['status']),'DOCUMENT_STATE')
        check(r['outcome']!='blocked' or r['malware_scan']=='threats_found','BLOCK_REASON')
    if src in ('policies','classifications'):
        check(r['verified'] and r['document_ref'] is not None,'VERSION')
    if src=='classifications':
        check((r['classification']=='confidential' and (r['matches'] or 0)>0) or
              (r['classification']=='no_match' and r['matches']==0),'CLASSIFICATION')
    if src=='alerts':
        allowed={'metadata_request':('metadata_allowed','limited_metadata'),
                 'original_preview':('allowed','denied'),'text_preview':('allowed','denied'),
                 'protected_preview':('denied',),'original_download':('denied',),'result_export':('denied',)}
        check('at_utc' in times and r['outcome'] in allowed.get(r['action'],()),'ALERT')
    result={RENAME.get(k,k):v for k,v in r.items()}
    for start in ('created_utc','approved_utc','occurred_utc'):
        end='completed_utc' if start=='created_utc' else 'validated_utc'
        if start in times and end in times:
            delta=times[end]-times[start]
            check(delta.days>=0,'TIME_ORDER')
            if start!='created_utc':
                col='approval_to_validation_ms' if start=='approved_utc' else 'occurrence_to_validation_ms'
                result[col]=int(delta//dt.timedelta(milliseconds=1))
    return result

def transform(body):
    check(0<len(body)<=MAX_BYTES,'SIZE')
    lines=body.splitlines()
    check(0<len(lines)<=1000,'ROW_LIMIT')
    found={}
    rejected=[]
    duplicates=0
    for seq,line in enumerate(lines,1):
        try:
            row=convert(decode(line))
        except (UnicodeError,json.JSONDecodeError,RecursionError):
            rejected.append({'line':seq,'reason':'JSON'})
            continue
        except (ValueError,TypeError,OverflowError) as ex:
            reason=str(ex)
            rejected.append({'line':seq,'reason':reason if re.fullmatch(r'[A-Z_]{1,40}',reason) else 'INVALID'})
            continue
        key=row['record_id']
        if key in found:
            check(found[key]==row,'CONFLICTING_ID')
            duplicates+=1
        else:
            found[key]=row
    rows=list(found.values())
    counts=dict(input_rows=len(lines),accepted=len(rows),rejected=len(rejected),duplicates=duplicates)
    check(sum(counts[k] for k in ('accepted','rejected','duplicates'))==len(lines),'RECONCILIATION')
    return rows,rejected,counts

def save_once(s3,bucket,key,body):
    try:
        s3.put_object(Bucket=bucket,Key=key,Body=body,IfNoneMatch='*',ServerSideEncryption='AES256')
    except Exception as ex:
        code=getattr(ex,'response',{}).get('Error',{}).get('Code')
        if code not in ('PreconditionFailed','412'):
            raise
        old=s3.get_object(Bucket=bucket,Key=key)['Body'].read(len(body)+1)
        check(old==body,'IMMUTABLE_OUTPUT_CONFLICT')

def process(s3,bucket,event):
    check(type(event) is dict and set(event)=={'batch','sha256'},'REQUEST')
    batch=event['batch']
    check(type(batch) is str and re.fullmatch(r'[a-z][a-z0-9-]{2,63}',batch),'BATCH')
    check(type(event['sha256']) is str and re.fullmatch(r'[a-f0-9]{64}',event['sha256']),'DIGEST')
    body=s3.get_object(Bucket=bucket,Key='raw/'+batch+'/events.jsonl')['Body'].read(MAX_BYTES+1)
    check(digest(body)==event['sha256'],'INPUT_CHANGED')
    rows,bad,counts=transform(body)
    good=b''.join(encode(x) for x in rows)
    rejected=b''.join(encode(x) for x in bad)
    receipt=dict(schema_version=1,input_sha256=digest(body),curated_sha256=digest(good),
                 quarantine_sha256=digest(rejected),**counts)
    if rejected:
        save_once(s3,bucket,'quarantine/'+batch+'/reasons.jsonl',rejected)
    if rows:
        save_once(s3,bucket,'curated/batch_id='+batch+'/events.jsonl',good)
    save_once(s3,bucket,'receipts/'+batch+'.json',encode(receipt))
    return receipt

def handler(event,context):
    import boto3
    try:
        result=process(boto3.client('s3'),os.environ['DATA_BUCKET'],event)
        print(json.dumps({'event':'batch_complete',**{k:result[k] for k in ('input_rows','accepted','rejected','duplicates')}}))
        return result
    except Exception as ex:
        msg=str(ex)
        code=msg if isinstance(ex,ValueError) and re.fullmatch(r'[A-Z_]{1,40}',msg) else type(ex).__name__
        print(json.dumps({'event':'batch_failed','reason':code}))
        raise RuntimeError(code) from None
