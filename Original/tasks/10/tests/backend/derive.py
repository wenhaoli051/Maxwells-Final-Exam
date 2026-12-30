"""Independent generic mode projection, signed PE/MB and conditional-circuit readout."""
import argparse,json,time
from pathlib import Path
import numpy as np
import ngsolve as ng
from scipy.interpolate import RegularGridInterpolator as RGI
from common import sha,save,lead,eps_material,C0,M,material_at
from optical_modes import modes,choose
from metrology import core_geometry
from anisotropic_overlap import delta_permittivity,volume_integral,coupling_ghz

def flux(a,b,w):return .25*np.sum(w*(a[1]*b[5].conj()-a[2]*b[4].conj()+b[1].conj()*a[5]-b[2].conj()*a[4]))
def project(field,basis,w):
 candidates=(*basis,*(np.concatenate((p[:3].conj(),-p[3:].conj()),axis=0)for p in basis))
 gram=np.array([[flux(p,q,w)for p in candidates]for q in candidates]);v=np.array([flux(field,p,w)for p in candidates]);a=np.linalg.solve(gram,v)
 r=field-np.tensordot(a,np.asarray(candidates),axes=1);power=float(np.vdot(a,gram@a).real)
 return a,power,float(np.sqrt(np.sum(w*abs(r)**2)/max(np.sum(w*abs(field)**2),1e-35)))
def tau(eps,n):
 t1=np.array([1.,0.,0.]);t2=np.cross(n,t1);Q=np.array([n,t1,t2]);e=Q@np.diag(eps)@Q.T;out=np.zeros((3,3));out[0,0]=-1/e[0,0];out[0,1:]=e[0,1:]/e[0,0];out[1:,0]=e[1:,0]/e[0,0];out[1:,1:]=e[1:,1:]-np.outer(e[1:,0],e[0,1:])/e[0,0];return out,Q

