#!/usr/bin/env python3
"""Publish explicitly reviewed manifests using optimistic, per-product GitHub writes."""
import pathlib,json,subprocess,sys,hashlib,fcntl,base64,os
from publish import validate_app
config=pathlib.Path(sys.argv[1]);cfg=json.loads(config.read_text());state_path=config.with_suffix('.state.json')
def api(endpoint,body=None):
 args=['gh','api',endpoint]
 if body is not None:args+=['--method','PUT','--input','-']
 run=subprocess.run(args,input=json.dumps(body) if body is not None else None,capture_output=True,text=True)
 if run.returncode:raise RuntimeError('GitHub operation failed: '+run.stderr[:300])
 return json.loads(run.stdout)
def save_state(state):
 temp=state_path.with_suffix('.tmp');temp.write_text(json.dumps(state,indent=2));os.replace(temp,state_path)
with config.with_suffix('.lock').open('w') as held:
 try:fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:sys.exit(0)
 state=json.loads(state_path.read_text()) if state_path.exists() else {};pending=[]
 for source in cfg['sources']:
  p=pathlib.Path(source['path'])
  if not p.exists():continue
  raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
  if state.get(source['appId'])==digest:continue
  d=json.loads(raw);assert d.get('public') is True,'Manifest lacks public approval';a=d['app'];assert a['id']==source['appId'];validate_app(a)
  pending.append((source,digest,a))
 for source,digest,a in pending:
  endpoint='repos/sideways-living/changelogs/contents/apps/'+a['id']+'.json'
  for attempt in range(3):
   current=api(endpoint);existing=json.loads(base64.b64decode(current['content']));entries={e['id']:e for e in existing['entries']};entries.update({e['id']:e for e in a['entries'] if not e.get('sourceSummary')});existing['entries']=list(entries.values());validate_app(existing)
   content=json.dumps(existing,ensure_ascii=False,indent=2)+'\n'
   try:api(endpoint,{'message':'Publish reviewed '+a['name']+' history','sha':current['sha'],'branch':'main','content':base64.b64encode(content.encode()).decode()})
   except RuntimeError:
    if attempt==2:raise
    continue
   persisted=api(endpoint)
   assert json.loads(base64.b64decode(persisted['content']))==existing,'Published record did not persist'
   state[source['appId']]=digest;save_state(state);break
 print('Published',len(pending),'reviewed product manifests.' if pending else 'manifests; no changes.')
