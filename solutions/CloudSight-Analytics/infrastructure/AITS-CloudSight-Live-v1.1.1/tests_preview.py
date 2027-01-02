"""Verify that the preview path cannot execute a change set, even with a clean preflight."""
from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch
import build
import live


class Absent(Exception):
    response={'Error':{'Code':'EntityNotFoundException'}}


KID='aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'
KEY='arn:aws:kms:us-east-1:000000000000:key/'+KID


class Mock:
    def __init__(self):
        self.mode='clean'
        self.created=False

    def client(self,kind):
        return self

    def describe_stack_resource(self,StackName,LogicalResourceId):
        if LogicalResourceId=='DataKey':
            return dict(StackResourceDetail=dict(LogicalResourceId=LogicalResourceId,ResourceType='AWS::KMS::Key',
                   PhysicalResourceId=KID,ResourceStatus='CREATE_COMPLETE'))
        return dict(StackResourceDetail=dict(LogicalResourceId=LogicalResourceId,ResourceType='AWS::DynamoDB::Table',
                 ResourceStatus='CREATE_COMPLETE',PhysicalResourceId='test-'+LogicalResourceId))

    def describe_table(self,TableName):
        arn='arn:aws:dynamodb:us-east-1:000000000000:table/'+TableName
        return dict(Table=dict(TableArn=arn,TableStatus='ACTIVE',LatestStreamArn=arn+'/stream/test',
                   SSEDescription=dict(KMSMasterKeyArn=KEY,Status='ENABLED',SSEType='KMS'),
                   StreamSpecification=dict(StreamEnabled=True,StreamViewType='NEW_AND_OLD_IMAGES')))

    def describe_key(self,KeyId):
        assert KeyId==KEY
        return dict(KeyMetadata=dict(Arn=KEY,KeyId=KID,KeyState='Enabled',KeyUsage='ENCRYPT_DECRYPT',KeyManager='CUSTOMER'))

    def describe_stacks(self,StackName):
        out=dict(DatabaseName=build.DATABASE,WorkGroupName=build.WORKGROUP)
        return dict(Stacks=[dict(StackName=StackName,StackStatus='CREATE_COMPLETE',
                                 Outputs=[dict(OutputKey=k,OutputValue=v) for k,v in out.items()])])

    def list_event_source_mappings(self,EventSourceArn):
        row=dict(State='Enabled',UUID='notify',FunctionArn='arn:test:function:notify')
        return dict(EventSourceMappings=[row]*(2 if self.mode=='busy' else 1))

    def list_stack_resources(self,StackName):
        return dict(StackResourceSummaries=[dict(ResourceType='AWS::Lambda::EventSourceMapping',
                                                  PhysicalResourceId='notify' if self.mode!='other' else 'unknown')])

    def list_pipes(self,SourcePrefix):
        return dict(Pipes=[{'Source':SourcePrefix}] if self.mode=='pipe' else [])

    def list_dashboards(self,DashboardNamePrefix):
        return dict(DashboardEntries=[dict(DashboardName=build.DASHBOARD)] if self.mode=='name' else [])

    def get_table(self,**kwargs):
        if self.mode=='table':
            return {}
        raise Absent()

    def validate_template(self,TemplateBody):
        assert TemplateBody==build.text()

    def create_change_set(self,**params):
        assert params['ChangeSetType']=='CREATE' and params['StackName']==build.STACK
        self.created=True
        self.params=params

    def get_waiter(self,name):
        assert name=='change_set_create_complete'
        return self

    def wait(self,**args):
        pass

    def describe_change_set(self,**params):
        return dict(StackName=build.STACK,Parameters=self.params['Parameters'],ChangeSetId='review',
            Status='CREATE_COMPLETE',ExecutionStatus='AVAILABLE',Changes=[
            {'ResourceChange':dict(ResourceType=v['Type'],LogicalResourceId=k,Action='Add')}
            for k,v in build.render()['Resources'].items()])

    def get_template(self,**params):
        return dict(TemplateBody=build.render())


class Preview(unittest.TestCase):
    def run_case(self,mode):
        s=Mock()
        s.mode=mode
        data={'schema':1,'batch':'capture-v1','baseline':live.START,'report_sha256':live.source.REPORT_DIGEST,
              'receipt_sha256':'expected'}
        with patch.object(live.source,'local_file',return_value=data),patch.object(live.source,'original',return_value='expected'),redirect_stdout(io.StringIO()) as output:
            if mode=='clean':
                live.preview(s)
                self.assertTrue(s.created)
                self.assertIn('PREVIEW VERIFIED',output.getvalue())
            else:
                with self.assertRaises(live.Review):
                    live.preview(s)
                self.assertFalse(s.created)
            self.assertNotIn('arn:',output.getvalue())

    def test_preview(self): self.run_case('clean')
    def test_readers(self): self.run_case('busy')
    def test_unknown_mapping(self): self.run_case('other')
    def test_existing_pipe(self): self.run_case('pipe')
    def test_existing_dashboard(self): self.run_case('name')
    def test_existing_table(self): self.run_case('table')


if __name__=='__main__': unittest.main()
