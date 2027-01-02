"""Synthetic integration and guard tests for the existing-stack update."""
import contextlib
import io
from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch
import build
import live
import repair
import tests_preview as fixtures
import writer
import widget


def original():
    obj=build.render()
    obj['Parameters'].pop('TicketKeyId')
    entries=obj['Resources']['WriterRole']['Properties']['Policies'][0]['PolicyDocument']['Statement']
    entries.pop(-2)
    return obj


class Fake(fixtures.Mock):
    def __init__(self):
        super().__init__()
        self.updated=False
        self.executed=False
        self.calls=[]
        self.rev=dict(open_count=0,in_progress_count=2,resolved_count=3,ticket_total=5,
                      linked_state='resolved',revision=1,refresh_source='seed',observed_utc='2026-12-28T23:00:00Z')
        self.stackid='arn:aws:cloudformation:us-east-1:000000000000:stack/'+build.STACK+'/sample'
        self.tags=[dict(Key='Project',Value='AITS-CloudSight-Live')]

    def describe_stack_resource(self,StackName,LogicalResourceId):
        if StackName!=build.STACK:
            return super().describe_stack_resource(StackName,LogicalResourceId)
        return dict(StackResourceDetail=dict(ResourceStatus='CREATE_COMPLETE',LogicalResourceId=LogicalResourceId,
            ResourceType=build.render()['Resources'][LogicalResourceId]['Type'],PhysicalResourceId=build.STACK+'-refresh' if LogicalResourceId=='Writer' else 'physical-'+LogicalResourceId))

    def describe_stacks(self,StackName):
        if StackName!=build.STACK:
            return super().describe_stacks(StackName)
        name='test-TicketsTable'
        p=dict(TicketsName=name,IncidentsName='test-IncidentRegistry',
               StreamArn=self.describe_table(name)['Table']['LatestStreamArn'])
        if self.updated:
            p.update(TicketKeyId=fixtures.KID)
        if self.mode=='drift':
            p.update(IncidentsName='different')
        out=dict(LiveBucket='sample',Writer=build.STACK+'-refresh',Widget='customWidget-aits-cloudsight-live',
                 LiveDashboard=build.DASHBOARD,TicketUpdates='physical-TicketUpdates')
        return dict(Stacks=[dict(StackId=self.stackid,StackName=StackName,Tags=self.tags,
            StackStatus='UPDATE_COMPLETE' if self.updated else 'CREATE_COMPLETE',
            Parameters=[dict(ParameterKey=k,ParameterValue=v) for k,v in p.items()],
            Outputs=[dict(OutputKey=k,OutputValue=v) for k,v in out.items()])])

    def list_event_source_mappings(self, EventSourceArn):
        data=super().list_event_source_mappings(EventSourceArn)
        data['EventSourceMappings'].append(dict(State='Disabled' if self.mode=='disabled' else 'Enabled',
            UUID='physical-TicketUpdates',FunctionArn='arn:test:function:'+build.STACK+'-refresh',
            LastProcessingResult='OK' if self.updated else 'KMS private sample'))
        return data

    def describe_key(self,KeyId):
        meta=super().describe_key(KeyId)
        if self.mode=='badkey':meta['KeyMetadata']['KeyState']='Disabled'
        return meta

    def get_template(self,**opts):
        obj=build.render() if self.updated or 'ChangeSetName' in opts else original()
        if self.mode=='template' and 'ChangeSetName' in opts:
            obj['Resources']['WriterRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'][-2]['Resource']='*'
        if self.mode=='installed' and 'ChangeSetName' not in opts:
            obj['Resources'].pop('Widget')
        return dict(TemplateBody=json.dumps(obj))

    def create_change_set(self,**opts):
        assert opts['ChangeSetType']=='UPDATE' and opts['StackName']==build.STACK
        assert opts['Tags']==self.tags and opts['Capabilities']==['CAPABILITY_IAM']
        assert json.loads(opts['TemplateBody'])==build.render()
        self.params=opts['Parameters']
        self.created=True
        return dict(Id='change')

    def get_waiter(self,name):
        assert name in ('change_set_create_complete','stack_update_complete')
        return self

    def get_function_configuration(self,FunctionName):
        return dict(FunctionName=FunctionName,
            Role='arn:aws:iam::000000000000:role/'+('another' if self.mode=='binding' else 'physical-WriterRole'),
            CodeSha256='different' if self.mode=='code' or (self.updated and self.mode=='aftercode') else 'samplehash')

    def describe_change_set(self,StackName,ChangeSetName):
        assert StackName==build.STACK and ChangeSetName in (repair.NAME,'change')
        row=dict(Action='Modify',LogicalResourceId='WriterRole',PhysicalResourceId='physical-WriterRole',
                 ResourceType='AWS::IAM::Role',Replacement='True' if self.mode=='replace' else 'False',Scope=['Properties'])
        if self.mode=='wrongrole':row['PhysicalResourceId']='unexpected'
        row['Details']=[dict(Target=dict(Attribute='Properties',Name='Policies',RequiresRecreation='Never'),
                       ChangeSource='DirectModification',Evaluation='Static')]
        if self.mode=='trust': row['Details'][0]['Target']['Name']='AssumeRolePolicyDocument'
        changes=[{'ResourceChange':row}]
        target=dict(Attribute='Properties',Name='Role',RequiresRecreation='Never')
        cause=dict(Target=target,Evaluation='Dynamic',ChangeSource='ResourceAttribute',CausingEntity='WriterRole.Arn')
        dep=dict(ResourceType='AWS::Lambda::Function',LogicalResourceId='Writer',PhysicalResourceId=build.STACK+'-refresh',
                 Replacement='False',Action='Modify',Scope=['Properties'],Details=[cause])
        if self.mode=='direct':cause.update(ChangeSource='DirectModification')
        if self.mode=='wrongattr':cause.update(CausingEntity='WidgetRole.Arn')
        if self.mode=='static':cause.update(Evaluation='Static')
        if self.mode=='lambda_code':target.update(Name='Code')
        if self.mode=='extra_detail':dep['Details'].append(dict(cause,Target=dict(target,Name='Environment')))
        if self.mode=='lambda_replace':dep['Replacement']='Conditional'
        if self.mode=='missing':dep['Details']=[]
        if self.mode=='function':dep['PhysicalResourceId']='unrelated'
        if self.mode!='single':changes.append(dict(ResourceChange=dep))
        if self.mode=='reversed':changes.reverse()
        if self.mode=='duplicate':changes.append(changes[-1])
        if self.mode=='extra':changes.append(dict(ResourceChange=dict(Action='Remove',LogicalResourceId='LiveBucket')))
        if self.mode=='key':self.params[-1]['ParameterValue']='different'
        return dict(StackId=self.stackid,StackName=build.STACK,ChangeSetName=repair.NAME,ChangeSetId='switched' if self.mode=='switched' else 'change',
                    Status='CREATE_COMPLETE',ExecutionStatus='AVAILABLE',Changes=changes,Tags=self.tags,Parameters=self.params)

    def execute_change_set(self,StackName,ChangeSetName):
        assert self.created and not self.executed and StackName==build.STACK and ChangeSetName=='change'
        self.executed=self.updated=True

    def invoke(self,FunctionName,InvocationType,Payload):
        assert self.executed and InvocationType=='RequestResponse'
        self.calls.append(FunctionName)
        if FunctionName==build.STACK+'-refresh':
            assert json.loads(Payload)=={'action':'seed'}
            if self.mode=='delay' and len(self.calls)==1:
                return dict(StatusCode=200,FunctionError='Unhandled',Payload=io.BytesIO(b'{"errorMessage":"ClientError"}'))
            data=self.rev
        else:
            assert FunctionName=='customWidget-aits-cloudsight-live'
            data=widget.render(self.rev)
        return dict(StatusCode=200,Payload=io.BytesIO(json.dumps(data).encode()))

    def resource(self,kind):return self
    def Table(self,name):return name
    def get_object(self,Bucket,Key,ExpectedBucketOwner):
        assert Bucket=='sample' and Key in ('state/current.json','history/0000000001.jsonl')
        body=writer.encode(self.rev)
        return dict(Body=io.BytesIO(body),ContentLength=len(body),ServerSideEncryption='AES256')

    def get_dashboard(self,DashboardName):
        assert DashboardName==build.DASHBOARD
        return dict(DashboardBody=json.dumps(dict(widgets=[dict(type='custom',
                    properties=dict(endpoint='arn:example:function:customWidget-aits-cloudsight-live'))])))


