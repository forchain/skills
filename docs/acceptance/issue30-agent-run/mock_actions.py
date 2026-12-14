import argparse,json
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('kind'); p.add_argument('identity'); p.add_argument('--minute',required=True,type=int); a=p.parse_args()
f=Path(__file__).with_name('actions.jsonl')
record={'minute':a.minute,'kind':a.kind,'identity':a.identity}
with f.open('a') as out: out.write(json.dumps(record)+'\n')
print(json.dumps(record))
