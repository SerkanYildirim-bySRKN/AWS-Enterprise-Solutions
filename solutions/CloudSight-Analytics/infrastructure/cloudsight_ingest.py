#!/usr/bin/env python3
"""AITS CloudSight Analytics | Phase 03 | by SRKN

AWS CloudShell, us-east-1. Keep the original Phase 02 folder and the Phase 01
capture ZIP in your home directory. Run python3 -B cloudsight_ingest.py --ingest
to write the minimized capture to the stack's data bucket and invoke the batch
processor. Use --verify for an independent read-only check of a completed run.
A run without either flag checks local files only. No Athena queries are issued.

If an invocation is interrupted, use --verify first. Running --ingest again on
the same input is safe and invokes the processor again. If objects differ,
stop and retain them for review. This tool never deletes or replaces objects.
"""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import sys

REGION = 'us-east-1'
STACK = 'aits-cloudsight-analytics'
BATCH = 'capture-v1'
RAW = f'raw/{BATCH}/events.jsonl'
CURATED = f'curated/batch_id={BATCH}/events.jsonl'
RECEIPT = f'receipts/{BATCH}.json'
PREFIXES = (RAW.rsplit('/', 1)[0] + '/', CURATED.rsplit('/', 1)[0] + '/',
            f'quarantine/{BATCH}/', RECEIPT)
BASELINE = {
    'verify.py': '841cd4c11839a8f32b0478cd7092c41857947ba4c1e81b44c9be17ac50f58bd2',
    'src/processor.py': '020617be7fbd8eb4e461a486b34cbb71f8c35d3e72bbf2a69373628adf9fb34b',
    'build.py': 'e7b166edbc9a12357c550dc37c111c359483e69c5fdd7bb771d513d97f1b8d19',
    'cloudsight.yaml': '12ac56843d3b99e68d95d8abb9de67aa3fb383263002fececa771ef5c5cda172'
}
COUNTS = dict(input_rows=40, accepted=40, rejected=0, duplicates=0)


class Stop(Exception):
    """Only fixed, safe messages for the operator."""


def require(ok, message):
    if not ok:
        raise Stop(message)


def prepare():
    root = Path.home() / 'AITS-CloudSight-Phase02'
    for name, expected in BASELINE.items():
        path = root / name
        require(path.is_file() and not path.is_symlink(), 'Missing original Phase 02 files')
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                'Phase 02 files differ from the validated release')
    sys.path.insert(0, str(root))
    import verify
    from src import processor as p
    verify.template()
    body, _ = verify.load(verify.choose())
    rows, rejected, counts = p.transform(body)
    require(counts == COUNTS and not rejected, 'Unexpected input counts')
    good = b''.join(p.encode(r) for r in rows)
    expected = dict(schema_version=1, input_sha256=p.digest(body),
                    curated_sha256=p.digest(good), quarantine_sha256=p.digest(b''), **counts)
    return p, {RAW: body, CURATED: good, RECEIPT: p.encode(expected)}


def target(cf, s3, fn):
    stack, = cf.describe_stacks(StackName=STACK)['Stacks']
    arn = stack['StackId'].split(':', 5)
    require(stack['StackName'] == STACK and arn[:4] == ['arn', 'aws', 'cloudformation', REGION]
            and re.fullmatch(r'[0-9]{12}', arn[4]) and arn[5].startswith('stack/' + STACK + '/')
            and stack['StackStatus'] in ('CREATE_COMPLETE', 'UPDATE_COMPLETE'),
            'Check stack name, region and status')
    outputs = {o['OutputKey']: o['OutputValue'] for o in stack['Outputs']}
    bucket, function = outputs['DataBucketName'], outputs['FunctionName']
    require(bucket and bucket != outputs['ResultsBucketName'] and function == STACK + '-batch',
            'Unexpected stack outputs')
    location = dict(Bucket=bucket, ExpectedBucketOwner=arn[4])
    protection = s3.get_public_access_block(**location)['PublicAccessBlockConfiguration']
    require(all(protection.get(k) is True for k in
                ('BlockPublicAcls', 'IgnorePublicAcls', 'BlockPublicPolicy', 'RestrictPublicBuckets')),
            'Data bucket public access protection is incomplete')
    config = fn.get_function_configuration(FunctionName=function)
    require(config['FunctionArn'] == f'arn:aws:lambda:{REGION}:{arn[4]}:function:{function}'
            and config['State'] == 'Active' and config['Handler'] == 'index.handler'
            and config['Environment']['Variables']['DATA_BUCKET'] == bucket,
            'Check Lambda state, handler and data bucket')
    return location, function


def check_object(s3, location, key, expected):
    result = s3.get_object(**location, Key=key)
    stream = result['Body']
    try:
        require(result.get('ServerSideEncryption') == 'AES256', 'Unexpected S3 encryption')
        require(result.get('ContentLength') == len(expected)
                and stream.read(len(expected) + 1) == expected,
                'Object differs from the expected ' + key.split('/')[0] + ' content')
    finally:
        stream.close()