class Repair(unittest.TestCase):
    def setUp(self):
        self.s=Fake()
        self.out=io.StringIO()
        ctx=contextlib.ExitStack()
        self.addCleanup(ctx.close)
        folder=ctx.enter_context(tempfile.TemporaryDirectory(dir=build.ROOT))
        ctx.enter_context(patch.object(repair,'RECEIPT',Path(folder)/'receipt'))
        ctx.enter_context(contextlib.redirect_stdout(self.out))
        ctx.enter_context(patch.object(live.source,'local_file',return_value=dict(schema=1,batch='capture-v1',
                                baseline=live.START,report_sha256=live.source.REPORT_DIGEST,receipt_sha256='ok')))
        ctx.enter_context(patch.object(live.source,'original',return_value='ok'))
        ctx.enter_context(patch.object(live.source,'snapshot',return_value=({},live.START)))
        ctx.enter_context(patch.object(repair.time,'sleep'))

    def test_policy(self):
        self.assertEqual(repair.digest(repair.canonical(original())),repair.V1)
        o=build.render()
        r=o['Resources']['WriterRole']['Properties']['Policies'][0]['PolicyDocument']['Statement'][-2]
        self.assertEqual(r['Action'],'kms:Decrypt')
        self.assertEqual(r['Effect'],'Allow')
        self.assertIn('key/${TicketKeyId}',r['Resource']['Fn::Sub'])
        self.assertNotIn('*',str(r))
        c=r['Condition']['StringEquals']
        self.assertEqual(c['kms:ViaService'],build.sub('dynamodb.${AWS::Region}.amazonaws.com'))
        self.assertEqual(c['kms:EncryptionContext:aws:dynamodb:tableName'],build.ref('TicketsName'))
        for k in ['kms:CallerAccount','kms:EncryptionContext:aws:dynamodb:subscriberId']:
            self.assertEqual(c[k],build.ref('AWS::AccountId'))

    def test_preview_only(self):
        repair.preview(self.s)
        self.assertTrue(self.s.created)
        self.assertFalse(self.s.executed or self.s.calls)
        self.assertIn('REVIEW PASSED',self.out.getvalue())
        for token in ('arn:',fixtures.KID,'KMS private sample'):
            self.assertNotIn(token,self.out.getvalue())

    def test_read_only_review(self):
        self.s.params=self.s.describe_stacks(build.STACK)['Stacks'][0]['Parameters']
        self.s.params.append(dict(ParameterKey='TicketKeyId',ParameterValue=fixtures.KID))
        self.s.mode='reversed'
        repair.review(self.s)
        self.assertFalse(self.s.created or self.s.executed or self.s.calls)
        self.assertTrue(repair.RECEIPT.exists())
        self.assertEqual(len(repair.RECEIPT.read_text().strip()),64)
        self.assertIn('Verified dynamic dependency',self.out.getvalue())
        self.assertNotIn('arn:',self.out.getvalue())

    def test_single_role(self):
        self.s.mode='single'
        repair.preview(self.s)
        self.assertIn('1 listed',self.out.getvalue())

    def test_change_detail_checks(self):
        repair.preview(self.s)
        for mode in ('trust','wrongattr','static','direct','extra_detail','lambda_code','function',
                     'lambda_replace','missing','duplicate','binding','code','switched'):
            with self.subTest(mode=mode):
                self.s.mode=mode
                with self.assertRaises(live.Review):repair.apply(self.s)
                self.assertFalse(self.s.executed or self.s.calls)

    def test_protect_unreviewed(self):
        repair.preview(self.s)
        repair.RECEIPT.unlink()
        with self.assertRaises(live.Review):repair.apply(self.s)
        self.assertFalse(self.s.executed)

    def test_aftercode(self):
        repair.preview(self.s)
        self.s.mode='aftercode'
        with self.assertRaises(live.Review):repair.apply(self.s)
        self.assertTrue(self.s.executed)
        self.assertFalse(self.s.calls)

    def test_apply(self):
        repair.preview(self.s)
        repair.apply(self.s)
        self.assertEqual(self.s.calls,[build.STACK+'-refresh','customWidget-aits-cloudsight-live'])
        self.assertIn('SNAPSHOT VERIFIED',self.out.getvalue())
        with self.assertRaises(live.Review):repair.apply(self.s)
        self.s.calls.clear()
        live.verify(self.s)
        self.assertEqual(self.s.calls,['customWidget-aits-cloudsight-live'])

    def test_delayed_policy(self):
        self.s.mode='delay'
        repair.preview(self.s)
        repair.apply(self.s)
        self.assertEqual(len(self.s.calls),3)

    def test_no_early_resume(self):
        with self.assertRaises(live.Review):repair.resume(self.s)
        self.assertFalse(self.s.calls)

    def test_unsafe_source(self):
        for mode in ('badkey','drift','installed','pipe','other','busy'):
            with self.subTest(mode=mode):
                self.s.mode=mode
                with self.assertRaises(live.Review):repair.preview(self.s)
                self.assertFalse(self.s.created)

    def test_modified_plans(self):
        for mode in ('template','extra','key','replace','wrongrole'):
            with self.subTest(mode=mode):
                s=Fake()
                repair.preview(s)
                s.mode=mode
                with self.assertRaises(live.Review):repair.apply(s)
                self.assertFalse(s.executed or s.calls)

    def test_disabled_mapping(self):
        self.s.mode='disabled'
        repair.preview(self.s)
        self.assertIn('Disabled',self.out.getvalue())
        with self.assertRaises(live.Review):live.verify(self.s)
        self.assertFalse(self.s.calls)


if __name__=='__main__':
    unittest.main()
