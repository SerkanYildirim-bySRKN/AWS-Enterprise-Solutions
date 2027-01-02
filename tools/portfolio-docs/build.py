from PIL import Image
from pathlib import Path as P
from lxml import html as H
from urllib.parse import urlsplit,unquote
import base64,subprocess as sp,os,re,html,json,mimetypes
import sys
here=P(__file__).resolve().parent
root=here.parents[1]
projects={'cloudops':'CloudOps-Enterprise','docflow':'DocFlow-Enterprise','sentinel':'Sentinel-Cloud-Security','resilience':'Resilience-Cloud','cloudsight':'CloudSight-Analytics'}
if len(sys.argv)==1:
 for slug in projects:sp.run([sys.executable,str(here/'build.py'),slug],check=True)
 sys.exit()
slug=sys.argv[1]
name=projects[slug]
title=name.replace('-',' ')
p=P(os.getenv('DOCS_SOURCE',root))/'solutions'/name
prefix='../../solutions/'+name+'/'
banner='assets/'+('banner' if slug in ('resilience','cloudsight') else slug)+'.png'
extra={'simulator':'Access policy simulator','dashboard':'Analytics dashboard','journey':'Ticket journey','replay':'Incident replay'}
frames={'explorer':prefix+'architecture/index.html'}
for k in extra:
 if (p/k/'index.html').exists():frames[k]=prefix+k+'/index.html'

def enc(f):return base64.b64encode(f.read_bytes()).decode()
def data(f):return 'data:'+mimetypes.guess_type(str(f))[0]+';base64,'+enc(f)
files={'README.md':'overview'}
files.update({'docs/'+f.stem+'.md':f.stem.lower() for f in p.glob('docs/*.md')})
repo='https://github.com/SerkanYildirim-bySRKN/AWS-Enterprise-Solutions'
site='https://aws.bysrkn.com/solutions/'+name+'/'
images={}
def image(k):
 if k not in images:images[k]=prefix+k
 return k
