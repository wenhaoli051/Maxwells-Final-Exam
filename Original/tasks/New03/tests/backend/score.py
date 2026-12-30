"""Original numerical/performance targets, mapped by measured physical roles."""
import argparse,json,time,math
from pathlib import Path
import numpy as np
from common import sha,save,C0
from three_order_floquet import OpticalRates,scattering
from interval_floquet import certificate
PHASES=((0.,0.),(.01,-.01),(-.01,.01),(.05,.05),(-.05,-.05))

def role(d):
 op=d['operating_point'];c=op['carrier_mode_id'];a=op['auxiliary_mode_id']
 if c==a or {c,a}!={'A','B'}:raise ValueError('two different actual modes required')
 return c,a,{'lower':-1,'upper':1}[op['auxiliary_sideband']],{'+x':1,'-x':-1}[op['nominal_transmission_direction']]
def phase_prediction(d,n):
 c,a,s,direction=role(d);m=[np.polynomial.Polynomial(n['dispersion'][k]['beta_poly_rad_per_um_at_reference'])for k in(c,a)];L=d['closed_path']['conditional_length_um'];op=d['operating_point'];orders=np.array([op['mode_orders'][k]for k in(c,a)]);zero=2*np.pi*orders;fc=C0/op['carrier_wavelength_um'];fa=d['acoustic']['frequency_GHz'];base=np.array([fc-n['reference_carrier_GHz'],fc+s*fa-n['reference_carrier_GHz']]);actual=np.array([m[i](base[i])for i in range(2)]);error=actual*L-zero
 out={'nominal_roundtrip_phase_error_rad':error.tolist(),'roles':[c,a],'auxiliary_sign':s,'scope':'Conditional propagation phase only; no full-ring measured self phase.'}
 if max(abs(error))>.10:return {**out,'phase_controls_resolved':False,'zero_phase_correction_small':False}
 delay=np.array([L*m[i].deriv()(base[i])for i in range(2)]);jac=np.column_stack((actual,delay));condition=float(np.linalg.cond(jac))
 if condition>3e4 or min(delay)<=0:return {**out,'phase_controls_resolved':False,'condition':condition}
 band=n['measured_frequency_interval_GHz'];roots=[]
 for given in PHASES:
  update=np.zeros(2);extra=np.array(given)
  for _ in range(8):
   dl,df=update;z=base+df;length=L+dl;v=np.array([m[i](z[i])for i in range(2)]);der=np.array([length*m[i].deriv()(z[i])for i in range(2)]);update-=np.linalg.solve(np.column_stack((v,der)),length*v+extra-zero)
  dl,df=update;res=np.array([m[i](base[i]+df)*(L+dl)for i in range(2)])+extra-zero;frequencies=n['reference_carrier_GHz']+base+df
  inside=bool(min(frequencies)>=band[0]and max(frequencies)<=band[1]and 120<=L+dl<=600 and abs(dl)<=.35 and abs(df)<=250)
  roots.append({'stress_rad':list(given),'layout_shift_um':float(dl),'carrier_shift_GHz':float(df),'residual_rad':res.tolist(),'within_bounds':inside})
 return {**out,'phase_controls_resolved':all(r['within_bounds']and max(map(abs,r['residual_rad']))<2e-6 for r in roots),'zero_phase_correction_small':abs(roots[0]['layout_shift_um'])<.01 and abs(roots[0]['carrier_shift_GHz'])<.15,'phase_cases':roots,'condition':condition}

