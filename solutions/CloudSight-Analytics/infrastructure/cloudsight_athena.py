#!/usr/bin/env python3
"""AITS CloudSight Analytics | Phase 04 | by SRKN

Run in AWS CloudShell with the unchanged Phase 02 folder, ingestion script, and
private capture in the home directory. The default checks the SQL locally.
--run verifies the deployed workgroup, Glue table, batch objects and receipt,
then submits five SELECT queries to the dedicated workgroup in us-east-1.
Athena writes its normal results to the stack results bucket. Usage charges
may apply. No input or application data is changed.

The dashboard file contains verified aggregates and query statistics only.
Execution IDs are saved separately in a hidden local audit file. Keep the
original ZIP and the audit file private. If a query fails, inspect its reason
in the CloudSight workgroup. Do not post raw exceptions or resource names.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import uuid

DATABASE = 'aits_cloudsight_analytics'
GROUP = 'aits-cloudsight-analytics-wg'
TABLE = 'operations'
LIMIT = 10_000_000
BASE = Path.home() / 'AITS-CloudSight-Phase02'
INGEST_HASH = '88c27c820171a5ee5d92d4f77a836aa6787c4df92dce384e42a85e097fcccaad'
QUERIES = [
    ('sources', '01-source-totals.sql', '0a2ccf1dae49e154fa37f9c4b3bcbda21dec00dddc66600676a23b7cecbefe26'),
    ('followup', '02-service-followup.sql', 'd217cd2162af468588c967e7dcf3a477c8eaa653010d13a27705acd24469adf3'),
    ('operations', '03-operating-results.sql', '5b6d3479534f4d2d6e4633425f6d6e526a8f98b35083ab6c18424bece5a0169c'),
]
TIMES = """
SELECT dataset, source_status, integrity_verified, snapshot_state, quarantine_verified,
       approval_to_validation_ms, occurrence_to_validation_ms,
       reported_approval_seconds, reported_occurrence_seconds, count(*) AS incident_count
FROM aits_cloudsight_analytics.operations
WHERE batch_id = 'capture-v1' AND dataset IN ('document_recovery', 'ec2_recovery')
GROUP BY dataset, source_status, integrity_verified, snapshot_state, quarantine_verified,
         approval_to_validation_ms, occurrence_to_validation_ms,
         reported_approval_seconds, reported_occurrence_seconds
