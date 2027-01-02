#!/usr/bin/env python3
"""AITS CloudSight Analytics / Phase 06.01 / by SRKN

Run in AWS CloudShell with python3 -B cloudsight_controls.py --run.
The default is an offline fixture check. With --run, inspect both CloudSight
buckets and the capture-v1 receipt. Use only the existing CloudSight data
bucket and Lambda function for two isolated synthetic batches. A normal
run makes three synchronous invocations. One controlled CONFLICTING_ID
function error is expected. Do not rerun after an unexpected failure until
the summary is reviewed. No deletes, IAM updates, source reads or queries.

The two synthetic raw files, one curated file, one reasons file and one
receipt stay in the CloudSight data bucket for verification and cleanup.
The original dashboard uses an explicit batch_id = 'capture-v1' filter.
"""
import argparse
import base64
import hashlib
import json
import re

REGION = 'us-east-1'
STACK = 'aits-cloudsight-analytics'
DEMO = 'qa-replay-v1'
CONFLICT = 'qa-conflict-v1'
ORIGINAL = 'capture-v1'
PROTECT = ('BlockPublicAcls', 'IgnorePublicAcls', 'BlockPublicPolicy', 'RestrictPublicBuckets')


class Review(Exception):
    pass


def check(ok, label):
    if not ok:
        raise Review(label)