def signed_coupling(grid,fields,elastic,summary,regions,window):
 y,z=grid;E=[p[:3].transpose(1,2,0)for p in fields];yy,zz=np.meshgrid(y,z,indexing='ij');epsdict=eps_material(1.556)
 epsilon=np.array([epsdict[material_at(p,regions)]for p in zip(yy.ravel(),zz.ravel())]).reshape(yy.shape+(3,));weights=np.full(yy.shape,(y[1]-y[0])*(z[1]-z[0]));weights[[0,-1]]*=.5;weights[:,[0,-1]]*=.5
 center=window['raised_core_centroid_y_um'];primary=(abs(yy-center)<=1.5)&(zz>=-.72)&(zz<=.98)
 norms={name:[float(np.sum(np.sum(abs(e)**2*epsilon,axis=-1)*weights*mask))for e in E]for name,mask in [('retained',primary),('full',np.ones(yy.shape,bool))]}
 sy,sz=elastic['y_um'],elastic['z_um'];ssy,ssz=np.meshgrid(sy,sz,indexing='ij');ln=elastic['ln_mask'];S=elastic['strain_engineering'];p=np.column_stack((ssy[ln],ssz[ln]));cell=(sy[1]-sy[0])*(sz[1]-sz[0]);interp=[RGI((y,z),e,bounds_error=False,fill_value=0)for e in E]
 sampled=[fn(p)for fn in interp];crystal=[e[:,[2,0,1]]for e in sampled];epscrystal=np.array([2.211**2,2.211**2,2.138**2]);pe=np.asarray(M['lithium_niobate']['photoelastic_crystal']);s=S[ln]
 vol_masks={'retained':abs(p[:,0]-center)<window['volume_halfwidth_um'],'full':np.ones(len(p),bool)}
 results={};ledger=[]
 for h in(1,-1):
  strain=s if h==1 else s.conj();op=delta_permittivity(epscrystal,pe,strain);density=np.einsum('ni,nij,nj->n',crystal[1].conj(),op,crystal[0]);vol={name:complex(np.sum(density*mask)*cell)for name,mask in vol_masks.items()};bound={'retained':0j,'full':0j}
  for row in summary['interfaces']:
   j=row['index'];points=elastic[f'interface{j}_yz_um'];normals=elastic[f'interface{j}_normal_global'];un=elastic[f'interface{j}_normal_displacement_um'];arc=elastic[f'interface{j}_weights_um'];corners=elastic[f'interface{j}_corner_distance_um'];un=un if h==1 else un.conj();n=normals[0];outside=epsdict[row['outside']];inside=epsdict['lithium_niobate'];Tin,Q=tau(inside,n);Tout,_=tau(outside,n)
   # One-sided extrapolation, common geometric interface and no independently fitted mode phases.
   traces=[]
   for fn in interp:
    sides=[]
    for sign in(-1,1):
     samples=np.array([fn(points+sign*delta*n[1:])for delta in(.01,.02,.03)])
     sides.append(3*samples[0]-3*samples[1]+samples[2])
    ei,eo=sides;f=.5*(ei+eo)@Q.T;f[:,0]=.5*((ei*np.array(inside))@n+(eo*np.array(outside))@n);traces.append(f)
   density=np.einsum('ni,ij,nj->n',traces[1].conj(),Tin-Tout,traces[0])*un*arc
   masks={'retained':(abs(points[:,0]-center)<1.43)&(corners>.045),'full':np.ones(len(points),bool)}
   for name,mask in masks.items():bound[name]+=complex(density[mask].sum())
   if h==1:ledger.append({'interface':j,'outside':row['outside'],'full_samples':len(points),'retained_samples':int(masks['retained'].sum())})
  results[str(h)]={}
  for name in('retained','full'):
   g=coupling_ghz(C0/1.556,vol[name]+bound[name],*norms[name]);pair=lambda x:[float(x.real),float(x.imag)]
   results[str(h)][name]={'g_GHz_local_sum':pair(g),'volume_overlap':pair(vol[name]),'moving_boundary_overlap':pair(bound[name]),'modal_energy_norms':norms[name]}
 peak={name:float(np.linalg.norm(s[mask],axis=-1).max())if np.any(mask)else 0. for name,mask in vol_masks.items()}
 return {'harmonics':results,'strain_peak_sampled':peak,'interfaces':ledger,'window':window,'full_is_saved_sampled_section_not_continuum_supremum':True}

