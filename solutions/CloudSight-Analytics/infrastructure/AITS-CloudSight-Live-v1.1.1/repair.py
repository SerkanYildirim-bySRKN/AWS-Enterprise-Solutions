#!/usr/bin/env python3
"""AITS CloudSight | Update the existing v1 writer role in place | by SRKN."""
import argparse
import json
import time

import live
import build
from cloudsight_live_check import check, Review, safe_code, physical, digest, canonical, REGION

RECEIPT = build.ROOT / '.writer-review.sha256'
NAME = 'cloudsight-writer-ticket-decrypt-v11'
STACK = build.STACK
V1 = 'be4aa9448f079504b33b9d84c3c78dbcea0642e520cbe2eb2adc4c166cf8c84a'
V11 = 'acaf954bb72d240b818293c96eefcfa77b2afcae9f4cf8d4736f764e85541716'


def template(cf, change_id=None):
    opts = dict(StackName=STACK, TemplateStage='Original')
    if change_id:
        opts['ChangeSetName'] = change_id
    obj = cf.get_template(**opts)['TemplateBody']
    return json.loads(obj) if isinstance(obj, str) else obj


def params(obj):
    entries = obj['Parameters']
    values = {p['ParameterKey']: p['ParameterValue'] for p in entries}
    check(len(values) == len(entries), 'Duplicate parameters')
    return values


def load(session, updated=False):
    cf, values, account = live.prepare(session, live=True, repair=not updated)
    stack, = cf.describe_stacks(StackName=STACK)['Stacks']
    sid = stack['StackId']
    check(sid.startswith(f'arn:aws:cloudformation:{REGION}:{account}:stack/{STACK}/')
          and stack['StackName'] == STACK, 'Unexpected stack identity')
    check(stack['StackStatus'] == ('UPDATE_COMPLETE' if updated else 'CREATE_COMPLETE'),
          'Review stack status. Use resume only after UPDATE_COMPLETE')
    expected = dict(values)
    if not updated:
        expected.pop('TicketKeyId')
    check(params(stack) == expected, 'Live parameters differ from the source stacks')
    installed = template(cf)
    check(digest(canonical(installed)) == (V11 if updated else V1), 'Unexpected installed template version')
    check(digest(canonical(build.render())) == V11, 'Local v1.1 template check failed')
    role = physical(cf, STACK, 'WriterRole', 'IAM::Role')
    print('Stack template and source parameters | MATCH')
    return cf, stack, values, role


def summary(detail):
    """Print only safe fields. Exclude property values, ARNs and resource IDs."""
    target = detail.get('Target') or {}
    def known(value, options):
        return value if value in options else ('absent' if not value else 'other')
    return ' | '.join((
        known(target.get('Name'), ('Role','Policies','Code','Environment','FunctionName','Timeout','Runtime','Handler','Tags')),
        known(detail.get('Evaluation'), ('Static','Dynamic')),
        known(detail.get('ChangeSource'), ('ParameterReference','ResourceAttribute','ResourceReference','DirectModification','Automatic')),
        known(detail.get('CausingEntity'), ('WriterRole.Arn','WriterRole','TicketKeyId','TicketsName')),
        'Recreation ' + known(target.get('RequiresRecreation'), ('Always','Conditionally','Never'))))


def validate_rows(changes, role, writer):
    known = build.render()['Resources']
    for row in changes:
        label = row.get('LogicalResourceId')
        action = row.get('Action')
        repl = row.get('Replacement')
        print(' ', action if action in ('Add','Modify','Remove') else 'Other',
              label if label in known else 'Other', '| Replacement',
              repl if repl in ('True','False','Conditional') else 'unspecified')
        for detail in row.get('Details', [])[:8]:
            print('   ', summary(detail))
    by_id = {r.get('LogicalResourceId'): r for r in changes}
    check(len(changes) == len(by_id) and set(by_id) in ({'WriterRole'}, {'WriterRole', 'Writer'}),
          'Unexpected or duplicate resource in the update')
    for label, row in by_id.items():
        check(row.get('Action') == 'Modify' and row.get('Replacement') == 'False'
              and row.get('Scope') == ['Properties'] and not row.get('ChangeSetId')
              and row.get('ResourceType') == known[label]['Type']
              and row.get('PhysicalResourceId') == (writer if label == 'Writer' else role),
              'Review identity, scope or replacement risk')
        details = row.get('Details') or []
        check(details, 'Missing change details for ' + label)
        for detail in details:
            target = detail.get('Target') or {}
            name = 'Role' if label == 'Writer' else 'Policies'
            check(target.get('Attribute') == 'Properties' and target.get('Name') == name
                  and target.get('RequiresRecreation') == 'Never',
                  'Unexpected property or recreation risk on ' + label)
            if label == 'Writer':
                check(detail.get('Evaluation') == 'Dynamic'
                      and detail.get('ChangeSource') == 'ResourceAttribute'
                      and detail.get('CausingEntity') in ('WriterRole.Arn', 'WriterRole'),
                      'Lambda change is not exclusively the expected role reference')
    if 'Writer' in by_id:
        print('Writer | Verified dynamic dependency on WriterRole.Arn only')


def writer_state(session, stack, role):
    """Check the actual Lambda binding without printing configuration or code."""
    account = stack['StackId'].split(':')[4]
    fname = build.STACK + '-refresh'
    expected = 'arn:aws:iam::' + account + ':role/' + role
    obj = session.client('lambda').get_function_configuration(FunctionName=fname)
    check(obj.get('FunctionName') == fname and obj.get('Role') == expected and obj.get('CodeSha256'),
          'Check the deployed writer function and role binding')
    return obj['CodeSha256']


