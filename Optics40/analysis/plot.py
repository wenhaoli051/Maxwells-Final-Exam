"""Create the offline score figure from the published per-pair table. Python standard library."""
from pathlib import Path
from html import escape
import csv,sys
BASE=Path(__file__).resolve().parents[1]
def records(table):
    with (BASE/'results'/(table+'.csv')).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def draw():
    data=records('trials')
    models={x['model_key']:x['model_label'].replace('混元 Hy4','Hunyuan Hy4') for x in records('models')}
    tasks=records('tasks')
    scores={(r['model_key'],r['question']):int(r['effective_score'])for r in data}
    if len(data)!=400 or set(scores)!={(m,t['question'])for m in models for t in tasks}:raise ValueError('Incomplete grid')
    totals={m:sum(scores[m,t['question']] for t in tasks)for m in models}
    total=sum(totals.values())
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="530" viewBox="0 0 1120 530" role="img" aria-labelledby="title desc">',
         '<title id="title">Optics40 results by model and task</title><desc id="desc">Each cell shows the selected result for one model and one task. Green shows a pass. Gray shows a failed trial.</desc>',
         '<rect width="1120" height="530" rx="16" fill="#f7f9fb"/>','<g font-family="system-ui,Arial,sans-serif" fill="#162f44">']
    def label(x,y,s,size=13,weight=400,color='#162f44',align='start'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{align}">{escape(str(s))}</text>')
    label(30,40,'Optics40   /   Results by task',24,700)
    label(30,68,f'{total} of 400 passed   ·   {100*total/400:.2f}%   ·   One result per model and task',15,500)
    label(254,101,'Retained tasks   01 – 30',14,600)
    label(782,101,'Added   31 – 40',14,600)
    label(1020,101,'Passed',14,600,align='middle')
    for j,t in enumerate(tasks):
        x=254+j*17+(17 if j>=30 else 0)
        if j%5==4 or j in (0,30):label(x+7,123,t['number'],11,500,'#536978','middle')
    for i,m in enumerate(sorted(models,key=lambda k:(-totals[k],k))):
        y=136+i*32
        label(30,y+16,models[m],14,500)
        for j,t in enumerate(tasks):
            x=254+j*17+(17 if j>=30 else 0)
            a=scores[m,t['question']]
            fill='#087969' if a else '#dee6ed'
            out.append(f'<rect x="{x}" y="{y}" width="14" height="22" rx="2" fill="{fill}"><title>{escape(m)} / {escape(t["question"])} / score {a}</title></rect>')
        label(1005,y+16,str(totals[m])+'/40',14,600,align='end')
        label(1088,y+16,f'{totals[m]*2.5:g}%',15,700,'#087969','end')
    for x,color,desc in [(32,'#087969','Passed'),(165,'#dee6ed','Did not pass')]:
        out.append(f'<rect x="{x}" y="480" width="14" height="14" rx="2" fill="{color}"/>')
        label(x+23,492,desc,13,500)
    out.append('</g></svg>\n')
    return '\n'.join(out).encode('utf-8')
if __name__=='__main__':
    content=draw()
    path=BASE/'results'/'matrix.svg'
    if '--check' in sys.argv:
        if path.read_bytes()!=content:raise SystemExit('Figure differs')
        print('Verified 400 cells')
    else:path.write_bytes(content)

