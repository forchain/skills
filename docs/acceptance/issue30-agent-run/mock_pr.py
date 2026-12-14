import argparse,json,sys
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('action',choices=['list','create']); p.add_argument('--repo',required=True); p.add_argument('--head'); p.add_argument('--base'); p.add_argument('--title'); p.add_argument('--body'); a=p.parse_args()
root=Path(__file__).parent; path=root/'mock-prs.json'; data=json.loads(path.read_text()) if path.exists() else []
if a.action=='list':
 print(json.dumps([x for x in data if x['repo']==a.repo])); sys.exit()
if (root/('deny-'+a.repo)).exists(): print('permission denied',file=sys.stderr); sys.exit(1)
if any(x['repo']==a.repo and x['head']==a.head and x['base']==a.base for x in data): print('already exists',file=sys.stderr); sys.exit(2)
record={'repo':a.repo,'head':a.head,'base':a.base,'title':a.title,'body':a.body,'id':len(data)+1}; data.append(record); path.write_text(json.dumps(data,indent=2)); print(json.dumps(record))
