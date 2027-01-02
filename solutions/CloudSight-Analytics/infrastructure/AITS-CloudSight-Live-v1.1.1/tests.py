"""Offline regression suite with synthetic keys and AWS responses."""
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch
import build
import live
import widget
import writer


ENV=dict(TICKETS='tickets',INCIDENTS='incidents',STREAM='stream',BUCKET='separate')
EVENT={'Records':[dict(eventName='MODIFY',eventSource='aws:dynamodb',eventSourceARN='stream',
                      dynamodb={'NewImage':{'Title':{'S':'PRIVATE-SAMPLE'}}})]}
SEED={'action':'seed'}


class Error(Exception):
    def __init__(self,code):
        self.response={'Error':{'Code':code}}


class Store:
    def __init__(self):
        self.files={}
        self.seq=0
        self.race=False
        self.interrupt=False

    def get_object(self,Bucket,Key):
        if Key not in self.files:
            raise Error('NoSuchKey')
        body,etag=self.files[Key]
        return dict(Body=io.BytesIO(body),ETag=etag)

    def put_object(self,Bucket,Key,Body,ServerSideEncryption,ContentType,**conditions):
        assert Bucket==ENV['BUCKET'] and ServerSideEncryption=='AES256'
        assert Key==writer.LATEST or Key.startswith('history/')
        if self.race and Key==writer.LATEST:
            self.race=False
            raise Error('PreconditionFailed')
        if Key==writer.LATEST and self.interrupt:
            self.interrupt=False
            self.fail_on_history=True
        if Key.startswith('history/') and getattr(self,'fail_on_history',False):
            self.fail_on_history=False
            raise Error('ServiceUnavailable')
        if 'IfNoneMatch' in conditions:
            assert conditions==dict(IfNoneMatch='*')
            if Key in self.files:
                raise Error('PreconditionFailed')
        else:
            assert Key==writer.LATEST and conditions==dict(IfMatch=self.files[Key][1])
        self.seq+=1
        self.files[Key]=(Body,str(self.seq))


class Tables:
    def __init__(self):
        self.tickets=['In progress','In progress','Resolved','Resolved','Resolved']
        self.link='PRIVATE-4'
        self.moving=False
        self.reads=0

    def scan(self,**args):
        assert args['ConsistentRead'] and args['Select']=='SPECIFIC_ATTRIBUTES'
        fields=args['ExpressionAttributeNames']
        if args['TableName']==ENV['INCIDENTS']:
            assert set(fields.values())=={'TicketId','IncidentId'}
            return {'Items':[{'IncidentId':{'S':'PRIVATE-A'},'TicketId':{'S':self.link}}]}
        assert set(fields.values())=={'TicketStatus','TicketID'}
        rows=[{'TicketID':{'S':'PRIVATE-'+str(i)},'TicketStatus':{'S':x}} for i,x in enumerate(self.tickets)]
        if args.get('ExclusiveStartKey'):
            return {'Items':rows[3:]}
        self.reads+=1
        if self.moving and self.reads%2==0:
            rows[0]['TicketStatus']['S']='Resolved'
        return {'Items':rows[:3],'LastEvaluatedKey':{'TicketID':{'S':'PRIVATE-2'}}}