def markup(txt):return H.fragment_fromstring(txt,create_parent='div')
def attr(s):return html.escape(s,quote=True)
def render(f,n):
 raw=(p/f).read_text()
 raw=re.sub(r'^\[Project overview\].*|^\[DocFlow overview\].*','',raw,flags=re.M)
 if n=='overview' and slug=='docflow':
  raw=raw[raw.index('DocFlow Enterprise gives'):]
  raw=raw[:raw.index('**[Explore the illustrated')]+raw[raw.index('## Architecture'):]
 elif n=='overview':
  raw=re.split(r'^# [^\n]+\n',raw,1,flags=re.M)[1]
  raw=re.sub(r'^## Project overview\s*|^\*\*\[Explore the illustrated implementation guide\].*','',raw,flags=re.M)
 src=sp.check_output(['pandoc','-f','gfm+gfm_auto_identifiers','-t','html','--no-highlight','--wrap=none'],input=raw,text=True)
 doc=markup(src)
 if n=='overview' and slug=='docflow':
  doc[1].set('class','question')
  doc[2].addnext(H.fragment_fromstring('<div class="launch"><a class="gold" href="#implementation">Illustrated implementation →</a><a href="#explorer">Architecture explorer</a><a href="#demos">▷ Portal demos</a></div>'))
  doc.insert(0,H.fragment_fromstring('<img class="hero" alt="DocFlow Enterprise — Secure serverless document processing on AWS" src="assets/docflow.png">'))
  doc.insert(1,H.fragment_fromstring('<h1 id="project-overview">Project overview</h1>'))
  doc.insert(1,doc.xpath('.//div[@class="launch"]')[0])
 elif n=='overview':
  actions='<a class="gold" href="#implementation">Illustrated implementation →</a><a href="#explorer">Architecture explorer</a>'
  actions+=''.join(f'<a href="#{k}">{extra[k]}</a>' for k in frames if k!='explorer')
  doc.insert(0,H.fragment_fromstring('<h1 id="project-overview">Project overview</h1>'))
  doc.insert(0,H.fragment_fromstring('<div class="launch">'+actions+'</div>'))
  doc.insert(0,H.fragment_fromstring(f'<img class="hero" alt="{title}" src="{banner}">'))
 for h in doc.xpath('.//*[@id]'):h.set('id',n+'--'+h.get('id'))
 for im in doc.xpath('.//img'):
  file=os.path.normpath(P(f).parent/im.get('src'))
  w,h=Image.open(p/file).size
  im.set('style',f'aspect-ratio:{w}/{h}')
  im.set('data-pic',image(file));im.attrib.pop('src')
  if 'navigation' in file:
   parent=im.getparent().getparent()
   if not P(file).name.startswith('go-'):parent.set('class','cards')
   else:
    parent.set('class','end')
    a=im.getparent();a.remove(im);a.text='↑ Back to top' if 'top' in file else 'Next →'
  elif file!=banner:
   im.set('loading','lazy')
   if im.getparent().tag!='a':
    im.set('tabindex','0');im.set('role','button');im.set('class','zoom')
 for a in doc.xpath('.//a[@href]'):
  url=a.get('href')
  if url in ['#explorer','#demos','#implementation']:continue
  u=urlsplit(url)
  if url.startswith(site+'architecture/'):a.set('href','#explorer');continue
  if url.startswith(site+'demos/'):a.set('href','#demos'+('--'+u.fragment if u.fragment else ''));continue
  if url in ['#'+k for k in frames]:continue
  if url.startswith(site) and url[len(site):].split('/')[0] in frames:
   a.set('href','#'+url[len(site):].split('/')[0]+('--'+u.fragment if u.fragment else ''));continue
  if not u.scheme:
   k=os.path.normpath(P(f).parent/unquote(u.path)) if u.path else f
   if k in files:
    a.set('href','#'+files[k]+('--'+u.fragment if u.fragment else ''));continue
   if k.endswith(('.png','.webp','.gif','.svg','.jpg')):
    if k.endswith('.svg') and (p/k).with_suffix('.png').exists():k=k[:-3]+'png';a.text='View diagram'
    a.set('href','#image');a.set('data-open',image(k))
    if n=='evidence' and 'screenshots/' in k:
     caption=a.text_content()
     a.text=None
     im=H.Element('img',{'alt':caption,'class':'thumb','data-pic':k,'loading':'lazy'})
     im.tail=caption
     a.append(im)
    continue
   if k.startswith('../'):
    url=next(('../'+x+'/index.html' for x,y in projects.items() if k.startswith('../'+y+'/')),'../../architecture/enterprise/index.html')
    a.set('href',url);continue
   else:
    assert (p/k).exists(),(f,k)
    url=repo+('/tree' if (p/k).is_dir() else '/blob')+'/main/solutions/'+name+'/'+k
  a.set('href',url);a.set('target','_blank');a.set('rel','noopener')
 if n=='evidence':
  for table in doc.xpath('.//table[.//img]'):
   for el in table.xpath('.//tr/*[2]'):el.drop_tree()
 if n=='implementation' and slug=='docflow':
  doc.xpath('.//p[@class="end"]')[-1].append(H.fragment_fromstring('<a href="#testing">View test results →</a>'))
 for el in doc.xpath('.//table|.//pre'):
  b=H.Element('div',{'class':'tablebox' if el.tag=='table' else 'codebox'});el.addnext(b);b.append(el)
  if el.tag=='pre':b.insert(0,H.fragment_fromstring('<div class="codebar"><span>Command / Source</span><button class="copy">Copy</button></div>'))
 return '<article id="'+n+'"'+(' hidden' if n!='overview' else '')+'>'+''.join(H.tostring(x,encoding='unicode') for x in doc)+'</article>'
docs=''.join(render(k,v) for k,v in files.items())
videos={}
if slug=='docflow':
 names=['Clean purchase order','JPEG receipt','Blocked upload','Malformed PDF','Retrieve results','Architecture tour']
 keys=['purchase-order','receipt','blocked','invalid','results','architecture']
 demo='<article hidden id="demos"><h1>Portal demonstrations</h1><p>Follow a submission through the employee portal. Select a recording to compare a clean upload, a blocked file and a validation error.</p><div class="clips">'
 for key,clip,f in zip(keys,names,sorted(p.glob('evidence/videos/*.mp4'))+[p/'architecture/DocFlow-AWS-Architecture.mp4']):
  videos[key]=prefix+f.relative_to(p).as_posix()
  demo+=f'<a href="#demos--{key}">{clip}</a>'
 demo+='</div><h2 id="cliptitle"></h2><video controls playsinline preload="metadata"></video><p><a href="#implementation--employee-portal">Read the employee portal chapter →</a></p></article>'
 docs+=demo
for k in frames:
 label=extra.get(k,'Architecture explorer')
 docs+=f'<article hidden id="{k}"><h1>{label}</h1><iframe title="{title} · {label}"></iframe></article>'