def encode(row):
    return (json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def keys(batch):
    return (f'raw/{batch}/events.jsonl', f'curated/batch_id={batch}/events.jsonl',
            f'quarantine/{batch}/reasons.jsonl', f'receipts/{batch}.json')


def fixtures():
    first = dict(dataset='tickets', record_id='tickets-901', ticket_ref='t-901',
                 priority='medium', status='open', created_utc=None, updated_utc=None)
    second = dict(first, record_id='tickets-902', ticket_ref='t-902', status='resolved')
    raw = encode(first) + encode(second) + encode(first) + b'{"invalid":\n'
    clash = encode(first) + encode(dict(first, status='resolved'))
    curated = b''
    for ticket in (first, second):
        result = ticket.copy()
        result['source_status'] = result.pop('status')
        curated += encode(result)
    reasons = encode({'line': 4, 'reason': 'JSON'})
    receipt = dict(schema_version=1, input_rows=4, accepted=2, duplicates=1, rejected=1,
                   input_sha256=digest(raw), curated_sha256=digest(curated),
                   quarantine_sha256=digest(reasons))
    check(len(raw.splitlines()) == 4 and len(curated.splitlines()) == 2, 'Local fixture')
    return dict(zip(keys(DEMO), [raw, curated, reasons, encode(receipt)])), {keys(CONFLICT)[0]: clash}


def security(s3, target):
    check(s3.get_bucket_policy_status(**target)['PolicyStatus']['IsPublic'] is False,
          'Bucket policy classified public')
    flags = s3.get_public_access_block(**target)['PublicAccessBlockConfiguration']
    check(all(flags.get(k) is True for k in PROTECT), 'Incomplete public access block')
    rules = s3.get_bucket_encryption(**target)['ServerSideEncryptionConfiguration']['Rules']
    check(any(x.get('ApplyServerSideEncryptionByDefault', {}).get('SSEAlgorithm') == 'AES256'
              for x in rules), 'Expected SSE-S3 default')
    policy = json.loads(s3.get_bucket_policy(**target)['Policy'])
    arn = 'arn:aws:s3:::' + target['Bucket']
    def many(v):
        return v if isinstance(v, list) else [v]
    def strict(rule):
        return (rule.get('Effect') == 'Deny' and rule.get('Principal') in ('*', {'AWS': '*'})
                and 's3:*' in many(rule.get('Action'))
                and {arn, arn + '/*'}.issubset(many(rule.get('Resource')))
                and rule.get('Condition') in ({'Bool': {'aws:SecureTransport': 'false'}},
                                              {'Bool': {'aws:SecureTransport': False}}))
    check(any(strict(s) for s in many(policy['Statement'])), 'Expected TLS policy on bucket and objects')


def resolve(session):
    cf, s3, fn = (session.client(k) for k in ('cloudformation', 's3', 'lambda'))
    stack, = cf.describe_stacks(StackName=STACK)['Stacks']
    arn = stack['StackId'].split(':', 5)
    check(stack['StackName'] == STACK and stack['StackStatus'] in ('CREATE_COMPLETE', 'UPDATE_COMPLETE')
          and arn[:4] == ['arn', 'aws', 'cloudformation', REGION] and re.fullmatch('[0-9]{12}', arn[4])
          and arn[5].startswith('stack/' + STACK + '/'), 'Stack identity or status')
    outputs = {x['OutputKey']: x['OutputValue'] for x in stack['Outputs']}
    name = outputs['FunctionName']
    data = dict(Bucket=outputs['DataBucketName'], ExpectedBucketOwner=arn[4])
    results = dict(Bucket=outputs['ResultsBucketName'], ExpectedBucketOwner=arn[4])
    check(data != results and name == STACK + '-batch', 'Unexpected output mapping')
    cfg = fn.get_function_configuration(FunctionName=name)
    check(cfg['FunctionArn'] == f'arn:aws:lambda:{REGION}:{arn[4]}:function:{name}'
          and cfg['State'] == 'Active' and cfg['Handler'] == 'index.handler'
          and cfg['Environment']['Variables']['DATA_BUCKET'] == data['Bucket'], 'Processor destination')
    security(s3, data)
    security(s3, results)
    print('2 buckets | Public access blocked | SSE-S3 | TLS policy: PASS')
    return s3, data, fn, name


def read(s3, target, k):
    obj = s3.get_object(**target, Key=k)
    stream = obj['Body']
    try:
        check(obj.get('ServerSideEncryption') == 'AES256', 'Object encryption')
        n = obj['ContentLength']
        check(0 < n <= 1048576, 'Object size')
        v = stream.read(n + 1)
        check(len(v) == n, 'Incomplete S3 response')
        return v
    finally:
        stream.close()


def inventory(s3, target, batch):
    raw, good, bad, receipt = keys(batch)
    objects = set()
    for prefix in [raw.rsplit('/', 1)[0]+'/', good.rsplit('/', 1)[0]+'/',
                   bad.rsplit('/', 1)[0]+'/', receipt]:
        result = s3.list_objects_v2(**target, Prefix=prefix, MaxKeys=3)
        check(not result.get('IsTruncated'), 'Unexpected objects in batch')
        objects.update(x['Key'] for x in result.get('Contents', []))
    return objects


def baseline(s3, target):
    raw, good, _, receipt = keys(ORIGINAL)
    check(inventory(s3, target, ORIGINAL) == {raw, good, receipt}, 'Capture object set')
    receipt_data = read(s3, target, receipt)
    summary = json.loads(receipt_data)
    check([summary[k] for k in ('input_rows', 'accepted', 'rejected', 'duplicates')] == [40, 40, 0, 0],
          'Capture counts')
    for k, field in [(raw, 'input_sha256'), (good, 'curated_sha256')]:
        body = read(s3, target, k)
        check(digest(body) == summary[field] and len(body.splitlines()) == 40, 'Capture integrity')
    return digest(receipt_data)


def inspect(s3, target, batch, expected, complete=False):
    observed = inventory(s3, target, batch)
    check(observed.issubset(expected), 'Unexpected output in test partition')
    check(not observed or keys(batch)[0] in observed, 'Output present without original test input')
    if complete or keys(batch)[3] in observed:
        check(observed == set(expected), 'Incomplete or unexpected test objects')
    for k in observed:
        check(read(s3, target, k) == expected[k], 'Test object mismatch. Retain for review')
    return observed


def stage(s3, target, batch, expected, seen):
    check(batch in (DEMO, CONFLICT), 'Test scope')
    k = keys(batch)[0]
    if k not in seen:
        value = expected[k]
        checksum = base64.b64encode(hashlib.sha256(value).digest()).decode()
        s3.put_object(**target, Key=k, Body=value, IfNoneMatch='*', ServerSideEncryption='AES256',
                      ContentType='application/x-ndjson', ChecksumSHA256=checksum)
    check(read(s3, target, k) == expected[k], 'Synthetic input mismatch')


def invoke(fn, name, batch, expected):
    check(batch in (DEMO, CONFLICT), 'Test invocation scope')
    event = dict(batch=batch, sha256=digest(expected[keys(batch)[0]]))
    reply = fn.invoke(FunctionName=name, InvocationType='RequestResponse', Payload=encode(event))
    stream = reply['Payload']
    try:
        payload = stream.read(32769)
    finally:
        stream.close()
    check(reply.get('StatusCode') == 200 and len(payload) <= 32768, 'Lambda transport')
    result = json.loads(payload)
    if batch == CONFLICT:
        check(reply.get('FunctionError') and result.get('errorType') == 'RuntimeError'
              and result.get('errorMessage') == 'CONFLICTING_ID', 'Expected conflict rejection was not confirmed')
    else:
        check(not reply.get('FunctionError'), 'Unexpected Lambda error for replay batch')
        check(encode(result) == expected[keys(batch)[3]], 'Receipt differs from expected counts or hashes')


def run(session):
    normal, conflict = fixtures()
    s3, location, fn, name = resolve(session)
    before = baseline(s3, location)
    a = inspect(s3, location, DEMO, normal)
    b = inspect(s3, location, CONFLICT, conflict)
    print('Original capture | 40 accepted | Checksums: PASS')
    stage(s3, location, DEMO, normal, a)
    for i in range(2):
        invoke(fn, name, DEMO, normal)
        inspect(s3, location, DEMO, normal, complete=True)
        if i == 0:
            print('Synthetic input 4 | Accepted 2 | Duplicate 1 | Rejected 1')
            print('Quarantine | Line 4, JSON reason only: PASS')
        else:
            print('Identical replay | Same curated bytes and receipt: PASS')
    stage(s3, location, CONFLICT, conflict, b)
    invoke(fn, name, CONFLICT, conflict)
    inspect(s3, location, CONFLICT, conflict, complete=True)
    print('Conflicting ID | Rejected without publishing outputs: PASS')
    check(baseline(s3, location) == before, 'Original capture receipt changed')
    print('CONTROLS VERIFIED | capture-v1 unchanged | 40 accepted')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Use two synthetic CloudSight test partitions in us-east-1')
    args = parser.parse_args()
    print('AITS CloudSight | Phase 06.01 | us-east-1')
    if not args.run:
        fixtures()
        print('Local fixtures ready | No AWS calls | Use --run for validation')
        return
    import boto3
    from botocore.config import Config
    session = boto3.Session(region_name=REGION)
    class Clients:
        def client(self, name):
            if name == 'lambda':
                return session.client(name, config=Config(read_timeout=75, retries={'total_max_attempts': 1}))
            return session.client(name)
    run(Clients())


if __name__ == '__main__':
    try:
        main()
    except Review as e:
        raise SystemExit('REVIEW REQUIRED | ' + str(e)) from None
    except Exception as e:
        code = str(getattr(e, 'response', {}).get('Error', {}).get('Code', type(e).__name__))
        op = str(getattr(e, 'operation_name', 'Validation'))
        notes = [x for x in (op, code) if re.fullmatch(r'[A-Za-z][A-Za-z0-9_.-]{0,55}|[0-9]{3}', x)]
        raise SystemExit('REVIEW REQUIRED | ' + ' | '.join(notes)) from None
