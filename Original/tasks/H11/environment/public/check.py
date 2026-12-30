import numpy as np
LIMIT=dict(L=(80,245),H=(60,155),M=(12,28),X=(105,165),Y=(155,210),B=(185,375),C=(180,300))
def check(rows):
 if type(rows)!=list or len(rows)!=16:raise ValueError('16 films')
 order=''.join(z[0] for z in rows)
 if sorted(order)!=sorted('LLLLHHHMMMBBCCBXY'.replace('MMM','MM')) or order.index('X')>order.index('Y'):raise ValueError('stock')
 for z in rows:
  m,d,*g=z
  if len(m)!=1 or not (LIMIT[m][0]<=d<=LIMIT[m][1]) or len(g)!=(4 if m in 'BCXY' else 0):raise ValueError('film')
  if not all(type(x) in (float,int) and abs(x)<=720 for x in z[1:]):raise ValueError('numeric fields')
  if g and not(32.5<=g[0]<=81.5 and abs(g[2])<=120 and abs(g[3])<=80):raise ValueError('axis')
def check_probe(a):
 if set(a)!=set('spot nm tilt bearing launch phase'.split()):raise ValueError('probe fields')
 if not all(type(a[k]) in (float,int) and lo<=a[k]<=hi for k,(lo,hi) in zip('spot nm tilt bearing launch phase'.split(),[(-1,1),(530,910),(8,68),(0,360),(0,90),(-180,180)])):raise ValueError('probe range')
def check_fit(a):
 if set(a)!=set('layers g0 g1 rotation bearing hwp qwp'.split()):raise ValueError('prediction fields')
 check(a['layers'])
 if not all(type(a[k]) in (float,int) and abs(a[k])<=v for k,v in zip(['g0','g1','rotation'],[.035,.025,5])):raise ValueError('gradient')
 if not all(type(a[k]) is int and 0<=a[k]<n and a[k]%d==0 for k,n,d in [('bearing',360,15),('hwp',180,5),('qwp',180,5)]):raise ValueError('design')

