"""CloudWatch custom widget. Reads a single aggregate object and returns HTML."""
import html
import json
import os
import re

LABELS={'open':'Open','in_progress':'In progress','resolved':'Resolved','unmatched':'Unmatched'}
COLORS=('#ffb34b','#7ebaff','#54d6b3')


def checked(data):
    counts=[data[k+'_count'] for k in ('open','in_progress','resolved')]
    if not all(type(n)==int and 0<=n<=100 for n in counts) or sum(counts)!=data['ticket_total']:
        raise ValueError('Invalid totals')
    if data['linked_state'] not in LABELS or type(data['revision'])!=int or data['revision']<1:
        raise ValueError('Invalid state')
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,6})?Z',data['observed_utc']):
        raise ValueError('Invalid observation')
    return counts


def render(data):
    counts=checked(data)
    when=html.escape(data['observed_utc'].replace('T',' ').replace('Z',' UTC'))
    linked=LABELS[data['linked_state']]
    reason={'resolved':'CloudOps now records the linked request as resolved.',
            'open':'The service desk still has an open request.',
            'in_progress':'The service desk is still working on the request.',
            'unmatched':'Check the recovery link before reporting closure.'}[data['linked_state']]
    cards=''
    for name,n,prior,color in zip(('Open','In progress','Resolved'),counts,(0,2,3),COLORS):
        width=100*n/max(1,sum(counts))
        delta=n-prior
        cards+=f"""<div style="flex:1;min-width:110px;border:1px solid #34495f;background:#112439;padding:15px;border-radius:12px">
        <div style="font-weight:bold;color:{color};font-size:15px">{name}</div>
        <div style="font-size:35px;font-weight:bold;color:white">{n}</div>
        <div style="height:7px;background:#283c52;border-radius:4px;margin:5px 0 8px"><div style="width:{width:.3f}%;height:7px;background:{color};border-radius:4px"></div></div>
        <div style="font-size:13px;color:#ccdbeb">{delta:+d} since live baseline</div></div>"""
    return f"""<div style="font-family:Arial,sans-serif;color:#f1f6ff;background:#071723;padding:18px 20px;border-radius:12px;line-height:1.45">
    <div style="color:#ffae3f;font-weight:bold;letter-spacing:1.5px;font-size:12px">AITS CLOUDSIGHT ANALYTICS &nbsp; / &nbsp; CLOUDOPS</div>
    <div style="font-weight:bold;font-size:25px;margin:5px 0">Service requests &nbsp;·&nbsp; {sum(counts)} tickets</div>
    <div style="color:#b5c9dd;font-size:13px">Last recorded change &nbsp; {when} &nbsp; · &nbsp; Revision {data['revision']}</div>
    <div style="display:flex;gap:12px;margin:16px 0;flex-wrap:wrap">{cards}</div>
    <div style="background:#172b3e;padding:12px 16px;border-left:3px solid #ff9900;font-size:14px"><b>Document recovery ticket &nbsp; · &nbsp; {linked}</b><br>{reason}</div>
    <div style="color:#aec6da;margin-top:14px;font-size:13px">Before live testing &nbsp; 0 open · 2 in progress · 3 resolved</div>
    <div style="color:#aec6da;margin-top:3px;font-size:13px">Original Athena report &nbsp; 1 open · 2 in progress · 2 resolved · recovery ticket in progress</div>
    <div style="text-align:right;color:#ffae3f;font-size:12px;font-weight:bold">by SRKN</div></div>"""


def handler(event,context):
    if isinstance(event,dict) and 'describe' in event:
        return 'AITS ticket counts from the latest CloudSight aggregate. Dashboard refresh reloads this widget.'
    import boto3
    try:
        result=boto3.client('s3').get_object(Bucket=os.environ['BUCKET'],Key='state/current.json')
        return render(json.loads(result['Body'].read(4097)))
    except Exception:
        return '<div style="padding:20px"><b>CloudSight snapshot unavailable</b><br>Check initialization and processor health. No counts are displayed.</div>'