def inspect(cf, stack, values, role, change=NAME):
    plan = cf.describe_change_set(StackName=STACK, ChangeSetName=change)
    check(plan.get('StackId') == stack['StackId'] and plan['StackName'] == STACK
          and plan['ChangeSetName'] == NAME and not plan.get('NextToken')
          and plan['Status'] == 'CREATE_COMPLETE' and plan['ExecutionStatus'] == 'AVAILABLE',
          'Check update change set status')
    check(params(plan) == values, 'Unexpected proposed source or key')
    check(plan.get('RoleARN') in (None, stack.get('RoleARN')), 'Unexpected execution role')
    check(sorted((t['Key'], t['Value']) for t in plan.get('Tags', [])) ==
          sorted((t['Key'], t['Value']) for t in stack.get('Tags', [])), 'Check stack tags')
    cid = plan['ChangeSetId']
    proposed = template(cf, cid)
    check(proposed == build.render() and digest(canonical(proposed)) == V11,
          'Proposed template differs from v1.1')
    before = template(cf)
    check(digest(canonical(before)) == V1, 'Installed template changed')
    writer = physical(cf, STACK, 'Writer', 'Lambda::Function')
    check(writer == STACK + '-refresh', 'Unexpected deployed function name')
    fn = proposed['Resources']['Writer']
    check(fn == before['Resources']['Writer'] and fn['Properties']['Role'] == build.arn('WriterRole'),
          'Writer template or role reference changed')
    print('Writer template | Code and configuration unchanged')
    changes = [item['ResourceChange'] for item in plan['Changes']]
    validate_rows(changes, role, writer)
    print('WriterRole | kms:Decrypt | CloudOps key | DynamoDB only | Ticket table only')
    print('Plan |', len(changes), 'listed | 0 additions | 0 deletions | 0 replacements')
    return cid


def ticket(cid, code):
    return digest(canonical([cid, code, V1, V11]))


def review(session, change=NAME):
    cf, stack, values, role = load(session)
    cid = inspect(cf, stack, values, role, change)
    code = writer_state(session, stack, role)
    mark = ticket(cid, code)
    check(not RECEIPT.is_symlink(), 'Check local review receipt')
    if RECEIPT.exists():
        check(RECEIPT.read_text().strip() == mark, 'Different local review receipt. Check the change set and code')
    else:
        with RECEIPT.open('x', encoding='ascii') as f:
            f.write(mark + '\n')
    print('REVIEW PASSED | Existing writer role matched | Change set and code fingerprint saved')
    print('No update executed | No Lambda invocation')


def preview(session):
    cf, stack, values, role = load(session)
    cf.validate_template(TemplateBody=build.text())
    print('Template validated | Preparing UPDATE change set...', flush=True)
    try:
        created = cf.create_change_set(StackName=STACK, ChangeSetName=NAME, ChangeSetType='UPDATE',
            TemplateBody=build.text(), Capabilities=['CAPABILITY_IAM'],
            Parameters=[dict(ParameterKey=k, ParameterValue=v) for k,v in values.items()],
            Tags=stack['Tags'], Description='Limit CloudSight writer decrypt access to CloudOps tickets via DynamoDB')
        cid = created['Id']
    except Exception as exc:
        if getattr(exc,'response',{}).get('Error',{}).get('Code') not in ('AlreadyExists','AlreadyExistsException'):
            raise
        print('Reviewing the existing named change set')
        cid = NAME
    try:
        cf.get_waiter('change_set_create_complete').wait(StackName=STACK, ChangeSetName=cid, WaiterConfig=live.WAIT)
    except Exception:
        raise Review('Inspect the update change set status in CloudFormation') from None
    review(session, cid)


def resume(session, expected_role=None):
    cf, stack, values, role = load(session, updated=True)
    check(expected_role in (None, role), 'Writer role identity changed')
    out = live.outputs(cf)
    # Retained stream events may have initialized the same aggregate already.
    # An unchanged seed verifies or repairs history without adding a revision.
    for attempt, delay in enumerate((0, 5, 10, 15), 1):
        if delay:
            print('Waiting for writer permissions before retrying initialization...', flush=True)
            time.sleep(delay)
        try:
            result = live.invoke(session, out['Writer'], {'action':'seed'})
            check(type(result.get('revision')) == int and result['revision'] > 0, 'Check writer response')
            break
        except Review as exc:
            if str(exc) != 'Processor error | ClientError' or attempt == 4:
                raise
    print('Writer initialization | PASS')
    live.verify(session)


def apply(session):
    cf, stack, values, role = load(session)
    cid = inspect(cf, stack, values, role)
    code = writer_state(session, stack, role)
    check(RECEIPT.is_file() and not RECEIPT.is_symlink() and RECEIPT.read_text().strip() == ticket(cid, code),
          'Change set or deployed writer differs from the saved review')
    print('Applying the reviewed policy to the live writer...', flush=True)
    cf.execute_change_set(StackName=STACK, ChangeSetName=cid)
    try:
        cf.get_waiter('stack_update_complete').wait(StackName=STACK, WaiterConfig=live.WAIT)
    except Exception:
        raise Review('Inspect CloudFormation stack events. Do not repeat the update') from None
    print('Live stack | UPDATE_COMPLETE', flush=True)
    check(writer_state(session, stack, role) == code, 'Writer code changed during the stack update')
    print('Deployed writer | Same code and role binding')
    resume(session, role)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=('review','preview','apply','resume'))
    args = parser.parse_args()
    try:
        import boto3
        print('AITS CloudSight | Live writer review v1.1.1 | us-east-1 | ' + args.step, flush=True)
        {'review':review, 'preview':preview, 'apply':apply, 'resume':resume}[args.step](boto3.Session(region_name=REGION))
    except Exception as exc:
        raise SystemExit('REVIEW REQUIRED | ' + safe_code(exc)) from None
