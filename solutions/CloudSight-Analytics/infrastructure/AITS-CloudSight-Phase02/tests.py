import io
import unittest
from src import processor as p
from verify import template
EXAMPLE=dict(dataset='tickets',record_id='tickets-001',ticket_ref='t-001',priority='high',
             status='resolved',created_utc=None,updated_utc=None)

class Conflict(Exception):
    response={'Error':{'Code':'PreconditionFailed'}}
class Store:
    def __init__(self):
        self.files={}
    def put_object(self,Bucket,Key,Body,IfNoneMatch,ServerSideEncryption):
        if Key in self.files:
            raise Conflict()
        self.files[Key]=Body
    def get_object(self,Bucket,Key):
        return {'Body':io.BytesIO(self.files[Key])}

class Test(unittest.TestCase):
    def test_template(self):
        self.assertLessEqual(len(template().encode()),51200)
    def test_valid_bad_duplicate(self):
        a=p.encode(EXAMPLE)
        b=p.encode(dict(EXAMPLE,record_id='tickets-002',ticket_ref='t-002'))
        _,bad,stats=p.transform(a+b+a+b'{\n')
        self.assertEqual(stats,dict(input_rows=4,accepted=2,rejected=1,duplicates=1))
        self.assertEqual(bad,[dict(line=4,reason='JSON')])
    def test_conflict(self):
        with self.assertRaisesRegex(ValueError,'CONFLICTING_ID'):
            p.transform(p.encode(EXAMPLE)+p.encode(dict(EXAMPLE,status='open')))
    def test_unknown_field(self):
        row=dict(EXAMPLE,description='private')
        self.assertEqual(p.transform(p.encode(row))[1],[{'line':1,'reason':'SCHEMA'}])
    def test_replay(self):
        s=Store()
        body=p.encode(EXAMPLE)
        s.files['raw/test/events.jsonl']=body
        event={'batch':'test','sha256':p.digest(body)}
        first=p.process(s,'test',event)
        self.assertEqual(p.process(s,'test',event),first)
        self.assertEqual(len(s.files),3)
        with self.assertRaisesRegex(ValueError,'INPUT_CHANGED'):
            p.process(s,'test',dict(event,sha256='0'*64))
    def test_time(self):
        row=dict(dataset='document_recovery',record_id='document_recovery-001',status='local_recovered',
                 ticket_ref='t-001',integrity_verified=True,occurred_utc='2026-12-28T05:47:05Z',
                 approved_utc='2026-12-28T06:18:23.805Z',validated_utc='2026-12-28T06:18:26.035Z',
                 detected_utc=None,notified_utc=None,reported_occurrence_seconds=1881)
        self.assertEqual(p.convert(row)['approval_to_validation_ms'],2230)
        with self.assertRaisesRegex(ValueError,'TIME_ORDER'):
            p.convert(dict(row,validated_utc='2026-12-28T05:40:00Z'))
    def test_alert(self):
        row=dict(dataset='alerts',record_id='alert-001',action='original_download',outcome='denied',
                 publication='published',at_utc='2026-12-26T17:41:00Z')
        self.assertEqual(p.convert(row)['event_action'],'original_download')
        with self.assertRaisesRegex(ValueError,'ALERT'):
            p.convert(dict(row,outcome='allowed'))
    def test_key(self):
        with self.assertRaisesRegex(ValueError,'BATCH'):
            p.process(Store(),'test',dict(batch='../file',sha256='x'))
if __name__=='__main__':
    unittest.main()