tree=markup(docs)
ids=set(tree.xpath('//@id'))
paths={'menu':'M3 5h18M3 12h18M3 19h18','search':'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0m-2 6 6 6','sun':'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2','moon':'M20 15A9 9 0 0 1 9 3a9.5 9.5 0 1 0 11 12Z','doc':'M5 2h10l5 5v15H5z M14 2v6h6M9 12h7m-7 4h5','grid':'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z','flow':'M9 2h6v6H9zM2 16h7v6H2zM15 16h7v6h-7zM12 8v4m-7 4v-4h14v4','play':'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M10 8l6 4-6 4Z','book':'M12 6Q8 2 2 4v15q6-2 10 2 4-4 10-2V4q-6-2-10 2v15','stack':'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5','check':'M3 12l6 6L21 5','shield':'M12 2l9 4v6q-2 7-9 10-7-3-9-10V6zM8 12l3 3 5-6','pulse':'M1 12h6l3-9 4 18 3-9h6','photo':'M2 3h20v18H2zM2 18l7-7 4 4 3-3 6 6M17 7v1','code':'M8 6l-6 6 6 6m8-12 6 6-6 6M14 3l-4 18','coin':'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16 7h-6a2.5 2.5 0 0 0 0 5h4a2.5 2.5 0 0 1 0 5H8m4-13v16'}
def icon(k):return f'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{paths[k]}"/></svg>'
nav=''
def item(k,text,i):
 global nav
 if k not in ids:return
 nav+=f'<a href="#{k}">{icon(i)}{text}</a>'
nav+='<h2>Solution</h2>'
for t in [('overview','Overview','grid'),('explorer','Architecture explorer','flow'),('overview--design-decisions','Design decisions','stack'),('demos','Portal demos','play')]:item(*t)
for k,label in extra.items():item(k,label,'play')
nav+='<h2>Implementation</h2>'
item('implementation','Illustrated guide','book')
for i,h in enumerate(tree.xpath('//article[@id="implementation"]/h2')):
 nav+='<a class="chapter" href="#'+h.get('id')+'"><span>'+str(i+1).zfill(2)+'</span>'+h.text_content()+'</a>'
nav+='<h2>Engineering</h2>'
for t in [('architecture','Architecture notes','flow'),('diagrams','Diagrams','photo'),('engineering','Engineering decisions','stack'),('security','Security controls','shield'),('operations','Operations','pulse'),('cost-optimization','Cost & lifecycle','coin'),('cleanup','Cleanup','doc')]:item(*t)
item('deployment','Deployment','doc')
nav+='<h2>Verification</h2>'
for t in [('testing','Acceptance tests','check'),('evidence','Evidence gallery','photo'),('validation','Local verification','code'),('references','AWS references','book'),('overview--source-and-evidence','Source code','code')]:item(*t)
for k,label in [('recording','Recording'),('overview--validation-results','Validation results'),('overview--recovery-test','Recovery test'),('overview--application-recovery-validation','Recovery validation'),('overview--engineering-resources','Engineering resources'),('overview--infrastructure-and-application-source','Source code')]:item(k,label,'doc')
nav+='<h2>Portfolio</h2><a href="https://aws.bysrkn.com/architecture/enterprise/" target="_blank" rel="noopener">Enterprise map ↗</a><a href="@@REPO@@" target="_blank" rel="noopener">GitHub ↗</a>'
def fold(source):
 groups=re.split(r'<h2>([^<]+)</h2>',source)[1:]
 result=''
 for title,links in zip(groups[::2],groups[1::2]):
  key='group-'+title.lower()
  start=title=='Solution'
  result+=f'<h2><button type="button" id="toggle-{key}" class="group-toggle" aria-expanded="{str(start).lower()}" aria-controls="{key}" data-panel="{key}">{title}<svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="m6 3 5 5-5 5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></button></h2>'
  result+=f'<div id="{key}" role="group" class="group-items" aria-labelledby="toggle-{key}"{" " if start else " hidden"}>{links}</div>'
 return result
nav=fold(nav)
doc=(here/'reader.html.in').read_text().replace('@@JS@@',(here/'reader.js.in').read_text()).replace('DocFlow Enterprise',title).replace('DocFlow',title.split()[0]).replace('@@DOCS@@',docs).replace('@@NAV@@',nav)
for k,v in paths.items():doc=doc.replace('@@'+k+'@@',icon(k).replace('"',"'") if k in ['moon','sun'] else icon(k))
doc=doc.replace("light?'<svg","light?\u0060<svg").replace("</svg>':'<svg","</svg>\u0060:\u0060<svg").replace("</svg>';","</svg>\u0060;")
for k,v in dict(REPO=repo+'/tree/main/solutions/'+name,BRAND=data(here/'brand.webp'),IMAGES=json.dumps(images),VIDEOS=json.dumps(videos),ARCH=json.dumps(frames)).items():doc=doc.replace('@@'+k+'@@',v)
out=root/'docs'/slug/'index.html'
out.parent.mkdir(parents=True,exist_ok=True)
doc=doc.replace('https://aws.bysrkn.com/architecture/enterprise/','../../architecture/enterprise/index.html')
out.write_text('\n'.join(line.rstrip() for line in doc.splitlines()).rstrip()+'\n')
print(title,len(images),'images')
