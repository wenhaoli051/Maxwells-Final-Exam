"""Independent Meep reconstruction of declared material prisms, source and cuts."""
import argparse,json,time
from pathlib import Path
import numpy as np
import meep as mp
from common import sha,save,eps_material,PROTOCOL

def run(path,out):
 d=json.loads(path.read_bytes());o=d['optical'];contract=PROTOCOL['optical']
 if mp.am_master():out.mkdir(parents=True,exist_ok=False)
 media=eps_material(1.556);geometry=[]
 for r in o['regions']:
  lo,hi=r['z_interval_um'];mat=mp.Medium(epsilon_diag=mp.Vector3(*media[r['material']]))
  geometry.append(mp.Prism([mp.Vector3(x,y,lo)for x,y in r['polygon_xy_um']],height=hi-lo,material=mat))
 f=1/1.556;src=mp.Vector3(*o['source']['center_um'])
 amp=lambda p:np.exp(-.5*((p.y/.29)**2+(p.z/.22)**2))
 source=mp.Source(mp.GaussianSource(f,fwidth=.13,cutoff=5),mp.Ey,center=src,size=mp.Vector3(0,2.4,1.55),amp_func=amp)
 sim=mp.Simulation(cell_size=mp.Vector3(43,o['cell_size_y_um'],3.4),resolution=16,geometry=geometry,sources=[source],dimensions=3,boundary_layers=[mp.PML(.66)],eps_averaging=True)
 components=[mp.Ex,mp.Ey,mp.Ez,mp.Hx,mp.Hy,mp.Hz]
 cuts=[o['bus_incident_cut'],o['bus_transmitted_cut'],*o['resonator_output_cuts']]
 monitors={c['id']:sim.add_dft_fields(components,f,0,1,center=mp.Vector3(*c['center_um']),size=mp.Vector3(0,*c['size_yz_um']),decimation_factor=1)for c in cuts}
 arrays={};fluxes={};times={};started=time.monotonic()
 for label,after in [('early',145),('late',65)]:
  sim.run(**({'until_after_sources':after}if label=='early'else{'until':after}))
  times[label]=sim.meep_time();fluxes[label]={}
  for name,mon in monitors.items():
   field=np.stack([np.squeeze(sim.get_dft_array(mon,c,0))for c in components]);x,y,z,w=sim.get_array_metadata(dft_cell=mon)
   w=np.squeeze(w)
   if field.shape!=(6,len(y),len(z))or w.shape!=field.shape[1:]or not np.isfinite(field).all():raise RuntimeError('incomplete physical six-field cut')
   arrays.update({label+'_'+name+'_'+k:v for k,v in [('x',x),('y',y),('z',z),('weights',w),('field',field)]})
   fluxes[label][name]=float((.5*np.real(field[1]*field[5].conj()-field[2]*field[4].conj())*w).sum())
 if mp.am_master():
  raw=out/'six_field_ports.npz';np.savez_compressed(raw,**arrays)
  save(out/'metadata.json',{'schema':'new03-generic-independent-optical-v1','design_sha256':sha(path),'software':'Meep','version':mp.__version__,'cuts':cuts,'source':o['source'],'source_envelope':'fixed public contract','direct_signed_flux':fluxes,'window_times':times,'seconds':time.monotonic()-started,'raw_sha256':sha(raw),'scope':'Finite passive access only; not full-ring dynamics.'})
 sim.reset_meep()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('design',type=Path);p.add_argument('output',type=Path);a=p.parse_args();run(a.design,a.output)