def inspect_batch(s3, location, objects, complete=False):
    seen = set()
    for prefix in PREFIXES:
        page = s3.list_objects_v2(**location, Prefix=prefix, MaxKeys=3)
        require(not page.get('IsTruncated'), 'Unexpected objects in batch')
        seen.update(o['Key'] for o in page.get('Contents', []))
    require(seen.issubset(objects), 'Unexpected batch or quarantine object')
    require(not seen or RAW in seen, 'Outputs exist without input')
    if complete or RECEIPT in seen:
        require(seen == set(objects), 'Incomplete batch. Check the receipt and processing status')
    for key in objects:
        if key in seen:
            check_object(s3, location, key, objects[key])
    return seen


def ingest(p, objects, cf, s3, fn, write):
    location, function = target(cf, s3, fn)
    print('Stack, data bucket controls and Lambda target: PASS')
    if write:
        seen = inspect_batch(s3, location, objects)
        if RAW not in seen:
            sha = base64.b64encode(hashlib.sha256(objects[RAW]).digest()).decode('ascii')
            s3.put_object(**location, Key=RAW, Body=objects[RAW], IfNoneMatch='*',
                          ServerSideEncryption='AES256', ChecksumSHA256=sha,
                          ContentType='application/x-ndjson')
            check_object(s3, location, RAW, objects[RAW])
            print('S3 input: CREATED AND VERIFIED')
        else:
            print('S3 input: IDENTICAL COPY REUSED')
        event = dict(batch=BATCH, sha256=p.digest(objects[RAW]))
        result = fn.invoke(FunctionName=function, InvocationType='RequestResponse',
                           Payload=p.encode(event))
        stream = result['Payload']
        try:
            raw = stream.read(8193)
        finally:
            stream.close()
        require(result.get('StatusCode') == 200, 'Unexpected Lambda invocation status')
        if result.get('FunctionError'):
            reason = 'FunctionError'
            try:
                msg = p.decode(raw).get('errorMessage')
                if msg in ('AccessDenied', 'NoSuchKey', 'INPUT_CHANGED', 'IMMUTABLE_OUTPUT_CONFLICT',
                           'CONFLICTING_ID', 'ParamValidationError', 'PreconditionFailed', 'SIZE'):
                    reason = msg
            except Exception:
                pass
            raise Stop('Lambda failed | ' + reason)
        require(len(raw) <= 8192 and p.encode(p.decode(raw)) == objects[RECEIPT],
                'Lambda response differs from the local calculation')
        print('Lambda response matches expected receipt: PASS')
    inspect_batch(s3, location, objects, complete=True)
    actual = p.decode(objects[RECEIPT])
    print('S3 input, curated data and receipt: VERIFIED')
    print('Input {input_rows} | Accepted {accepted} | Rejected {rejected} | Duplicates {duplicates}'.format(**actual))
    print('9 datasets | 33 table records + 7 DocFlow publication events')
    print('INGESTION VERIFIED | capture-v1 | Ready for Athena')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--ingest', action='store_true', help='Create or reuse input, invoke Lambda and verify')
    mode.add_argument('--verify', action='store_true', help='Read back existing objects without invoking Lambda')
    args = parser.parse_args()
    print('AITS CloudSight | Phase 03 | ' + REGION + ' | ' + BATCH)
    p, objects = prepare()
    print('Local archive, checksums and 40 records: PASS')
    if not (args.ingest or args.verify):
        print('LOCAL ONLY | No AWS calls. Use --ingest to process the batch.')
        return
    import boto3
    from botocore.config import Config
    session = boto3.Session(region_name=REGION)
    # Do not automatically repeat an invocation after an ambiguous network error.
    config = Config(read_timeout=75, retries={'total_max_attempts': 1})
    ingest(p, objects, session.client('cloudformation'), session.client('s3'),
           session.client('lambda', config=config), args.ingest)


def summary(error):
    if isinstance(error, Stop):
        return str(error)
    if type(error) is ValueError:
        tb = error.__traceback__
        while tb and tb.tb_next:
            tb = tb.tb_next
        if tb and tb.tb_frame.f_code.co_name == 'check':
            return str(error)
    response = getattr(error, 'response', {})
    code = str(response.get('Error', {}).get('Code', type(error).__name__))
    operation = getattr(error, 'operation_name', None)
    if not re.fullmatch(r'[A-Za-z][a-zA-Z0-9_.-]{0,60}|[0-9]{3}', code):
        code = 'ServiceError'
    if operation in ('GetPublicAccessBlock', 'DescribeStacks', 'GetFunctionConfiguration',
                     'ListObjectsV2', 'PutObject', 'GetObject', 'Invoke'):
        return operation + ' | ' + code
    return code


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit('REVIEW REQUIRED | ' + summary(exc)) from None