def run(design_path,meep_dir,elastic_dir,out):
 d=json.loads(design_path.read_bytes());out.mkdir(parents=True,exist_ok=False);ng.SetNumThreads(8);o=d['optical'];cuts=o['resonator_output_cuts'];rlead=lead(d,cuts[0]['lead_id']);sections=rlead['cross_section_regions'];window=core_geometry(sections);center=window['raised_core_centroid_y_um'];span=max(3.2,abs(center)+window['raised_core_width_um']/2+.75)
 grid=(np.linspace(center-1.5,center+1.5,115),np.linspace(-.72,.98,105))
 full_span=max(4.1,abs(center)+window['raised_core_width_um']/2+1.);full_grid=(np.linspace(-full_span+.1,full_span-.1,281),np.linspace(-2.05,max(1.48,window['LN_top_um']+.7)-.1,161))
 with np.load(meep_dir/'six_field_ports.npz',allow_pickle=False)as src:raw={k:src[k]for k in src.files}
 def cutdata(c,label='late'):
  k=label+'_'+c['id']+'_';x,y,z,w,f=[raw[k+v]for v in('x','y','z','weights','field')];return(y-rlead['reference_center_yz_um'][0],z-rlead['reference_center_yz_um'][1]),w,f,float(x.flat[0])
 observations={c['id']:cutdata(c)for c in cuts};samples={k:v[0]for k,v in observations.items()};samples['overlap_grid']=grid
 targets=[float(next(m for m in d['modes']if m['id']==i)['beta_rad_per_um'])for i in('A','B')]
 coarse_bank,coarse_fields=modes(sections,max(2.72,abs(center)+window['raised_core_width_um']/2+.75),.15,1.556,samples,targets);coarse=choose(coarse_bank,coarse_fields,targets)
 fine_bank,fine_fields=modes(sections,span,.115,1.556,samples,targets);fine=choose(fine_bank,fine_fields,targets,[f['overlap_grid']for r,f in coarse])
 inputcut=o['bus_incident_cut'];blead=lead(d,inputcut['lead_id']);prefix='late_'+inputcut['id']+'_';by,bz,bw,bf=[raw[prefix+k]for k in('y','z','weights','field')]
 bbank,bfields=modes(blead['cross_section_regions'],max(2.55,abs(core_geometry(blead['cross_section_regions'])['raised_core_centroid_y_um'])+core_geometry(blead['cross_section_regions'])['raised_core_width_um']/2+.75),.115,1.556,{'input':(by-blead['reference_center_yz_um'][0],bz-blead['reference_center_yz_um'][1])})
 incoming=1 if blead['boundary_side']=='x_minus'else-1;outgoing=1 if rlead['boundary_side']=='x_plus'else-1
 bus_choices=[]
 for row,f in zip(bbank['records'],bfields):
  a,_,_=project(bf,[f['input']],bw);bus_choices.append((abs(a[0 if incoming==1 else 1])**2,row))
 inc,bmode=max(bus_choices,key=lambda v:v[0]);rails=[[],[]];phases=[];residuals=[];losses=[];fit_rows={};x0=observations[cuts[0]['id']][3]
 for c in cuts:
  coord,w,field,x=observations[c['id']];basis=[v[c['id']]for r,v in fine];a,power,res=project(field,basis,w);direct=float(flux(field,field,w).real)*outgoing
  if direct<=0:raise ValueError('Nonpositive outward power at declared resonator output cut')
  index=0 if outgoing==1 else 2;amplitudes=a[index:index+2]/np.sqrt(inc);phases.append(amplitudes*np.exp(-1j*outgoing*(x-x0)*np.array([r['beta_rad_per_um']for r,f in fine])))
  for i in range(2):rails[i].append(float(abs(amplitudes[i])**2))
  residuals.append(res);losses.append(abs(direct-outgoing*power)/inc);fit_rows[c['id']]={'direct_outward_flux':direct,'projected_outward_flux':outgoing*power,'six_field_shape_residual':res,'uncaptured_signed_flux_over_input':losses[-1]}
 phases=np.array(phases);disagreement=float(np.max(np.linalg.norm(phases-phases.mean(axis=0),axis=0)/np.maximum(np.linalg.norm(phases,axis=0),1e-30)))
 overlaps=[float(abs(np.vdot(a['overlap_grid'],b['overlap_grid']))**2/(np.vdot(a['overlap_grid'],a['overlap_grid']).real*np.vdot(b['overlap_grid'],b['overlap_grid']).real))for(ra,a),(rb,b)in zip(coarse,fine)]
 late=max(float(np.linalg.norm(raw['late_'+c['id']+'_field']-raw['early_'+c['id']+'_field'])/max(np.linalg.norm(raw['late_'+c['id']+'_field']),1e-35))for c in[inputcut,o['bus_transmitted_cut'],*cuts])
 # Branch tracking uses actual complex field overlap, not parity or ordering labels.
 columns=[];tracking=[];anchor=[f['overlap_grid']for r,f in fine]
 for lam in sorted([1.552,1.554,1.556,1.558,1.560],key=lambda x:abs(x-1.556)):
  bank,ff=modes(sections,span,.115,lam,{'overlap_grid':grid},targets);picked=choose(bank,ff,targets,anchor)
  tracking.extend(float(abs(np.vdot(a,f['overlap_grid']))**2/(np.vdot(a,a).real*np.vdot(f['overlap_grid'],f['overlap_grid']).real))for a,(r,f)in zip(anchor,picked));columns.append([C0/lam,*[r['beta_rad_per_um']for r,f in picked]])
 values=np.array(columns);polys=[np.polynomial.Polynomial.fit(values[:,0]-C0/1.556,values[:,i+1],2).convert().coef.tolist()for i in range(2)]
 role=d['operating_point'];ci=('A','B').index(role['carrier_mode_id']);ai=1-ci
 # Independent expanded-domain comparison; never selected as the passing primary.
 full_bank,full_fields=modes(sections,full_span,.115,1.556,{'overlap_grid':grid,'full_grid':full_grid},targets)
 full_selected=choose(full_bank,full_fields,targets,[f['overlap_grid']for r,f in fine])
 for (rp,fp),(rx,fx)in zip(fine,full_selected):
  inner=np.vdot(fp['overlap_grid'],fx['overlap_grid']);factor=np.exp(-1j*np.angle(inner))
  for key in fx:fx[key]=fx[key]*factor
 summary=json.loads((elastic_dir/'elastic_summary.json').read_bytes());coupling={}
 for label,row in summary['cases'].items():
  with np.load(elastic_dir/(label+'.npz'),allow_pickle=False)as e:
   coupling[label]=signed_coupling(grid,[fine[ci][1]['overlap_grid'],fine[ai][1]['overlap_grid']],e,row,sections,window)
   expanded=signed_coupling(full_grid,[full_selected[ci][1]['full_grid'],full_selected[ai][1]['full_grid']],e,row,sections,window)
   for harmonic in ('1','-1'):coupling[label]['harmonics'][harmonic]['full']=expanded['harmonics'][harmonic]['full']
   coupling[label]['expanded_domain_comparison']={'halfwidth_um':full_span,'separate_independent_mode_beta_A_B':[r['beta_rad_per_um']for r,f in full_selected],'gauge_alignment':'One field-overlap phase per physical mode for all fields/ports; no g or output fitting.','is_primary_for_scoring':False}
 # Coherent port amplitudes and basis arrays are private numerical outputs, never student truth.
 np.savez_compressed(out/'independent_modes.npz',y_um=grid[0],z_um=grid[1],mode_A=fine[0][1]['overlap_grid'],mode_B=fine[1][1]['overlap_grid'],four_cut_amplitudes=phases)
 record={'schema':'new03-generic-independent-derived-v1','design_sha256':sha(design_path),'branch_ids':['A','B'],'branch_beta_at_calibration':[r['beta_rad_per_um']for r,f in fine],'mode_bank_coarse':coarse_bank,'mode_bank_fine':fine_bank,'bus_reference':bmode,'incident_forward_power':inc,'power_envelopes_A_B':[[min(v),max(v)]for v in rails],'cross_mesh_six_field_overlap':min(overlaps),'four_plane_disagreement':disagreement,'uncaptured_signed_flux_to_input':max(losses),'max_EH_residual':max(residuals),'late_relative_change':late,'fit_rows':fit_rows,'dispersion':{i:{'beta_poly_rad_per_um_at_reference':p}for i,p in zip(('A','B'),polys)},'reference_carrier_GHz':C0/1.556,'measured_frequency_interval_GHz':[float(values[:,0].min()),float(values[:,0].max())],'tracked_mode_overlap_min':min(tracking),'elastic_summary':summary,'couplings':coupling,'metrology_window':window,'primary_definition':'retained relative window, predeclared; full-domain comparison separately saved','independent_modes_sha256':sha(out/'independent_modes.npz')}
 save(out/'derived.json',record)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('design',type=Path);p.add_argument('optical',type=Path);p.add_argument('elastic',type=Path);p.add_argument('output',type=Path);a=p.parse_args();run(a.design,a.optical,a.elastic,a.output)