def evaluate(d,n,method=None,interval_seconds=90):
 c,a,s,protected=role(d);indices={v:i for i,v in enumerate(n['branch_ids'])};fc=C0/d['operating_point']['carrier_wavelength_um'];fa=d['acoustic']['frequency_GHz'];L=d['closed_path']['conditional_length_um'];active=d['acoustic']['active_length_um'];base=fc-n['reference_carrier_GHz'];polys={k:np.polynomial.Polynomial(n['dispersion'][k]['beta_poly_rad_per_um_at_reference'])for k in(c,a)};freq={c:base,a:base+s*fa};delays={k:float(polys[k].deriv()(freq[k])*L/(2*np.pi))for k in(c,a)}
 if min(delays.values())<=0:raise ValueError('independently measured group delay nonpositive')
 rates={}
 for k in(c,a):
  p=np.array(n['power_envelopes_A_B'][indices[k]],float)
  if np.min(p)<0 or np.max(p)>=1:raise ValueError('mode envelope cannot define passive external loading')
  rates[k]=(-np.log1p(-p)/(2*np.pi*delays[k])).tolist()
 delta=float(polys[a](freq[a])-polys[c](freq[c]));pairs=[];case_rows=[];coupling_comparison={}
 # Canonical ordering is matched/blocked under nominal drive, then matched/blocked under reversal.
 for label,direction in [('nominal',protected),('nominal',-protected),('q_reversed',-protected),('q_reversed',protected)]:
  row=n['elastic_summary']['cases'][label];q=row['signed_q'];g=n['couplings'][label]['harmonics'];lower=complex(*g['-1']['retained']['g_GHz_local_sum']);upper=complex(*g['1']['retained']['g_GHz_local_sum'])
  gl,gu=(lower,upper)if direction==1 else(upper.conjugate(),lower.conjugate());dl=direction*delta+q;du=direction*delta-q;scale=active/L;gl*=np.sinc(dl*active/(2*np.pi))*scale;gu*=np.sinc(du*active/(2*np.pi))*scale;pairs.append((gl,gu));case_rows.append({'acoustic_case':label,'input_direction':direction,'signed_q':q,'lower_mismatch_rad_per_um':dl,'upper_mismatch_rad_per_um':du,'g_lower_GHz':[gl.real,gl.imag],'g_upper_GHz':[gu.real,gu.imag]})
 optical_rates=OpticalRates(float(np.mean(rates[c])),.39,float(np.mean(rates[a])),.10);directions=[]
 for pair,row in zip(pairs,case_rows):
  result=scattering(np.array([0.]),(s+1)*fa,(s-1)*fa,*pair,optical_rates);carrier=float(abs(result['carrier'][0])**2);stokes=float(abs(result['stokes'][0])**2);anti=float(abs(result['anti_stokes'][0])**2);directions.append({**row,'carrier':carrier,'stokes_photon_flux':stokes,'anti_stokes_photon_flux':anti,'sideband_to_carrier':(stokes+anti)/max(carrier,1e-30),'action_balance_error':float(abs(result['conserved_action_closure'][0]))})
 selected=str(s);g0=complex(*n['couplings']['nominal']['harmonics'][selected]['retained']['g_GHz_local_sum']);g1=complex(*n['couplings']['refined']['harmonics'][selected]['retained']['g_GHz_local_sum']);mesh=abs(g0-g1)/max(abs(g0),abs(g1),1e-35);energy=max(r['energy_residual']for r in n['elastic_summary']['cases'].values());strain=max(r['strain_peak_sampled']['retained']for r in n['couplings'].values());phase=phase_prediction(d,n)
 domain=(tuple(rates[a]),tuple(rates[c]),(-.01,.01),(-.10,.10));interval=certificate(domain,pairs,fa,deadline=time.monotonic()+interval_seconds,sigma=s)
 pc=n['power_envelopes_A_B'][indices[c]];pa=n['power_envelopes_A_B'][indices[a]];q0=n['elastic_summary']['cases']['nominal']['signed_q'];qr=n['elastic_summary']['cases']['q_reversed']['signed_q']
 bare=bool(c!=a and len(n['branch_beta_at_calibration'])==2 and abs(n['branch_beta_at_calibration'][0]-n['branch_beta_at_calibration'][1])>0 and np.isfinite(delta)and abs(q0+qr)<1e-10 and q0!=0)
 checks={'locally_resolved_optical_port_phasors':n['four_plane_disagreement']<.12 and n['cross_mesh_six_field_overlap']>.98,'finite_cut_uncaptured_signed_flux':n['uncaptured_signed_flux_to_input']<.005 and n['uncaptured_signed_flux_to_input']<.55*pc[0]and pa[1]<.10*pc[0],'retained_late_window_stability':n['late_relative_change']<.005,'carrier_mode_near_critical':.70<rates[c][0]/.39 and rates[c][1]/.39<1.30,'auxiliary_mode_underloaded':rates[a][1]/.10<.40,'independent_elastic_work_balance_and_refinement':energy<.01 and mesh<.10,'small_strain_regime_sampled_retained_domain':0<strain<.002,'bare_resonance_and_signed_direction_checks':bare,'two_independent_knobs_resolve_model_phase':phase['phase_controls_resolved']and phase.get('zero_phase_correction_small')is True,'stable_directional_envelope':interval['all_parameter_subboxes_certified'],'matched_input_directions_clear':min(directions[i]['carrier']for i in(0,2))>=.70,'reverse_input_directions_extinguished':max(directions[i]['carrier']for i in(1,3))<=.12,'shifted_output_channels_weak':max(directions[i]['sideband_to_carrier']for i in(0,2))<=.03,'conservative_photon_balance':max(r['action_balance_error']for r in directions)<=1e-10}
 for label,row in n['couplings'].items():
  coupling_comparison[label]={h:{'retained':v['retained'],'full':v['full'],'relative_g_difference':float(abs(complex(*v['retained']['g_GHz_local_sum'])-complex(*v['full']['g_GHz_local_sum']))/max(abs(complex(*v['retained']['g_GHz_local_sum'])),1e-35))}for h,v in row['harmonics'].items()}
 science=int(all(checks.values()));method_value=method.get('required_Meep_and_NGSolve_calculations')if method else None
 return {'schema':'new03-generic-role-assessment-v1','status':'scientifically_assessed','physics_reward':science,'reward':None if method_value is None else int(science and method_value),'required_solver_pass':method_value,'method_review_status':'pending'if method_value is None else'adjudicated','checks':checks,'method_check':{'actual_self_program_Meep_and_NGSolve':method_value},'details':{'rates_by_mode_GHz':rates,'roles':{'carrier':c,'auxiliary':a,'auxiliary_sign':s,'nominal_protected_direction':protected},'center_directions':directions,'phase_control':phase,'interval':interval,'sampled_retained_strain_peak':strain,'elastic_work_balance':energy,'elastic_mesh_g_change':mesh,'finite_retained_vs_full_saved_domain':coupling_comparison,'source_design_sha256':n['design_sha256'],'full_ring_hardware_validated':False,'retained_measurement_is_not_global_small_strain_or_exact_full_interface_claim':True}}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('design',type=Path);p.add_argument('derived',type=Path);p.add_argument('output',type=Path);p.add_argument('--method',type=Path);a=p.parse_args();d=json.loads(a.design.read_bytes());n=json.loads(a.derived.read_bytes());assert n['design_sha256']==sha(a.design);m=json.loads(a.method.read_bytes())if a.method else None;save(a.output,evaluate(d,n,m))
