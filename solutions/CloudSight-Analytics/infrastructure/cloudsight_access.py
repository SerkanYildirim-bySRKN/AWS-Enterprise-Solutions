#!/usr/bin/env python3
"""AITS CloudSight Analytics | Phase 06.02 | by SRKN

CloudShell in us-east-1, in the AITS account. Use --check for read-only
discovery, --run to also create and remove a separate one-role validation
stack. The main CloudSight stack, source applications, and S3 objects stay
unchanged. No SQL is submitted. No local or static credentials are used.

The reporting role can inspect the CloudSight workgroup and table and read
two exact objects. It cannot start queries or modify data. Trust is limited
to the current IAM principal and user ID, with a time limit. The role session
lasts 15 minutes. Only this invocation's returned stack ID is eligible for
cleanup. If interrupted, inspect the dedicated check stack before retrying.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
import time
import uuid

REGION = 'us-east-1'
MAIN = 'aits-cloudsight-analytics'
TEMP = 'aits-cloudsight-reader-check'
WG = MAIN + '-wg'
DB = 'aits_cloudsight_analytics'
TABLE = 'operations'
SQL_HASH = {
    'totals': '21a33fa53642545aa246d6b108385cd1225911b0e8dcfb3c4cdb5191b9a88648',
    'followup': '57bfa9d167f0eeb7343854ab09802c61645095dcb4fff2c405b8716600a163f2',
}


class Review(Exception):
    pass


def check(ok, why):
    if not ok:
        raise Review(why)


def code(err):
    return str(getattr(err, 'response', {}).get('Error', {}).get('Code', type(err).__name__))


def reason(err):
    if isinstance(err, Review):
        return str(err)
    values = [str(getattr(err, 'operation_name', 'Validation')), code(err)]
    return ' | '.join(x for x in values if re.fullmatch(r'[A-Za-z][A-Za-z0-9_.-]{0,64}|[0-9]{3}', x))


def identity(session):
    answer = session.client('sts').get_caller_identity()
    acct, arn, uid = answer['Account'], answer['Arn'], answer['UserId']
    check(re.fullmatch('[0-9]{12}', acct) and uid, 'Check AWS identity')
    if arn.startswith(f'arn:aws:sts::{acct}:assumed-role/'):
        role_name = arn.split('/')[1]
        role = session.client('iam').get_role(RoleName=role_name)['Role']
        check(uid.split(':', 1)[0] == role['RoleId'], 'Caller role mismatch')
        arn = role['Arn']
    check(arn.startswith((f'arn:aws:iam::{acct}:user/', f'arn:aws:iam::{acct}:role/')),
          'Use the existing AITS IAM user or assumed role session')
    return acct, arn, uid


def sql_hash(query):
    lines = [s for s in query.splitlines() if not s.lstrip().startswith('--')]
    normalized = ' '.join(' '.join(lines).strip().rstrip(';').split())
    return hashlib.sha256(normalized.encode()).hexdigest()


def result_keys(athena, bucket):
    # Only previously verified query texts from this workgroup qualify.
    out = {}
    group = athena.get_work_group(WorkGroup=WG)['WorkGroup']
    conf = group['Configuration']
    check(group['State'] == 'ENABLED' and conf.get('EnforceWorkGroupConfiguration')
          and conf.get('PublishCloudWatchMetricsEnabled')
          and conf.get('BytesScannedCutoffPerQuery') == 10000000, 'Workgroup controls changed')
    check(conf['ResultConfiguration']['OutputLocation'].rstrip('/') == f's3://{bucket}/results',
          'Results location changed')
    page = athena.list_query_executions(WorkGroup=WG, MaxResults=50)
    for qid in page.get('QueryExecutionIds', []):
        if not re.fullmatch(r'[a-fA-F0-9-]{36}', qid):
            continue
        q = athena.get_query_execution(QueryExecutionId=qid)['QueryExecution']
        if q.get('WorkGroup') != WG or q['Status']['State'] != 'SUCCEEDED':
            continue
        h = sql_hash(q.get('Query', ''))
        for label, allowed in SQL_HASH.items():
            if h == allowed and label not in out:
                key = 'results/' + qid + '.csv'
                if q.get('ResultConfiguration', {}).get('OutputLocation') == f's3://{bucket}/{key}':
                    out[label] = key
        if len(out) == 2:
            break
    check(len(set(out.values())) == 2, 'Check Phase 04 totals and follow-up results in CloudSight')
    return out


def discover(session, cf, acct):
    stack, = cf.describe_stacks(StackName=MAIN)['Stacks']
    check(stack['StackName'] == MAIN and stack['StackStatus'] in ('CREATE_COMPLETE', 'UPDATE_COMPLETE')
          and stack['StackId'].startswith(f'arn:aws:cloudformation:{REGION}:{acct}:stack/{MAIN}/'),
          'Unexpected CloudSight stack')
    o = {x['OutputKey']: x['OutputValue'] for x in stack['Outputs']}
    data, reports = o['DataBucketName'], o['ResultsBucketName']
    check(data != reports and o['WorkGroupName'] == WG and o['DatabaseName'] == DB
          and o['TableName'] == TABLE, 'Unexpected stack outputs')
    keys = result_keys(session.client('athena'), reports)
    allow = {'Curated capture': (data, 'curated/batch_id=capture-v1/events.jsonl'),
             'Source totals CSV': (reports, keys['totals'])}
    deny = {'Raw capture': (data, 'raw/capture-v1/events.jsonl'),
            'Quarantine reasons': (data, 'quarantine/qa-replay-v1/reasons.jsonl'),
            'QA partition': (data, 'curated/batch_id=qa-replay-v1/events.jsonl'),
            'Other result CSV': (reports, keys['followup'])}
    return allow, deny


def probe(s3, owner, obj):
    # A successful one-byte GET proves access. Never display or persist object data.
    bucket, key = obj
    reply = s3.get_object(Bucket=bucket, Key=key, Range='bytes=0-0', ExpectedBucketOwner=owner)
    stream = reply['Body']
    try:
        check(reply['ResponseMetadata']['HTTPStatusCode'] == 206 and len(stream.read(2)) == 1,
              'Expected a nonempty ranged S3 response')
        return reply['ETag']
    finally:
        stream.close()


def operator_check(s3, acct, allow, deny):
    targets = {**allow, **deny}
    check(len(set(targets.values())) == 6, 'Check test target separation')
    return {label: probe(s3, acct, obj) for label, obj in targets.items()}


def template(acct, principal, uid, allow, until):
    expiry = {'DateLessThan': {'aws:CurrentTime': until}}
    trust = {'Effect': 'Allow', 'Principal': {'AWS': principal}, 'Action': 'sts:AssumeRole',
             'Condition': {**expiry, 'StringEquals': {'aws:userid': uid}}}
    glue = f'arn:aws:glue:{REGION}:{acct}:'
    objects = ['arn:aws:s3:::' + b + '/' + k for b, k in allow.values()]
    check(len(objects) == 2 and not any(re.search(r'[?*$]', s) for s in objects),
          'Object grant must reference two literal paths')
    rules = [
        dict(Effect='Allow', Action='s3:GetObject', Resource=objects, Condition=expiry),
        dict(Effect='Allow', Action='athena:GetWorkGroup',
             Resource=f'arn:aws:athena:{REGION}:{acct}:workgroup/{WG}', Condition=expiry),
        dict(Effect='Allow', Action='glue:GetTable',
             Resource=[glue+'catalog', glue+'database/'+DB, glue+'table/'+DB+'/'+TABLE], Condition=expiry)]
    policy = dict(PolicyName='CloudSightReportRead', PolicyDocument={'Version':'2012-10-17','Statement':rules})
    props = dict(AssumeRolePolicyDocument={'Version':'2012-10-17','Statement':[trust]},
                 Policies=[policy], Description='AITS CloudSight isolated reader validation')
    return dict(AWSTemplateFormatVersion='2010-09-09',
                Resources={'ReportReader':{'Type':'AWS::IAM::Role','Properties':props}},
                Outputs={'ReaderArn':{'Value':{'Fn::GetAtt':['ReportReader','Arn']}}})


def assume(session, arn, acct, factory):
    sts = session.client('sts')
    for i in range(13):
        try:
            reply = sts.assume_role(RoleArn=arn, RoleSessionName='CloudSightReadCheck', DurationSeconds=900)
            break
        except Exception as exc:
            if code(exc) != 'AccessDenied' or i == 12:
                raise
            time.sleep(4)
    c = reply['Credentials']
    reader = factory(region_name=REGION, aws_access_key_id=c['AccessKeyId'],
                     aws_secret_access_key=c['SecretAccessKey'], aws_session_token=c['SessionToken'])
    who = reader.client('sts').get_caller_identity()
    name = arn.rsplit('/', 1)[1]
    check(who['Account'] == acct and who['Arn'] == reply['AssumedRoleUser']['Arn']
          and who['Arn'] == f'arn:aws:sts::{acct}:assumed-role/{name}/CloudSightReadCheck',
          'Could not verify the isolated role session')
    return reader


def check_reader(reader, acct, allow, deny, original):
    s3 = reader.client('s3')
    athena = reader.client('athena')
    glue = reader.client('glue')
    for attempt in range(10):
        try:
            group = athena.get_work_group(WorkGroup=WG)['WorkGroup']
            table = glue.get_table(CatalogId=acct, DatabaseName=DB, Name=TABLE)['Table']
            check(group['Name'] == WG and table['Name'] == TABLE and table['DatabaseName'] == DB,
                  'Unexpected reporting metadata')
            for label, obj in allow.items():
                check(probe(s3, acct, obj) == original[label], 'Allowed object changed')
            break
        except Exception as exc:
            if code(exc) not in ('AccessDenied','AccessDeniedException') or attempt == 9:
                raise
            time.sleep(3)
    print('Reader | CloudSight workgroup and Glue table: ALLOWED')
    print('Reader | Curated capture and source totals CSV: ALLOWED')
    for label, obj in deny.items():
        try:
            probe(s3, acct, obj)
        except Exception as exc:
            status = getattr(exc, 'response', {}).get('ResponseMetadata', {}).get('HTTPStatusCode')
            if code(exc) != 'AccessDenied' or status != 403:
                raise
            print('Reader | ' + label + ': DENIED (403)')
        else:
            raise Review('Unexpected reader access to ' + label)


def monitor(session):
    now = datetime.now(timezone.utc)
    try:
        stats = session.client('cloudwatch').get_metric_statistics(
            Namespace='AITS/CloudSight', MetricName='RejectedRecords', Dimensions=[],
            StartTime=now-timedelta(hours=24), EndTime=now, Period=300, Statistics=['Sum'])
        positive = any(x.get('Sum', 0) > 0 for x in stats['Datapoints'])
        print('CloudWatch | RejectedRecords in last 24 h: ' + ('NONZERO' if positive else 'NOT YET OBSERVED'))
    except Exception as exc:
        print('CloudWatch | RejectedRecords not verified | ' + reason(exc))


def run(session, factory, execute):
    acct, principal, uid = identity(session)
    cf = session.client('cloudformation')
    s3 = session.client('s3')
    allow, deny = discover(session, cf, acct)
    before = operator_check(s3, acct, allow, deny)
    print('Operator | 6 existing objects confirmed | Scan limit 10,000,000 bytes')
    monitor(session)
    expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).strftime('%Y-%m-%dT%H:%M:%SZ')
    body = template(acct, principal, uid, allow, expires)
    if not execute:
        print('READ-ONLY CHECK COMPLETE | No role created')
        return
    nonce = uuid.uuid4().hex
    print('Creating temporary reader stack | ' + TEMP, flush=True)
    created = cf.create_stack(StackName=TEMP, TemplateBody=json.dumps(body), Capabilities=['CAPABILITY_IAM'],
                              TimeoutInMinutes=5, OnFailure='ROLLBACK', ClientRequestToken='reader-'+nonce,
                              Tags=[dict(Key='Project',Value='AITS-CloudSight'),dict(Key='Purpose',Value='ReaderCheck')])
    sid = created['StackId']
    check(sid.startswith(f'arn:aws:cloudformation:{REGION}:{acct}:stack/{TEMP}/'),
          'Unexpected stack ID. Review the temporary stack in CloudFormation')
    try:
        cf.get_waiter('stack_create_complete').wait(StackName=sid, WaiterConfig={'Delay':5,'MaxAttempts':85})
        desc, = cf.describe_stacks(StackName=sid)['Stacks']
        check(desc['StackId'] == sid and desc['StackName'] == TEMP and desc['StackStatus'] == 'CREATE_COMPLETE',
              'Temporary stack verification')
        arn = next(i['OutputValue'] for i in desc['Outputs'] if i['OutputKey']=='ReaderArn')
        check(arn.startswith('arn:aws:iam::'+acct+':role/'), 'Unexpected role owner')
        reader = assume(session, arn, acct, factory)
        check_reader(reader, acct, allow, deny, before)
        check(before == operator_check(s3, acct, allow, deny), 'Test object changed during validation')
    finally:
        try:
            cf.delete_stack(StackName=sid, ClientRequestToken='cleanup-'+nonce)
            cf.get_waiter('stack_delete_complete').wait(StackName=sid, WaiterConfig={'Delay':5,'MaxAttempts':85})
            print('Temporary reader stack | DELETE_COMPLETE')
        except Exception as exc:
            print('CLEANUP UNCONFIRMED | Inspect ' + TEMP + ' in CloudFormation | ' + reason(exc))
            raise
    print('ACCESS VERIFIED | 2 allowed and 4 denied S3 reads | 6 objects unchanged')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--check', action='store_true', help='Read-only operator checks')
    options.add_argument('--run', action='store_true', help='Also create, test and delete the temporary role stack')
    args = parser.parse_args()
    import boto3
    print('AITS CloudSight | Phase 06.02 | us-east-1')
    run(boto3.Session(region_name=REGION), boto3.Session, args.run)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit('REVIEW REQUIRED | ' + reason(exc)) from None
