#!/usr/bin/env python3
"""AITS CloudSight | Live ticket writer | Read-only incident check | by SRKN

Run in AWS CloudShell. No Lambda invocation, record reads, policy edits, KMS
cryptographic calls or S3 downloads. Only allowlisted summaries go to stdout.
"""
import datetime as dt
import json
import time

REGION = 'us-east-1'
LIVE = 'aits-cloudsight-live'
OPS = 'aits-cloudops-enterprise'
WRITER = LIVE + '-refresh'


def safe(exc):
    code = getattr(exc, 'response', {}).get('Error', {}).get('Code', '')
    if code in {'AccessDenied', 'AccessDeniedException', 'ResourceNotFoundException',
                'NoSuchEntity', 'ThrottlingException', 'UnauthorizedOperation',
                'ValidationException', 'ValidationError', 'InvalidTimeRangeException',
                'ExpiredToken', 'InvalidClientTokenId', '403', '404', 'NoSuchBucket'}:
        return code
    return 'unavailable'


def check(ok):
    if not ok:
        raise ValueError('Unexpected deployment')


def role_event(event, role, account, table, key):
    """Return only a classification. Never print an event, identity or error message."""
    if (event.get('eventSource') != 'kms.amazonaws.com' or event.get('eventName') != 'Decrypt'
            or event.get('awsRegion') != REGION or event.get('recipientAccountId', account) != account):
        return None
    ident = event.get('userIdentity') or {}
    issuer = ((ident.get('sessionContext') or {}).get('sessionIssuer') or {}).get('arn')
    prefix = 'arn:aws:sts::' + account + ':assumed-role/' + role.split('/')[-1] + '/'
    if issuer != role and not (not issuer and str(ident.get('arn')).startswith(prefix)):
        return None
    err = event.get('errorCode') or ''
    if not err:
        return 'success'
    if 'accessdenied' not in err.lower():
        return 'other_error'
    req = event.get('requestParameters') or {}
    ctx = req.get('encryptionContext') or {}
    name = ctx.get('aws:dynamodb:tableName')
    sub = ctx.get('aws:dynamodb:subscriberId')
    if name == table and sub in (None, account):
        return 'table_denial'
    if name or (sub and sub != account):
        return 'other_denial'
    arns = {r.get('ARN') for r in event.get('resources') or []}
    if key and (key in arns or key == req.get('keyId') or key in (event.get('errorMessage') or '')):
        return 'key_denial'
    return 'unscoped_denial'


def trail(api, start, role, account, table, key):
    args = dict(LookupAttributes=[dict(AttributeKey='EventName', AttributeValue='Decrypt')],
                StartTime=start, MaxResults=50)
    marks = set()
    for page in range(20):
        if page:
            time.sleep(0.56)
        records = api.lookup_events(**args)
        for row in records['Events']:
            marks.add(role_event(json.loads(row['CloudTrailEvent']), role, account, table, key))
        if 'table_denial' in marks or not records.get('NextToken'):
            break
        args['NextToken'] = records['NextToken']
    else:
        print('CloudTrail | Search capped at 1,000 events')
    if 'table_denial' in marks:
        return 'DENIED | Writer + ticket table confirmed'
    if 'key_denial' in marks:
        return 'DENIED | Writer + ticket key matched | Table context absent'
    if 'unscoped_denial' in marks:
        return 'DENIED | Writer matched | Key and table unconfirmed'
    return 'No matching denial seen | Cause unconfirmed'


def simulate(iam, role, action, resource, context):
    ctx = [dict(ContextKeyName=k, ContextKeyValues=v if isinstance(v, list) else [v],
                ContextKeyType='stringList' if isinstance(v, list) else 'string')
           for k, v in context.items()]
    res = iam.simulate_principal_policy(PolicySourceArn=role, ActionNames=[action],
                                       ResourceArns=[resource], ContextEntries=ctx)
    d = res['EvaluationResults'][0]['EvalDecision']
    return d if d in ('allowed', 'implicitDeny', 'explicitDeny') else 'unknown'


def report(label, fn):
    try:
        value = fn()
    except Exception as exc:
        value = 'CHECK UNAVAILABLE | ' + safe(exc)
    print(label, '|', value, flush=True)


