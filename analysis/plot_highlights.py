"""Recreate the six README figures and three supporting diagrams using Python 3.11+."""
import argparse
import csv
import math
from html import escape
from itertools import combinations
from pathlib import Path
from statistics import median, quantiles

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'analysis' / 'figure_data'
RESULTS = ROOT / 'Optics40' / 'results'
INK, TEAL, RED, MUTED = '#292622', '#136967', '#9d3b26', '#5e5c57'
LINE, BG, SOFT, GREY = '#d6d2ca', '#fbfaf7', '#e9e6de', '#8a8881'
SERIF = 'Georgia, Times New Roman, serif'
SANS = 'Arial, Helvetica, sans-serif'
OUTPUTS = {}


def read(filename, folder=DATA):
    with (folder / (filename + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def require(test, label):
    if not test:
        raise ValueError(label)


trials = read('trials', RESULTS)
tasks = {int(t['number']): t for t in read('tasks', RESULTS)}
names = {m['model_key']: m['model_label'] for m in read('models', RESULTS)}
sc = {(int(r['number']), r['model_key']): int(r['effective_score']) for r in trials}
require(len(trials) == len(sc) == 400 and set(sc) == {(i, k) for i in range(1,41) for k in names}, 'Trial matrix')
require(set(sc.values()) == {0,1}, 'Scores')
counts = {k: sum(sc[i,k] for i in tasks) for k in names}
order = sorted(names, key=lambda k: (-counts[k], names[k]))
require(len(names) == 10 and sum(counts.values()) == 87, 'Release totals')
for n in (22, 15, 14):
    require([k for k in order if sc[n,k]] == ([] if n == 14 else ['gpt-astra']), f'Task {n} scores')


class Figure:
    """All coordinates are in a 1120-unit view box. Every graphic has a text alternative."""
    def __init__(self, h, title, desc):
        self.svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{h}" viewBox="0 0 1120 {h}" role="img" aria-labelledby="ttl dsc">',
                    f'<title id="ttl">{escape(title)}</title><desc id="dsc">{escape(desc)}</desc>']
        self.rect(0, 0, 1120, h, BG)
        self.line(0, 1, 1120, 1, LINE)
        self.line(0, h-1, 1120, h-1, LINE)

    def add(self, s):
        self.svg.append(s)

    def text(self, x, y, s, size=18, fill=INK, weight=400, anchor='start', serif=False, spacing=0):
        self.add(f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-family="{SERIF if serif else SANS}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{spacing}">{escape(str(s))}</text>')

    def line(self, x1, y1, x2, y2, color=LINE, w=1, extra=''):
        self.add(f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{color}" stroke-width="{w}" {extra}/>')

    def rect(self, x, y, w, h, fill, rx=0):
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" fill="{fill}"/>')

    def dot(self,x,y,r,fill=INK,edge='none',width=1):
        self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{fill}" stroke="{edge}" stroke-width="{width}"/>')

    def path(self, d, fill='none', color='none', w=1, extra=''):
        self.add(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{w}" {extra}/>')

    def tag(self,x,y,s,color=RED):
        self.text(x,y,s,15,color,700,spacing=1.6)

    def header(self, tag, heading, note=''):
        self.tag(32,35,tag)
        self.text(32,78,heading,34,INK,400,serif=True)
        if note:
            self.text(1088,74,note,19,RED,700,'end')
        self.line(32,101,1088,101)

    def finish(self, name):
        OUTPUTS['assets/'+name+'.svg'] = '\n'.join(self.svg+['</svg>',''])


def fiber():
    v = {r['quantity']:float(r['value']) for r in read('task22')}
    require(v['gap_lower'] < v['core_mode'] < v['gap_upper'], 'Mode inside gap')
    ratio = v['fine_decay_ratio']
    require(abs(v['baseline_decay']/v['design_decay']-ratio) < .04, 'Rounded decay rates')
    energy = v['winding_energy']/v['control_energy']
    f = Figure(462, 'A guided mode in a Dirac-vortex fiber',
               'Astra alone passed. The normalized mode frequency lies inside the sampled common gap. At fixed axial wavevector the monotonic control decays about 9.2 times as fast. In a separate pulse experiment the winding design retains 22.3 times the core energy of the control at one time.')
    f.header('22    /    OPTICAL FIBERS', 'Light confined by a winding pattern', '1 of 10 passed')
    # Generic lattice and phase arrow. These are not a submitted cross section.
    f.add('<defs><radialGradient id="glow"><stop stop-color="#fcba63"/><stop offset="0.42" stop-color="#eb9155" stop-opacity=".56"/><stop offset="1" stop-color="#f4c778" stop-opacity="0"/></radialGradient></defs>')
    x0,y0 = 172,248
    f.dot(x0,y0,122,'#f2eee6','#b3aca2',1.3)
    for j in range(-7,8):
        for i in range(-7,8):
            x,y=20.0*(i+0.5*(j%2)),17.32*j
            r=math.hypot(x,y)
            if r>113 or r<29:
                continue
            f.dot(x0+x,y0+y,6.6,'#fffefa','#55554d',1.15)
    f.dot(x0,y0,75,'url(#glow)')
    f.path('M 135 270 A 43 43 0 1 1 199 281','none',RED,3)
    f.path('M 191 286 L 200 273 L 206 283 Z',RED)
    f.dot(x0,y0,5,RED)
    f.text(x0,398,'Phase winding around the core',17,INK,600,'middle')
    f.text(x0,421,'Conceptual cross section',16,MUTED,400,'middle')
    f.line(324,125,324,430)
    f.tag(354,144,'SAMPLED CLADDING GAP')
    f.text(1086,144,'Normalized frequency',17,MUTED,400,'end')
    lo, hi, core = v['gap_lower'],v['gap_upper'],v['core_mode']
    x=449+531*(core-lo)/(hi-lo)
    f.rect(355,184,731,20,SOFT)
    f.rect(449,184,531,20,'#b8d8d1')
    for xx, value in [(449,lo),(980,hi)]:
        f.line(xx,179,xx,210,TEAL,1.5)
        f.text(xx,230,f'{value:.5f}',17,MUTED,400,'middle')
    f.dot(x,194,8,RED,'#fff',2)
    f.text(x,176,f'Core mode  {core:.5f}',18,RED,700,'middle')
    f.line(354,252,1088,252)
    f.line(724,273,724,425)
    for left, label, row1, row2, val1,val2,summary,annotation in [
        (354,'TEMPORAL DECAY','Baseline','Astra',v['baseline_decay'],v['design_decay'],f'{ratio:.1f}×','slower decay'),
        (749,'CORE ENERGY','No winding','Winding',v['control_energy'],v['winding_energy'],f'{energy:.1f}×','as much at one instant')]:
        f.tag(left,288,label)
        f.text(left,339,summary,40,TEAL,400,serif=True)
        f.text(left+122,337,annotation,17,INK)
        for j,(lab,val) in enumerate([(row1,val1),(row2,val2)]):
            y=375+36*j
            f.text(left,y,lab,17)
            f.rect(left+104,y-12,152*val/max(val1,val2),12,TEAL if j else '#aaa49b')
            f.text(left+335,y,f'{val/max(val1,val2):.3f}',17,TEAL if j else INK,600,'end')
    f.text(1086,446,'Bars are relative to the larger value in each comparison.',15,MUTED,400,'end')
    f.finish('cases/task22_fiber')


def filter_case():
    raw = {r['model_key']:r for r in read('task14_checks')}
    errors = read('task14_errors')
    require(set(raw)==set(order) and sum(r['checks_passed']=='19' for r in raw.values())==3, 'Check matrix')
    f=Figure(547,'How a photonic crystal missed verification',
             'Three systems met 19 of 20 checks. Astra passed the image error limit but exceeded two other error limits. DeepSeek was outside the specified wavevector range before grading.')
    f.header('14    /    IMAGING & MICROSCOPY','Three systems met 19 of 20 checks', '0 of 10 passed')
    f.tag(32,139,'FOUR GROUPS OF CHECKS')
    f.line(599,124,599,512)
    for xi,lab in zip([287,354,416,478,550],['Edge','Modes','Bands','Image','Total']):
        f.text(xi,174,lab,16,MUTED,600,'middle')
    seq = sorted(order,key=lambda k:-int(raw[k]['checks_passed'] or -1))
    for i,k in enumerate(seq):
        row=raw[k]
        y=205+i*30
        f.text(32,y+5,names[k],17,INK,700 if k=='gpt-astra' else 400)
        for j,field in enumerate(['response','gamma_modes','bands','image']):
            x=[287,354,416,478][j]
            code=row[field]
            if code=='pass':
                f.dot(x,y,9,TEAL)
                f.path(f'M{x-4},{y} l3,3 5,-6','none','white',1.9)
            elif code=='fail':
                f.rect(x-9,y-9,18,18,'#efe0d9',2)
                f.path(f'M{x-4},{y-4} l8,8 m0,-8 l-8,8','none',RED,2.1)
            else:
                f.line(x-7,y,x+7,y,GREY,2)
        n=row['checks_passed']
        f.text(550,y+5,(n+'/20') if n else '—',17,INK,600,'middle')
    f.text(32,520,'A dash marks a submission rejected before full grading.',16,MUTED)
    f.tag(629,139,'GPT-6.2 ASTRA   /   SELECTED ERRORS')
    f.text(629,177,'Each bar shows error divided by its limit.',17,MUTED)
    scale=110
    for j,e in enumerate(errors):
        y=224+j*97
        val,cap=float(e['value']),float(e['upper_limit'])
        col=TEAL if val<=cap else RED
        f.text(629,y,e['measure'],18,INK,600)
        lab=f'{val:g}% / {cap:g}%' if j!=2 else f'{val:.3f} / {cap:.3f} HWHM'
        f.text(1086,y,lab,16,col,600,'end')
        f.rect(630,y+18,4*scale,16,'#e9e7e1')
        f.rect(630,y+18,val/cap*scale,16,col)
        f.line(630+scale,y+10,630+scale,y+41,INK,1.8)
    for n in range(5):
        f.text(630+scale*n,490,'Limit' if n==1 else f'{n}×',16,INK if n==1 else MUTED,600 if n==1 else 400,'middle')
    f.text(629,520,'Lower is better. Values above 1× fail the check.',16,MUTED)
    f.finish('cases/task14_filter')


def sweep():
    rows=read('task14_convergence')
    f=Figure(376,'Convergence of the transmission matrix',
             'Relative complex matrix difference from order eight for each of eight truncation orders. Astra submitted at order one.')
    f.header('14    /    NUMERICAL RESOLUTION', 'The final fields still used the first solver setting')
    px=lambda n:105+132*(n-1)
    py=lambda pct:300-2.6*pct
    for value in [0,20,40,60]:
        f.line(80,py(value),1066,py(value))
        f.text(66,py(value)+6,f'{value}%',16,MUTED,400,'end')
    pts=[(int(r['order']),float(r['relative_error_pct'])) for r in rows]
    f.path('M'+' L'.join(f'{px(n)} {py(val)}' for n,val in pts),'none',TEAL,2.5)
    for n,val in pts:
        x,y=px(n),py(val)
        f.dot(x,y,7 if n==1 else 5,RED if n==1 else TEAL)
        f.text(x,y-15,f'{val:g}%',17,RED if n==1 else INK,600,'middle')
        f.text(x,332,f'm = {n}',17,RED if n==1 else INK,600 if n==1 else 400,'middle')
    f.text(105,355,'Submitted',15,RED,600,'middle')
    f.text(1029,355,'Comparator',15,MUTED,600,'middle')
    f.text(1066,139,'Transmission matrix difference relative to m = 8',17,MUTED,400,'end')
    f.finish('cases/task14_convergence')


def triplet():
    data=read('task15')
    left={r['model_key']:float(r['nominal_mtf']) for r in data}
    right={r['model_key']:float(r['tolerance_mtf']) for r in data}
    seq1,seq2=sorted(left,key=left.get,reverse=True),sorted(right,key=right.get,reverse=True)
    swaps=sum((left[x]-left[y])*(right[x]-right[y]) < 0 for x,y in combinations(left,2))
    require(swaps==15 and len(left)==8 and seq1[3]==seq2[0]=='gpt-astra', 'Lens rank reversal')
    f=Figure(543,'Eight triplet lenses under two test protocols',
        'At 20 line pairs per millimeter, Astra moves from fourth to first in the tolerance test and Fable from first to third. Fifteen of 28 pairs change order.')
    f.header('15    /    IMAGING & MICROSCOPY', 'Lens rankings under manufacturing tolerances', '1 of 10 passed')
    f.tag(32,144,'NOMINAL MTF')
    f.text(1087,144,'WORST TOLERANCE MTF',15,RED,700,'end',spacing=1.6)
    f.text(560,144,'20 line pairs per millimeter',17,MUTED,400,'middle')
    def ypos(i):
        return 186+i*39
    colors={'gpt-astra':TEAL,'claude-fable':RED}
    for k in sorted(left,key=lambda k:k in colors):
        i,j=seq1.index(k),seq2.index(k)
        y,z=ypos(i),ypos(j)
        col=colors.get(k,'#aaa79f')
        stroke=3.6 if k in colors else 1.8
        f.path(f'M 350 {y} C 457 {y}, 663 {z}, 770 {z}','none',BG,stroke+3)
        f.path(f'M 350 {y} C 457 {y}, 663 {z}, 770 {z}','none',col,stroke)
        f.dot(350,y,5,col)
        f.dot(770,z,5,col)
        ink=colors.get(k,INK)
        bold=700 if k in colors else 400
        f.text(32,y+6,i+1,17,MUTED)
        f.text(64,y+6,names[k],18,ink,bold)
        f.text(330,y+6,f'{left[k]:.3f}',18,ink,bold,'end')
        f.text(788,z+6,f'{right[k]:.3f}',18,ink,bold)
        f.text(867,z+6,names[k],18,ink,bold)
        f.text(1088,z+6,j+1,17,MUTED,400,'end')
    f.line(32,486,1088,486)
    f.text(32,520,f'{swaps} of 28 pairs reversed order.',19,RED,700)
    f.text(1088,520,'Eight comparable designs. Field and pupil sampling differ between tests.',17,MUTED,400,'end')
    f.finish('cases/task15_lens')


def domains():
    f=Figure(630,'Pass rate by optical domain',
             'Domain pass rates for 10 systems. Each column uses its own task count. The pooled rate is 10 percent in imaging and 30 percent in fibers.')
    f.header('RESULTS    /    OPTICAL DOMAINS', 'Pass rates across eight areas of optics', f'Overall pass rate {sum(counts.values()) / len(trials):.2%}')
    labels=['Fields','Materials','Integrated','Imaging','Metrology','Fibers','Lasers','Nonlinear']
    groups=[[i for i,t in tasks.items() if t['domain']==f'O{n}'] for n in range(1,9)]
    pal=['#ecebe7','#d7e6e1','#b5d6cf','#8ebfb6','#5ca29a','#33867f','#176f69','#125953','#103f3e']
    f.text(32,170,'System',18,MUTED,600)
    def x(j):return 270+j*103+50
    for j,(label,g) in enumerate(zip(labels,groups)):
        f.text(x(j),136,f'O{j+1}',16,RED,700,'middle')
        f.text(x(j),162,label,17,INK,600,'middle')
        f.text(x(j),185,f'{len(g)} tasks',15,MUTED,400,'middle')
    for i,k in enumerate(order+['all']):
        avg=k=='all'
        y=200+34*i+(11 if avg else 0)
        if avg:f.line(32,y-7,1088,y-7)
        f.text(32,y+22,'All systems' if avg else names[k],18,INK,700 if avg else 400)
        for j,g in enumerate(groups):
            models=order if avg else [k]
            n=len(models)*len(g)
            total=sum(sc[idx,model] for idx in g for model in models)
            rate=total/n
            if not avg:
                f.rect(x(j)-50,y,100,32,pal[math.ceil(rate*8)])
            f.text(x(j),y+22,format(100*rate,'.0f')+'%',17,TEAL if avg else ('white' if rate>.5 else INK),700 if avg else 500,'middle')
    f.text(32,611,'Cells show the share of tasks passed, rounded to the nearest percent.',16,MUTED)
    for j in range(9):
        f.rect(808+j*23,596,23,15,pal[j])
    f.text(796,610,'0%',15,MUTED,400,'end')
    f.text(1027,610,'100%',15,MUTED)
    f.finish('figures/domain_performance')


def failures():
    groups=[(r['category'],int(r['runs'])) for r in read('failures')]
    passed=sum(counts.values())
    n=len(trials)
    post=sum(v for _,v in groups[:3])
    met=passed+post
    require(met+groups[3][1]==n and post==80,'Failure group totals')
    f=Figure(471,'What happened after the primary target was met?',
             f'{met/n:.2%} of attempts met the primary optical target. Of those, {passed/met:.1%} passed every check and {post/met:.1%} failed a further check. The bars show the causes of these later failures.')
    f.header('RESULTS    /    INDEPENDENT VERIFICATION','From the main optical target to a verified pass')
    f.tag(32,141,'ALL ATTEMPTS')
    f.tag(648,141,'WHY FURTHER CHECKS FAILED')
    # Ribbon widths use the full trial table. The second split is conditional on meeting the target.
    scale=.62
    a=166
    b=a+met*scale
    c=b+(n-met)*scale
    f.rect(32,a,12,c-a,INK)
    def ribbon(x0,x1,y0,y1,thick,color):
        m=(x0+x1)/2
        f.path(f'M{x0},{y0} C{m},{y0} {m},{y1} {x1},{y1} v{thick} C{m},{y1+thick} {m},{y0+thick} {x0},{y0+thick} Z', color)
    ribbon(44,195,a,a,(b-a),'#acd0c8')
    ribbon(44,195,b,b+12,c-b,'#e3dfd8')
    f.rect(195,a,10,b-a,TEAL)
    f.rect(195,b+12,10,c-b,'#a59e92')
    ribbon(205,379,a,a,passed*scale,'#badbd3')
    ribbon(205,379,a+passed*scale,a+passed*scale+13,post*scale,'#ebc3b2')
    f.rect(379,a,10,passed*scale,TEAL)
    f.rect(379,a+passed*scale+13,10,post*scale,RED)
    f.text(119,211,f'{met/n:.2%}',28,INK,700,'middle',True)
    f.text(119,235,'met target',16,INK,600,'middle')
    f.text(407,168,'Of those meeting the target',14,MUTED,600)
    f.text(407,203,f'{passed/met:.1%} passed',20,TEAL,700)
    f.text(407,265,f'{post/met:.1%} failed',20,RED,700)
    f.text(119,349,f'{(n-met)/n:.2%}',28,INK,700,'middle',True)
    f.text(119,374,'other failures',16,INK,600,'middle')
    f.text(231,353,f'{passed/n:.2%}',49,TEAL,400,serif=True)
    f.text(232,387,'of all attempts passed',19)
    f.text(232,413,'every check.',19)
    f.line(603,128,603,426)
    for j,(lab,v) in enumerate(groups[:3]):
        y=194+82*j
        f.text(648,y,lab,19,INK,600)
        f.text(1088,y,f'{v} / {post}',18,RED,700,'end')
        f.rect(648,y+15,440,15,'#efe9e0')
        f.rect(648,y+15,440*v/post,15,RED)
    f.text(648,430,'Each run is counted once, by its primary cause.',16,MUTED)
    f.finish('figures/verification_failures')


def resources():
    f=Figure(585,'Solve time, recorded tokens and pass rate',
        'Each row summarizes all 40 runs for one system. Points show medians. Lines span the middle half of the observations. Time excludes setup and grading. Recorded tokens include known inputs and outputs.')
    f.header('RESULTS    /    COMPUTATIONAL RESOURCES','Time and tokens per attempt', '40 attempts per system')
    f.text(32,141,'System',18,INK,600)
    f.text(262,141,'Solve time  ·  minutes',18,INK,600)
    f.text(640,141,'Known tokens  ·  millions',18,INK,600)
    f.text(1086,141,'Pass rate',18,INK,600,'end')
    panels=[(262,180,TEAL),(640,45,RED)]
    for x,maxx,col in panels:
        for i in range(4):
            xx=x+i*80
            f.line(xx,185,xx,515,LINE,1,'stroke-dasharray="3 4"')
            f.text(xx,175,int(maxx*i/3),16,MUTED,400,'middle')
    for i,k in enumerate(order):
        y=203+i*33
        f.text(32,y+6,names[k],18)
        sub=[r for r in trials if r['model_key']==k]
        values=[[float(r['solve_seconds'])/60 for r in sub],[int(r['known_total_tokens'])/1e6 for r in sub]]
        for (x,m,col),vs in zip(panels,values):
            a,b,c = quantiles(vs, n=4,method='inclusive')
            require(0<=a<=b<=c<=m,'Quartile range')
            to_x=lambda value: x+240*value/m
            f.line(to_x(a),y,to_x(c),y,col,3)
            for v in [a,c]:
                f.line(to_x(v),y-5,to_x(v),y+5,col,1.6)
            f.dot(to_x(b),y,6.3,col,BG,1.4)
            f.text(x+307,y+6,f'{b:.1f}',18,col,600,'end')
        f.text(1086,y+6,f'{counts[k]*2.5:g}%',18,INK,600,'end')
    f.line(32,524,1088,524)
    f.line(35,555,90,555,TEAL,3)
    f.dot(62,555,6,TEAL,BG,1.5)
    f.text(106,561,'Median and middle 50% of attempts, including failures',17,INK)
    flagged=sum(int(r['unknown_or_violation'])>0 for r in trials)
    f.text(1086,561,f'{flagged} records carry usage flags.',17,MUTED,400,'end')
    f.finish('figures/resource_efficiency')



def edge_demo():
    f=Figure(443,'A spatial filter that selects edges',
             'Three smooth circular targets illustrate the magnitude of the ideal Laplacian. The photonic-crystal membrane and its backing are schematic.')
    f.header('14    /    OPTICAL PRINCIPLE', 'What should the filter transmit?', 'Analytic illustration')
    # For a smooth disk u = 1/(1+exp((r²-R²)/s)), plot u and the
    # normalized absolute value of its exact two-dimensional Laplacian.
    for k in (0,1):
        f.add(f'<defs><radialGradient id="disk{k}">')
        def amplitude(t):
            r=t*1.42
            s=.092
            u=1/(1+math.exp((r*r-1)/s))
            return abs(u*(1-u)*(1-r*r*(1-2*u)/s)) if k else u
        top=max(amplitude(j/160) for j in range(161))
        for j in range(161):
            a=amplitude(j/160)/top
            rgb=tuple(round(low+(hi-low)*a) for low,hi in zip((25,44,51),(255,239,196)))
            f.add(f'<stop offset="{j/160:g}" stop-color="rgb({rgb[0]},{rgb[1]},{rgb[2]})"/>')
        f.add('</radialGradient></defs>')
    for x,k,lab in [(32,0,'Input field'),(802,1,'Ideal edge magnitude')]:
        f.rect(x,142,286,197,'#192c33',4)
        for xx,yy,r in [(85,242,77),(201,197,46),(210,291,38)]:
            f.dot(x+xx,yy,r,f'url(#disk{k})')
        f.text(x+143,376,lab,21,INK,600,'middle')
    for x in (329,727):
        f.line(x,243,x+54,243,RED,2.3)
        f.path(f'M{x+50} 237 l12 6 -12 6 z',RED)
    # Oblique projection of a generic membrane, air spacer and substrate.
    for y,thickness,col in [(243,26,'#aecac5'),(162,19,'#ece4d5')]:
        def corners(dx,dy):
            return f'M{440+dx} {y+dy} l177 0 62 61 -177 0 Z'
        f.path(f'M 502 {y+61} h177 v{thickness} h-177 Z','#b4aea5',INK,1)
        f.path(f'M440 {y} l62 61 v{thickness} l-62 -61 Z','#dbd5c9',INK,1)
        f.path(corners(0,0),col,INK,1.4)
    for i in range(9):
        for j in range(6):
            xx=456+18.6*i+j*9.5
            yy=169+j*9.4
            f.add(f'<ellipse cx="{xx:g}" cy="{yy:g}" rx="6.3" ry="3.3" fill="#fcfaf5" stroke="#5f5147" stroke-width="1.3"/>')
    f.text(562,376,'Perforated slab',21,INK,600,'middle')
    f.text(560,416,'Smooth test disks and the ideal mathematical response. Each disk is normalized separately.',17,MUTED,400,'middle')
    f.finish('cases/task14_edges')


def lens_demo():
    f=Figure(421,'Fixed plane triplet and contrast transfer',
        'Paraxial three-lens schematic. Sinusoidal patterns illustrate the recorded nominal and worst tolerance contrast of Fable and Astra at 20 line pairs per millimeter.')
    f.header('15    /    OPTICAL PRINCIPLE', 'Reading contrast at a fixed detector', 'Schematic')
    f.line(535,126,535,378)
    f.tag(32,144,'THREE AIR-SPACED ELEMENTS')
    f.tag(562,144,'CONTRAST AT 20 LINE PAIRS PER MILLIMETER')
    plane=252
    f.line(32,plane,500,plane,GREY,1,'stroke-dasharray="6 6"')
    for x,R,positive in [(141,79,True),(241,57,False),(341,52,True)]:
        edge,apex=(3,30) if positive else (22,-11)
        d=f'M{x-edge},{plane-R} Q{x-apex},{plane} {x-edge},{plane+R} H{x+edge} Q{x+apex},{plane} {x+edge},{plane-R} Z'
        f.path(d,'#d1e6e5',TEAL,1.5)
    for h in (-65,-36,0,36,65):
        z=0
        ray=f'M32 {plane+h}'
        prev=141
        for x,fl in [(141,200),(241,-120),(341,180)]:
            h+=z*(x-prev)
            z-=h/fl
            ray+=f' L{x} {plane+h:.4f}'
            prev=x
        if z:
            focus=341-h/z
        f.path(ray+f' L{focus:.2f} {plane}','none',RED,1.6)
    f.line(focus,193,focus,311,INK,4)
    f.text(243,361,'Thin-lens ray diagram',17,INK,600,'middle')
    f.text(focus,339,'Sensor',16,MUTED,600,'middle')
    data={r['model_key']:r for r in read('task15')}
    for j,(col,lab) in enumerate([('nominal_mtf','Nominal'),('tolerance_mtf','Tolerance')]):
        x=715+j*199
        f.text(x+74,184,lab,17,INK,600,'middle')
        for i,(key,label) in enumerate([('claude-fable','Fable'),('gpt-astra','Astra')]):
            y=205+i*86
            if j==0:f.text(562,y+29,label,19,RED if i==0 else TEAL,700)
            m=float(data[key][col])
            ident=f'mtf{i}{j}'
            f.add(f'<defs><linearGradient id="{ident}" gradientUnits="userSpaceOnUse" x1="{x}" x2="{x+18}" spreadMethod="repeat">')
            for q in range(25):
                c=round(127.5*(1+m*math.cos(2*math.pi*q/24)))
                f.add(f'<stop offset="{q/24:g}" stop-color="rgb({c},{c},{c})"/>')
            f.add('</linearGradient></defs>')
            f.rect(x,y,148,42,f'url(#{ident})')
            f.text(x+74,y+62,f'{m:.3f}',17,INK,600,'middle')
    f.text(560,399,'The stripes illustrate the measured MTF values for a unit-contrast sinusoid. They are synthetic.',17,MUTED,400,'middle')
    f.finish('cases/task15_contrast')



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Compare figures without writing files.')
    options=parser.parse_args()
    for fn in [fiber, filter_case, sweep, triplet, edge_demo, lens_demo, domains, failures, resources]:
        fn()
    for path,source in OUTPUTS.items():
        p=ROOT/path
        if options.check:
            require(p.read_text(encoding='utf-8')==source, f'Figure out of date: {path}')
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(source,encoding='utf-8',newline='\n')
    print(('Checked' if options.check else 'Wrote'),len(OUTPUTS),'SVGs for 40 tasks and 400 evaluations.')


if __name__=='__main__':
    main()