ORDER BY dataset
"""
CONTROLS = """
WITH docs AS (
  SELECT document_ref, outcome FROM aits_cloudsight_analytics.operations
  WHERE batch_id = 'capture-v1' AND dataset = 'documents'
), policies AS (
  SELECT document_ref, policy_scope, protected_view FROM aits_cloudsight_analytics.operations
  WHERE batch_id = 'capture-v1' AND dataset = 'policies' AND verified = TRUE
), classifications AS (
  SELECT document_ref, classification FROM aits_cloudsight_analytics.operations
  WHERE batch_id = 'capture-v1' AND dataset = 'classifications' AND verified = TRUE
)
SELECT d.outcome, c.classification, p.policy_scope, p.protected_view, count(*) AS document_count
FROM docs d
LEFT JOIN classifications c ON d.document_ref = c.document_ref
LEFT JOIN policies p ON d.document_ref = p.document_ref
GROUP BY d.outcome, c.classification, p.policy_scope, p.protected_view
"""
BOOL = {'integrity_verified', 'protected_view', 'quarantine_verified'}
NUM = {'row_count', 'incident_count', 'document_count', 'approval_to_validation_ms',
       'occurrence_to_validation_ms', 'reported_approval_seconds', 'reported_occurrence_seconds'}
PRIVATE = 'Do not share the private ZIP or execution log'


class Review(Exception):
    pass


def check(ok, reason):
    if not ok:
        raise Review(reason)


def inputs():
    dep = Path.home() / 'cloudsight_ingest.py'
    check(dep.is_file() and not dep.is_symlink()
          and hashlib.sha256(dep.read_bytes()).hexdigest() == INGEST_HASH, 'Check original ingestion script')
    sys.path.insert(0, str(Path.home()))
    import cloudsight_ingest as cs
    try:
        p, objects = cs.prepare()
    except Exception as error:
        raise Review('Local capture | ' + cs.summary(error)) from None
    sql = {}
    for key, filename, fingerprint in QUERIES:
        raw = (BASE / 'queries' / filename).read_bytes()
        check(hashlib.sha256(raw).hexdigest() == fingerprint, 'Check Phase 02 SQL files')
        sql[key] = raw.decode('utf-8').strip().rstrip(';')
    sql.update(recovery=TIMES.strip(), controls=CONTROLS.strip())
    return cs, p, objects, sql


def typed(name, value):
    if value is None:
        return None
    if name in BOOL:
        flag = str(value).lower()
        check(flag in ('true', 'false', '0', '1'), 'Boolean conversion failed')
        return flag in ('true', '1')
    if name in NUM:
        check(re.fullmatch(r'[0-9]{1,18}', str(value)), 'Unexpected count or duration')
        return int(value)
    return str(value)


def local_results(cs, p, objects, sql):
    # In-memory reference calculation with the same batch, nulls and projection.
    db = sqlite3.connect(':memory:')
    try:
        db.execute("ATTACH DATABASE ':memory:' AS aits_cloudsight_analytics")
        types = {'string': 'TEXT', 'boolean': 'INTEGER', 'bigint': 'INTEGER'}
        fields = ', '.join(k + ' ' + types[t] for k, t in p.COLUMNS.items())
        db.execute('CREATE TABLE aits_cloudsight_analytics.operations (batch_id TEXT, ' + fields + ')')
        for line in objects[cs.CURATED].splitlines():
            row = p.decode(line)
            check(set(row).issubset(p.COLUMNS), 'Unexpected column')
            row['batch_id'] = cs.BATCH
            db.execute('INSERT INTO aits_cloudsight_analytics.operations (' + ','.join(row)
                       + ') VALUES (' + ','.join('?' for k in row) + ')', tuple(row.values()))
        results = {}
        for key, query in sql.items():
            cur = db.execute(query)
            cols = [d[0] for d in cur.description]
            results[key] = (cols, [tuple(typed(k, v) for k, v in zip(cols, row)) for row in cur])
        import verify
        check(len(results['sources'][1]) == 9 and dict(results['sources'][1]) == verify.EXPECTED,
              'Check source totals')
        check(len(results['followup'][1]) == 1 and results['followup'][1][0][-2:] == ('in_progress', 1),
              'Check linked recovery ticket')
        for key, expected in [('operations', 40), ('controls', 15), ('recovery', 2)]:
            check(sum(r[-1] for r in results[key][1]) == expected, 'Check grouping for ' + key)
        return results
    finally:
        db.close()


def verify_aws(cs, p, objects, session):
    cf, s3 = session.client('cloudformation'), session.client('s3')
    at, glue = session.client('athena'), session.client('glue')
    try:
        location, _ = cs.target(cf, s3, session.client('lambda'))
        cs.inspect_batch(s3, location, objects, complete=True)
    except cs.Stop as exc:
        raise Review(str(exc)) from None
    stack, = cf.describe_stacks(StackName=cs.STACK)['Stacks']
    out = {i['OutputKey']: i['OutputValue'] for i in stack['Outputs']}
    check(out['WorkGroupName'] == GROUP and out['DatabaseName'] == DATABASE
          and out['TableName'] == TABLE and out['DataBucketName'] == location['Bucket'],
          'Check CloudFormation outputs')
    owner, bucket = location['ExpectedBucketOwner'], out['ResultsBucketName']
    protection = s3.get_public_access_block(Bucket=bucket, ExpectedBucketOwner=owner)['PublicAccessBlockConfiguration']
    check(all(protection.get(k) is True for k in
              ('BlockPublicAcls', 'IgnorePublicAcls', 'BlockPublicPolicy', 'RestrictPublicBuckets')),
          'Review results bucket public access settings')
    wg = at.get_work_group(WorkGroup=GROUP)['WorkGroup']
    conf = wg['Configuration']
    check(wg['State'] == 'ENABLED' and conf.get('EnforceWorkGroupConfiguration')
          and conf.get('BytesScannedCutoffPerQuery') == LIMIT and conf.get('PublishCloudWatchMetricsEnabled'),
          'Review workgroup state, enforced configuration, metrics or scan limit')
    result = conf['ResultConfiguration']
    url = 's3://' + bucket + '/results/'
    check(result['OutputLocation'].rstrip('/') + '/' == url and result.get('ExpectedBucketOwner') == owner
          and result['EncryptionConfiguration']['EncryptionOption'] == 'SSE_S3',
          'Review workgroup output location, owner or encryption')
    table = glue.get_table(CatalogId=owner, DatabaseName=DATABASE, Name=TABLE)['Table']
    params, sd = table['Parameters'], table['StorageDescriptor']
    base = 's3://' + location['Bucket'] + '/curated/'
    check(table['TableType'] == 'EXTERNAL_TABLE' and sd['Location'].rstrip('/') + '/' == base
          and params.get('projection.enabled') == 'true' and params.get('projection.batch_id.type') == 'injected'
          and params.get('storage.location.template') == base + 'batch_id=${batch_id}/'
          and [(c['Name'], c['Type']) for c in table['PartitionKeys']] == [('batch_id', 'string')],
          'Review Glue location and batch partition projection')
    check({c['Name']: c['Type'] for c in sd['Columns']} == p.COLUMNS
          and sd['SerdeInfo']['SerializationLibrary'] == 'org.apache.hive.hcatalog.data.JsonSerDe',
          'Review Glue columns or JSON format')
    print('S3 batch and receipt | Glue schema and partition: PASS')
    print('Dedicated workgroup | SSE-S3 | 10,000,000 bytes per query: PASS')
    return at, s3, owner, bucket, url


def read_result(at, qid, reference):
    cols, expected = reference
    page = at.get_query_results(QueryExecutionId=qid, MaxResults=100)
    check(not page.get('NextToken'), 'Unexpected result size')
    result = page['ResultSet']
    actual = [c.get('Label') or c['Name'] for c in result['ResultSetMetadata']['ColumnInfo']]
    check(actual == cols, 'Column names do not match reviewed SQL')
    raw = [[cell.get('VarCharValue') for cell in row['Data']] for row in result['Rows']]
    if raw and raw[0] == cols:
        raw.pop(0)
    check(len(raw) == len(expected) and all(len(row) == len(cols) for row in raw), 'Result shape mismatch')
    values = [tuple(typed(k, v) for k, v in zip(cols, row)) for row in raw]
    check(Counter(values) == Counter(expected), 'Athena result differs from verified batch')
    return [dict(zip(cols, v)) for v in sorted(values, key=lambda r: json.dumps(r))]


def log_private(stream, **fields):
    stream.write(json.dumps(fields) + '\n')
    stream.flush()


def run_query(clients, key, sql, reference, audit):
    at, s3, owner, bucket, url = clients
    request = dict(QueryString=sql, ClientRequestToken=uuid.uuid4().hex,
                   QueryExecutionContext={'Database': DATABASE, 'Catalog': 'AwsDataCatalog'},
                   WorkGroup=GROUP, ResultReuseConfiguration={'ResultReuseByAgeConfiguration': {'Enabled': False}})
    qid = at.start_query_execution(**request)['QueryExecutionId']
    log_private(audit, query=key, execution_id=qid, state='SUBMITTED')
    until = time.monotonic() + 150
    while True:
        ex = at.get_query_execution(QueryExecutionId=qid)['QueryExecution']
        state = ex['Status']['State']
        if state in ('SUCCEEDED', 'FAILED', 'CANCELLED'):
            break
        check(state in ('RUNNING', 'QUEUED'), 'Unexpected Athena state')
        check(time.monotonic() < until, 'Check running query in CloudSight history before retrying')
        time.sleep(1)
    stats = ex.get('Statistics', {})
    scanned = stats.get('DataScannedInBytes')
    log_private(audit, query=key, execution_id=qid, state=state, scanned_bytes=scanned)
    if state != 'SUCCEEDED':
        err = ex['Status'].get('AthenaError', {}).get('ErrorType')
        reason = ex['Status'].get('StateChangeReason', '')
        token = re.match(r'([A-Z][A-Z0-9_]{2,55}):', reason)
        label = ' | ' + token[1] if token else ''
        if type(err) is int:
            label += ' | Athena error ' + str(err)
        raise Review(state + label + ' | Check CloudSight query history')
    check(ex['WorkGroup'] == GROUP and ex['QueryExecutionContext']['Database'] == DATABASE
          and ex['QueryExecutionId'] == qid and not stats.get('ResultReuseInformation', {}).get('ReusedPreviousResult'),
          'Unexpected query context or reused result')
    check(type(scanned) is int and 0 <= scanned <= LIMIT, 'Check scan statistics')
    path = ex['ResultConfiguration']['OutputLocation']
    check(path.startswith(url) and path.endswith('/' + qid + '.csv'), 'Unexpected result path')
    result_key = path[len('s3://' + bucket + '/'):]
    info = s3.head_object(Bucket=bucket, Key=result_key, ExpectedBucketOwner=owner)
    check(info.get('ServerSideEncryption') == 'AES256', 'Check query output encryption')
    rows = read_result(at, qid, reference)
    print(f'{key:12}  MATCH  | {len(rows):2} groups | {scanned:,} bytes scanned')
    return rows, dict(scanned_bytes=scanned, result_groups=len(rows), status=state)


def save_report(data):
    # No existing local report is overwritten.
    for index in range(1, 1001):
        suffix = '' if index == 1 else '-' + str(index)
        path = Path.home() / ('CloudSight-aggregates' + suffix + '.json')
        try:
            with path.open('x', encoding='utf-8') as fp:
                json.dump(data, fp, sort_keys=True, indent=2, allow_nan=False)
                fp.write('\n')
        except FileExistsError:
            continue
        check(json.loads(path.read_text(encoding='utf-8')) == data, 'Local report check failed')
        return path.name
    raise Review('Check previous local reports')


def execute(cs, p, objects, sql, expected, session):
    clients = verify_aws(cs, p, objects, session)
    groups, metrics = {}, {}
    audit = Path.home() / ('.cloudsight-query-audit-' + uuid.uuid4().hex + '.jsonl')
    with audit.open('x', encoding='utf-8') as private:
        for key, query in sql.items():
            try:
                groups[key], metrics[key] = run_query(clients, key, query, expected[key], private)
            except Review as error:
                raise Review(key + ' | ' + str(error)) from None
            except Exception as error:
                raise Review(key + ' | ' + cs.summary(error)) from None
    data = dict(schema_version=1, origin='athena', batch_id=cs.BATCH, region=cs.REGION,
                verified_utc=datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z'),
                statistics=metrics, results=groups)
    filename = save_report(data)
    link, = groups['followup']
    integrity = {True: 'verified', False: 'failed', None: 'unknown'}[link['integrity_verified']]
    print('9 datasets | 40 records | 15 documents | 2 recovery incidents')
    print('Document recovery:', link['recovery_state'], '| Integrity:', integrity)
    print('Linked CloudOps ticket:', link['ticket_state'], '| Follow-ups:', link['incident_count'])
    print('ATHENA VERIFIED | 5/5 matched | Dashboard file:', filename)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Run five aggregate queries in Athena')
    args = parser.parse_args()
    print('AITS CloudSight | Phase 04 | us-east-1 | capture-v1')
    cs, p, objects, sql = inputs()
    expected = local_results(cs, p, objects, sql)
    if not args.run:
        print('LOCAL ONLY | 5 SQL reference checks passed | No AWS calls')
        return
    import boto3
    session = boto3.Session(region_name=cs.REGION)
    try:
        execute(cs, p, objects, sql, expected, session)
    except Review:
        raise
    except Exception as error:
        raise Review(cs.summary(error)) from None


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except Exception as exc:
        detail = str(exc) if isinstance(exc, Review) else type(exc).__name__
        raise SystemExit('REVIEW REQUIRED | ' + detail) from None