class Test(unittest.TestCase):
    def setUp(self):
        self.db=Tables()
        self.s3=Store()

    def run_event(self,event=EVENT):
        with patch.object(writer.time,'sleep',lambda n:None):
            return writer.refresh(self.s3,self.db,ENV,event)

    def test_initial_state(self):
        row=self.run_event(SEED)
        self.assertEqual((row['open_count'],row['in_progress_count'],row['resolved_count']),(0,2,3))
        self.assertEqual(row['linked_state'],'resolved')
        self.assertEqual(len(self.s3.files),2)

    def test_change_and_replay(self):
        self.run_event(SEED)
        self.db.tickets[0]='Resolved'
        row=self.run_event()
        self.assertEqual((row['revision'],row['in_progress_count'],row['resolved_count']),(2,1,4))
        self.assertEqual(row['refresh_source'],'stream')
        old=self.s3.files.copy()
        self.assertFalse(self.run_event()['changed'])
        self.assertEqual(self.s3.files,old)
        self.assertTrue(all(b'PRIVATE' not in x[0] for x in self.s3.files.values()))

    def test_prebaseline_redelivery(self):
        self.run_event()
        self.assertFalse(self.run_event(SEED)['changed'])
        self.assertEqual(len(self.s3.files),2)

    def test_link_changed_same_totals(self):
        self.run_event(SEED)
        self.db.tickets[4],self.db.tickets[0]=self.db.tickets[0],self.db.tickets[4]
        row=self.run_event()
        self.assertEqual((row['linked_state'],row['revision']),('in_progress',2))

    def test_missing_ticket(self):
        self.db.link='PRIVATE-absent'
        self.assertEqual(self.run_event()['linked_state'],'unmatched')

    def test_wrong_stream(self):
        with self.assertRaisesRegex(ValueError,'EVENT_SOURCE'):
            self.run_event({'Records':[dict(EVENT['Records'][0],eventSourceARN='wrong')]})
        self.assertFalse(self.s3.files)

    def test_bad_status(self):
        self.db.tickets[1]='Unrecognized'
        with self.assertRaisesRegex(ValueError,'TICKET_STATE'):
            self.run_event()
        self.assertFalse(self.s3.files)

    def test_race(self):
        self.run_event(SEED)
        self.db.tickets[1]='Open'
        self.s3.race=True
        self.assertEqual(self.run_event()['revision'],2)
        self.assertEqual(len(self.s3.files),3)

    def test_interrupted_write(self):
        self.s3.interrupt=True
        with self.assertRaises(Error):
            self.run_event()
        self.assertEqual(len(self.s3.files),1)
        self.assertFalse(self.run_event()['changed'])
        self.assertEqual(len(self.s3.files),2)

    def test_conflict(self):
        self.run_event()
        self.s3.files['history/0000000001.jsonl']=(b'bad','0')
        with self.assertRaisesRegex(ValueError,'HISTORY_CONFLICT'):
            self.run_event()

    def test_unstable(self):
        self.db.moving=True
        with self.assertRaisesRegex(ValueError,'RETRY_REFRESH'):
            self.run_event()
        self.assertFalse(self.s3.files)

    def test_widget(self):
        self.run_event(SEED)
        self.db.tickets[0]='Resolved'
        self.run_event()
        snap,_=writer.read_current(self.s3,'separate')
        html=widget.render(snap)
        for item in ('Revision 2','+1 since live baseline','-1 since live baseline','Resolved'):
            self.assertIn(item,html)
        self.assertNotIn('PRIVATE',html)
        with self.assertRaises(ValueError):
            widget.render(dict(snap,linked_state='<script>'))

    def test_schema_history(self):
        self.run_event(SEED)
        self.db.tickets[0]='Resolved'
        self.run_event()
        r=build.render()['Resources']
        cols=r['TicketHistory']['Properties']['TableInput']['StorageDescriptor']['Columns']
        self.assertEqual([c['Name'] for c in cols],list(writer.FIELDS))
        db=sqlite3.connect(':memory:')
        db.execute("ATTACH DATABASE ':memory:' AS aits_cloudsight_analytics")
        db.execute('CREATE TABLE aits_cloudsight_analytics.ticket_snapshots ('+','.join(writer.FIELDS)+')')
        for key,(body,etag) in self.s3.files.items():
            if key.startswith('history/'):
                record=json.loads(body)
                db.execute('INSERT INTO aits_cloudsight_analytics.ticket_snapshots VALUES (?,?,?,?,?,?,?,?)',
                           [record[name] for name in writer.FIELDS])
        result=db.execute((build.ROOT/'history.sql').read_text()).fetchall()
        self.assertEqual([x[0] for x in result],[2,1])
        db.close()

    def test_package(self):
        self.assertEqual((build.ROOT/'cloudsight-live.json').read_bytes(),build.text().encode())
        resources=build.render()['Resources']
        self.assertEqual(len(resources),11)
        for k in ('Writer','Widget'):
            compile(resources[k]['Properties']['Code']['ZipFile'],'index.py','exec')
        rendered=build.text()
        for op in ('dynamodb:PutItem','dynamodb:Update','dynamodb:Delete','s3:DeleteObject','AWS::DynamoDB::Table','AWS::Lambda::Url'):
            self.assertNotIn(op,rendered)
        self.assertEqual(resources['TicketUpdates']['Properties']['StartingPosition'],'TRIM_HORIZON')

    def test_change_set(self):
        class CF:
            action='Add'
            def describe_change_set(self,**kw):
                changes=[{'ResourceChange':dict(LogicalResourceId=k,ResourceType=v['Type'],Action=self.action)}
                         for k,v in build.render()['Resources'].items()]
                return dict(StackName=build.STACK,ChangeSetId='test',Status='CREATE_COMPLETE',
                            ExecutionStatus='AVAILABLE',Parameters=[],Changes=changes)
            def get_template(self,**kw):
                return dict(TemplateBody=build.text())
        cf=CF()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(live.inspect(cf,{}),'test')
        cf.action='Modify'
        with self.assertRaises(live.Review):
            live.inspect(cf,{})


if __name__=='__main__':
    unittest.main()