def mapping(api, uid):
    row = api.get_event_source_mapping(UUID=uid)
    check(row['FunctionArn'].endswith(':function:' + WRITER))
    state = row.get('State')
    result = (row.get('LastProcessingResult') or '').lower()
    tags = [('kms', 'KMS mentioned'), ('access denied', 'Access denied'),
            ('not authorized', 'Authorization error'), ('permission', 'Permission issue'),
            ('problem', 'Problem'), ('error', 'Error'), ('no records', 'No records')]
    outcome = next((msg for term, msg in tags if term in result),
                   'OK' if result == 'ok' else 'No conclusive result')
    return (state if state in ('Enabled', 'Disabled', 'Enabling', 'Disabling') else 'Other') + ' | ' + outcome


def snapshot(s3, bucket, account):
    try:
        s3.head_object(Bucket=bucket, Key='state/current.json', ExpectedBucketOwner=account)
        return 'Present'
    except Exception as exc:
        if safe(exc) == '404':
            return 'Missing (404)'
        raise


def run(session):
    print('AITS CloudSight | Live writer diagnosis | us-east-1 | Read only', flush=True)
    cf = session.client('cloudformation')
    stack, = cf.describe_stacks(StackName=LIVE)['Stacks']
    check(stack['StackName'] == LIVE and stack['StackStatus'] in ('CREATE_COMPLETE', 'UPDATE_COMPLETE'))
    out = {p['OutputKey']: p['OutputValue'] for p in stack['Outputs']}
    params = {p['ParameterKey']: p['ParameterValue'] for p in stack['Parameters']}
    account = stack['StackId'].split(':')[4]
    check(out['Writer'] == WRITER)
    print('Live stack |', stack['StackStatus'])
    def physical(name, logical):
        return cf.describe_stack_resource(StackName=name, LogicalResourceId=logical)['StackResourceDetail']['PhysicalResourceId']
    check(out['LiveBucket'] == physical(LIVE, 'LiveBucket'))
    table = physical(OPS, 'TicketsTable')
    check(table == params['TicketsName'])
    role = 'arn:aws:iam::' + account + ':role/' + physical(LIVE, 'WriterRole')
    report('Live mapping', lambda: mapping(session.client('lambda'), out['TicketUpdates']))
    report('S3 current snapshot', lambda: snapshot(session.client('s3'), out['LiveBucket'], account))
    info = session.client('dynamodb').describe_table(TableName=table)['Table']
    check(info['TableArn'] == 'arn:aws:dynamodb:' + REGION + ':' + account + ':table/' + table)
    key = (info.get('SSEDescription') or {}).get('KMSMasterKeyArn')
    print('Ticket table |', 'KMS key present' if key else 'No KMS key ARN reported')
    if key:
        report('CloudOps DataKey', lambda: 'MATCH' if physical(OPS, 'DataKey') in
               (key, key.split('/')[-1]) else 'DIFFERENT')
        report('Key ownership', lambda: 'Customer managed' if session.client('kms').describe_key(
            KeyId=key)['KeyMetadata']['KeyManager'] == 'CUSTOMER' else 'AWS managed')
    report('IAM simulation | ticket Scan', lambda: simulate(session.client('iam'), role,
           'dynamodb:Scan', info['TableArn'], {'dynamodb:Attributes': ['TicketID', 'TicketStatus'],
                                             'dynamodb:Select': 'SPECIFIC_ATTRIBUTES'}))
    if key:
        report('IAM simulation | kms:Decrypt', lambda: simulate(session.client('iam'), role, 'kms:Decrypt', key, {
            'kms:ViaService': 'dynamodb.' + REGION + '.amazonaws.com', 'kms:CallerAccount': account,
            'kms:EncryptionContext:aws:dynamodb:tableName': table,
            'kms:EncryptionContext:aws:dynamodb:subscriberId': account}))
    report('CloudTrail | kms:Decrypt', lambda: trail(session.client('cloudtrail'),
           stack['CreationTime'] - dt.timedelta(minutes=1), role, account, table, key))
    print('CHECK COMPLETE | No AWS writes | No Lambda invocation')


if __name__ == '__main__':
    try:
        import boto3
        run(boto3.Session(region_name=REGION))
    except Exception as exc:
        raise SystemExit('REVIEW REQUIRED | Deployment or metadata check | ' + safe(exc)) from None
