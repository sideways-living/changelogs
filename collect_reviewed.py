#!/usr/bin/env python3
"""Publish explicitly reviewed local manifests. Credentials stay in gh's existing keychain."""
import pathlib,json,subprocess,sys,hashlib,fcntl,datetime,os
from publish import validate_app
config=pathlib.Path(sys.argv[1]);cfg=json.loads(config.read_text());root=pathlib.Path(__file__).resolve().parent
state_path=config.with_suffix('.state.json');lock=config.with_suffix('.lock');lock.parent.mkdir(parents=True,exist_ok=True)
with lock.open('w') as held:
 try:fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:sys.exit(0)
 state=json.loads(state_path.read_text()) if state_path.exists() else {};pending=[]
 for source in cfg['sources']:
  p=pathlib.Path(source['path'])
  if not p.exists():continue
  raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
  if state.get(source['appId'])==digest:continue
  d=json.loads(raw);assert d.get('public') is True,'Manifest lacks explicit public approval';a=d['app'];assert a['id']==source['appId'];validate_app(a)
  pending.append((source,digest,a))
 if not pending:
  print('No new reviewed manifests.');sys.exit(0)
 subprocess.run(['git','-C',str(root),'pull','--ff-only'],check=True,capture_output=True)
 for source,digest,a in pending:
  p=root/'apps'/(a['id']+'.json');existing=json.loads(p.read_text());entries={e['id']:e for e in existing['entries']}
  entries.update({e['id']:e for e in a['entries']});existing['entries']=list(entries.values())
  if a.get('product'):existing['product']=a['product']
  validate_app(existing);p.write_text(json.dumps(existing,ensure_ascii=False,indent=2)+'\n')
 subprocess.run([sys.executable,str(root/'publish.py')],check=True)
 subprocess.run(['git','-C',str(root),'add','apps','index.json','health.json'],check=True)
 changed=subprocess.run(['git','-C',str(root),'diff','--cached','--quiet']).returncode
 if changed:
  subprocess.run(['git','-C',str(root),'commit','-m','Publish reviewed product changelog updates'],check=True,capture_output=True)
  subprocess.run(['git','-C',str(root),'push','origin','HEAD:main'],check=True,capture_output=True)
 # Record acknowledgement only after a successful public push.
 for source,digest,a in pending:state[source['appId']]=digest
 temp=state_path.with_suffix('.tmp');temp.write_text(json.dumps(state,indent=2));os.replace(temp,state_path)
 print('Published',len(pending),'reviewed product manifests.')
