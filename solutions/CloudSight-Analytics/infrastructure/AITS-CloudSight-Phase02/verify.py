"""AITS CloudSight phase 02. Check the archive locally and send only IaC to ValidateTemplate."""
from collections import Counter
from pathlib import Path
import argparse
import zipfile
from build import render,ROOT
from src.processor import decode,check,digest,encode,transform,SCHEMA,time_utc
REGION='us-east-1'
STACK='aits-cloudsight-analytics'
EXPECTED=dict(tickets=5,notifications=4,documents=15,policies=2,classifications=2,sentinel=3,
              document_recovery=1,ec2_recovery=1,alerts=7)

def choose():
    files=[p for p in Path.home().glob('CloudSight-private-*.zip') if p.is_file() and not p.is_symlink()]
    check(bool(files),'No private capture found in the home directory')
    if len(files)==1:
        return files[0]
    print('Several captures found. Compare UTC capture times privately.')
    for i,p in enumerate(files,1):
        with zipfile.ZipFile(p) as z:
            check(z.getinfo('manifest.json').file_size<=65536,'Oversized manifest')
            print(i,time_utc(decode(z.read('manifest.json'))['started_utc']).isoformat())
    answer=input('Choose the number of the verified capture: ').strip()
    check(answer.isdigit() and 1<=int(answer)<=len(files),'Selection required')
    return files[int(answer)-1]

def load(path):
    body=bytearray()
    names={'manifest.json'}|{k+'.jsonl' for k in SCHEMA}
    with zipfile.ZipFile(path) as z:
        check(len(z.namelist())==len(names) and set(z.namelist())==names,'Unexpected capture layout')
        check(sum(x.file_size for x in z.infolist())<=1114112,'Archive exceeds size limit')
        check(z.testzip() is None,'ZIP integrity')
        manifest=decode(z.read('manifest.json'))
        check(manifest['schema_version']==1 and manifest['status']=='CAPTURED' and
              manifest['origin']=='aits_capture' and manifest['region']==REGION and
              not manifest['issues'] and manifest['tables_captured']==8 and
              manifest['dynamodb_rows']==33 and set(manifest['sources'])==set(SCHEMA),'Manifest mismatch')
        events=manifest['sources']['alerts']
        check(events['matches']==events['kept']==7 and events['duplicates']==events['rejected']==0,
              'Alert event reconciliation')
        first=time_utc(events['start_utc'])
        last=time_utc(events['end_exclusive_utc'])
        check(first==time_utc('2026-12-25T00:00:00Z') and first<last<=time_utc('2026-12-29T00:00:00Z'),
              'Alert window')
        for src in SCHEMA:
            raw=z.read(src+'.jsonl')
            meta=manifest['sources'][src]
            check(digest(raw)==meta['sha256'],src+' checksum mismatch')
            lines=raw.splitlines()
            check(len(lines)==meta['rows']==EXPECTED[src],src+' row count mismatch')
            for line in lines:
                r=decode(line)
                check(type(r) is dict and 'dataset' not in r,src+' row structure')
                body.extend(encode(dict(r,dataset=src)))
    rows,bad,stats=transform(bytes(body))
    check(not bad and len(rows)==40 and stats['duplicates']==0,'Schema or data quality issue')
    parts={s:[r for r in rows if r['dataset']==s] for s in SCHEMA}
    check(Counter(r['source_status'] for r in parts['tickets'])=={'resolved':2,'open':1,'in_progress':2},'Ticket counts')
    check(len({r['ticket_ref'] for r in parts['tickets']})==5,'Ticket references')
    check(sum(r['priority']=='critical' and r['created_utc']=='2026-12-28T18:43:31Z'
              for r in parts['tickets'])==1,'Critical test ticket check')
    check(all(r['source_status']=='unknown' for r in parts['notifications']),'Ledger status mismatch')
    check(Counter(r['outcome'] for r in parts['documents'])=={'completed':11,'blocked':2,'validation_failed':2},'Processing counts')
    ticket=parts['document_recovery'][0]['ticket_ref']
    linked=[r for r in parts['tickets'] if r['ticket_ref']==ticket]
    check(len(linked)==1 and linked[0]['source_status']=='in_progress','Ticket link')
    refs={r['document_ref'] for r in parts['documents']}
    check(len(refs)==15 and all(r['document_ref'] in refs for r in parts['classifications']+parts['policies']),'Document references')
    check(all(r['publication']=='published' for r in parts['alerts']),'Alert count')
    check(all(first<=time_utc(r['at_utc'])<last for r in parts['alerts']),'Alert outside capture window')
    return bytes(body),parts

def template():
    text=render()
    check((ROOT/'cloudsight.yaml').read_bytes()==text.encode(),'Template differs from source')
    return text

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--offline',action='store_true',help='Omit AWS template validation')
    args=parser.parse_args()
    text=template()
    print('CloudSight | us-east-1 | Phase 02 preflight')
    print('Template matches source: PASS')
    _,parts=load(choose())
    print('ZIP and 9 source checksums: PASS')
    print('8 tables / 33 rows + 7 alert events = 40 accepted')
    print('5 tickets / 15 documents / recovery link: PASS')
    unknown=sum(x['source_status']=='unknown' for x in parts['notifications'])
    print('Ledger entries with unknown status:',unknown,'/ 4 (delivery rate omitted)')
    if not args.offline:
        import boto3
        api=boto3.client('cloudformation',region_name=REGION)
        info=api.validate_template(TemplateBody=text)
        print('CloudFormation ValidateTemplate: PASS')
        print('Required capabilities:',', '.join(info.get('Capabilities',[])) or 'none')
    print(('OFFLINE CHECKS PASSED' if args.offline else 'PREFLIGHT PASSED')+
          ' | No stack created | No capture data uploaded')

if __name__=='__main__':
    try:
        main()
    except Exception as ex:
        if type(ex)==ValueError and ex.__traceback__.tb_next:
            tb=ex.__traceback__
            while tb.tb_next:
                tb=tb.tb_next
            code=str(ex) if tb.tb_frame.f_code.co_name=='check' else type(ex).__name__
        else:
            code=getattr(ex,'response',{}).get('Error',{}).get('Code',type(ex).__name__)
        raise SystemExit('REVIEW REQUIRED | '+code)
