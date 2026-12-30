"""Optional neutral JSON/schema helpers; no physics,forward,inverse or policy."""
import json,math,numbers

def _object(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError('Duplicate JSON key: '+key)
        out[key]=value
    return out

def _constant(value):raise ValueError('Non-finite JSON constant: '+value)
def _number(value):
    try:
        valid=not isinstance(value,bool)and isinstance(value,numbers.Real)
        converted=float(value)if valid else 0.
        valid=valid and math.isfinite(converted)
    except OverflowError:valid=False
    if not valid:raise ValueError('Finite real number required')
    return converted
def _vector(value,size):
    if not isinstance(value,list)or len(value)!=size:raise ValueError('Numeric array length '+str(size)+' required')
    return [_number(x)for x in value]

def load_request(path):
    with open(path,encoding='utf8')as f:data=json.load(f,object_pairs_hook=_object,parse_constant=_constant)
    if not isinstance(data,dict)or data.get('stage')not in('choose','pump'):raise ValueError('stage must be choose or pump')
    public=data.get('public')
    if not isinstance(public,dict)or not all(isinstance(public.get(k),dict)for k in('physics','control','instrument','initial_measurements')):
        raise ValueError('Full public physics/control/instrument/initial_measurements objects required')
    if data['stage']=='pump':
        probe=data.get('locked_probe');measurement=data.get('measurement')
        if not isinstance(probe,dict)or not isinstance(measurement,dict):raise ValueError('Pump requires locked_probe and measurement')
        _number(probe['delta_over_kappa0']);_number(probe['frequency_offset_over_kappa0'])
        for channel in('reflection','transmission'):
            _number(measurement[channel]['real']);_number(measurement[channel]['imag'])
    return data

def choose_response(delta,frequency_offset):
    return {'probe':{'delta_over_kappa0':_number(delta),'frequency_offset_over_kappa0':_number(frequency_offset)}}

def pump_response(real,imag):return {'coefficients':{'real':_vector(real,6),'imag':_vector(imag,6)}}

def dump_response(path,value):
    with open(path,'w',encoding='utf8')as f:json.dump(value,f,ensure_ascii=False,allow_nan=False)
