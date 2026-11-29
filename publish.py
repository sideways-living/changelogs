#!/usr/bin/env python3
"""Validate reviewed product histories and build a public, credential-free feed."""
import json,pathlib,datetime,re,sys,urllib.request,os,hashlib
ROOT=pathlib.Path(__file__).resolve().parent
CATEGORIES={'new','ui','fix','performance'}
PRIVATE=re.compile(r'(?:/Users/|/private/|gh[pousr]_[A-Za-z0-9]+|Bearer\s|BEGIN .*PRIVATE KEY|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})',re.I)
def validate_app(a):
 assert re.fullmatch(r'[a-z0-9_-]+',a['id']), 'Invalid product ID'
 assert isinstance(a['name'],str) and a['name'].strip()
 seen=set()
 for e in a['entries']:
  assert e['id'] not in seen,'Duplicate entry ID';seen.add(e['id'])
  datetime.date.fromisoformat(e['date'])
  assert e['kind'] in ['development','release']
  assert e.get('version') is None or re.fullmatch(r'\d+\.\d+\.\d+',e['version'])
  assert e.get('changes') or e.get('summary'),'Empty historical entry'
  for c in e.get('changes',[]):
   assert c['category'] in CATEGORIES
   assert isinstance(c['text'],str) and c['text'].strip() and not PRIVATE.search(c['text']),'Private material in public notes'
  assert not PRIVATE.search(e.get('summary','')),'Private material in summary'
 product=a['product'];assert len(product['gettingStarted'])>=1
 assert product['informationPath']=='/Products/'+a['id']
 for k in ['accessUrl','requestAccessUrl']:
  v=product.get(k);assert not v or v.startswith(('https://','mailto:')),'Unsafe product URL'
 assert product['summary'] and not PRIVATE.search(product['summary'])
 return a

def public_releases():
 """Only allowlisted public distribution feeds; never infer releases from private commits."""
 sources=json.loads((ROOT/'release-sources.json').read_text())
 exclusions=json.loads(os.getenv('CHANGELOG_EXCLUSIONS_JSON') or '{}')
 headers={'Accept':'application/vnd.github+json','User-Agent':'SidewaysLiving-ChangelogPublisher'}
 if os.getenv('GITHUB_TOKEN'):headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
 for source in sources:
  try:
   req=urllib.request.Request('https://api.github.com/repos/'+source['repository']+'/releases?per_page=100',headers=headers)
   releases=json.load(urllib.request.urlopen(req,timeout=30))
  except Exception as error:
   print('Release source unavailable:',source['repository'],type(error).__name__,file=sys.stderr);continue
  for r in releases:
   if r.get('draft') or not r.get('published_at') or not re.match(source.get('tagPattern','.*'),r['tag_name']):continue
   version=re.search(r'\d+\.\d+\.\d+',r['tag_name'])
   if not version:continue
   path=ROOT/'apps'/(source['appId']+'.json');a=json.loads(path.read_text());eid='public-release-'+str(r['id'])
   # Existing historical release metadata for the same tag/version already accounts for the event.
   if any(e['id']==eid or e.get('releaseUrl')==r['html_url'] for e in a['entries']):continue
   body=r.get('body') or '';changes=[];category='new';ignored=False
   blocked=exclusions.get(source['appId'],[])
   if any(re.search(pattern,r.get('name','')+' '+body,re.I) for pattern in blocked):continue
   for line in body.splitlines():
    if line.startswith('#'):
     heading=line.lstrip('# ').lower();ignored=any(t in heading for t in ['validation','verification','checksum','sha-','install','notes','requirements'])
     category='fix' if 'fix' in heading else 'performance' if any(t in heading for t in ['speed','performance']) else 'ui' if any(t in heading for t in ['improvement','interface',' ui']) else 'new';continue
    if ignored or not line.strip().startswith(('- ','* ')):continue
    text=line.strip()[2:].strip()
    # Exclude implementation/deployment diagnostics and any non-public-looking material.
    if not text or PRIVATE.search(text) or re.search(r'https?://|`|tests? pass|checksum|notarization submission|credentials|developer id|signing key|token|fixture|CloudPanel',text,re.I):continue
    changes.append({'category':category,'text':text[:1500]})
   if not changes:changes=[{'category':'new','text':'Published version '+version[0]+'. See the product download page for availability and release details.'}]
   dt=datetime.datetime.fromisoformat(r['published_at'].replace('Z','+00:00'))
   from zoneinfo import ZoneInfo
   a['entries'].insert(0,{'id':eid,'date':dt.astimezone(ZoneInfo('Australia/Melbourne')).date().isoformat(),'occurredAt':r['published_at'],'kind':'release','version':version[0],'changes':changes,'releaseUrl':r['html_url']})
   validate_app(a);path.write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n')

def build(check=False):
 apps=[validate_app(json.loads(p.read_text())) for p in sorted((ROOT/'apps').glob('*.json'))]
 assert len({a['id'] for a in apps})==len(apps)
 meta=json.loads((ROOT/'archive-metadata.json').read_text());meta['apps']=sorted(apps,key=lambda a:a['name'].lower())
 if not check:
  # Content-derived revision avoids changes on no-op scheduled runs.
  meta['feedRevision']=hashlib.sha256(json.dumps(apps,sort_keys=True).encode()).hexdigest()
  meta['updatedAt']=max([meta['updatedAt']]+[e['date'] for a in apps for e in a['entries']])
  (ROOT/'index.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
  (ROOT/'health.json').write_text(json.dumps({'schemaVersion':1,'feedRevision':meta['feedRevision'],'products':len(apps),'records':sum(len(a['entries']) for a in apps),'publisher':'GitHub Actions on push and hourly; local reviewed-manifest collector every 15 minutes'},indent=2)+'\n')
 print('Validated',len(apps),'product histories and',sum(len(a['entries']) for a in apps),'dated records.')
 return meta
if __name__=='__main__':
 if '--refresh-public-releases' in sys.argv:public_releases()
 build('--check' in sys.argv)
