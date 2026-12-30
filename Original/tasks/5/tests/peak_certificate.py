"""Bounded continuous six-sine power certificate,using exact rational algebra.

For theta=pi*t/T and x=cos(theta),sin(n*theta)=sin(theta)*U_(n-1)(x).
Therefore power is the degree<=12 real polynomial
  (2/T)*(1-x*x)*(Re(P(x))**2+Im(P(x))**2),  -1<=x<=1.
Input binary64 coefficients are interpreted exactly. Integer Chebyshev-U
polynomials, power-to-Bernstein conversion and midpoint de Casteljau subdivision
are exact; no numerical roots,sin-library enclosure or floating comparison decides
pass/fail. The Bernstein convex-hull property supplies continuous upper bounds;
exact polynomial samples supply lower bounds. Failure to resolve the boundary
within a finite budget is a trusted numerical error,never a scientific zero.

There is no import-time computation,numpy dependency or model program execution.
The caller must classify invalid coefficient input separately from
TrustedPeakUnresolved and must NOT map TrustedPeakUnresolved to submission0.
"""
from fractions import Fraction
import hashlib
import heapq
import json
import math
import numbers
import time


class TrustedPeakUnresolved(RuntimeError):
    """Trusted certificate/resource uncertainty,not evidence of unsafe output."""
    def __init__(self,reason,evidence):
        super().__init__(reason)
        self.reason=reason
        self.evidence=evidence


def _fraction(value,name):
    if isinstance(value,bool)or not isinstance(value,numbers.Real):
        raise ValueError(name+' must be a finite real number')
    try:f=float(value)
    except (OverflowError,ValueError,TypeError):
        raise ValueError(name+' must be representable as a finite real number')from None
    if not math.isfinite(f):raise ValueError(name+' must be finite')
    return Fraction.from_float(f)


def _coefficients(values):
    try:values=list(values)
    except TypeError:raise ValueError('Exactly six complex coefficients required')from None
    if len(values)!=6:raise ValueError('Exactly six complex coefficients required')
    real=[];imag=[];hex_values=[]
    for value in values:
        if isinstance(value,bool)or not isinstance(value,numbers.Complex):
            raise ValueError('Finite complex coefficients required')
        try:z=complex(value)
        except (OverflowError,ValueError,TypeError):
            raise ValueError('Finite complex coefficients required')from None
        if not math.isfinite(z.real)or not math.isfinite(z.imag):
            raise ValueError('Finite complex coefficients required')
        real.append(Fraction.from_float(z.real));imag.append(Fraction.from_float(z.imag))
        hex_values.append([z.real.hex(),z.imag.hex()])
    binding=hashlib.sha256(json.dumps(hex_values,separators=(',',':')).encode()).hexdigest()
    return real,imag,binding


def _trim(poly):
    while len(poly)>1 and poly[-1]==0:poly.pop()
    return poly


def _add(a,b):
    out=[Fraction(0)]*max(len(a),len(b))
    for i,v in enumerate(a):out[i]+=v
    for i,v in enumerate(b):out[i]+=v
    return _trim(out)


def _multiply(a,b,check):
    out=[Fraction(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        check()
        for j,y in enumerate(b):out[i+j]+=x*y
    return _trim(out)


def _power_polynomial(real,imag,duration,check):
    """Exact coefficients,in ascending powers of x,including physical2/T."""
    u0=[Fraction(1)];u1=[Fraction(0),Fraction(2)];basis=[u0,u1]
    for index in range(2,6):
        check();previous=basis[-1];older=basis[-2]
        shifted=[Fraction(0)]+[2*x for x in previous]
        basis.append(_add(shifted,[-x for x in older]))
    pr=[Fraction(0)];pi=[Fraction(0)]
    for re,im,u in zip(real,imag,basis):
        check();pr=_add(pr,[re*x for x in u]);pi=_add(pi,[im*x for x in u])
    absolute_square=_add(_multiply(pr,pr,check),_multiply(pi,pi,check))
    power=_multiply(absolute_square,[Fraction(1),Fraction(0),Fraction(-1)],check)
    power=_trim([2*x/duration for x in power])
    if len(power)>13:raise ArithmeticError('Six-sine power polynomial degree exceeded12')
    return power


def _bernstein_on_unit_interval(power,check):
    """Substitute x=2*y-1,then exact monomial-to-Bernstein conversion."""
    degree=len(power)-1
    if degree==0:return (power[0].numerator,),power[0].denominator
    monomial=[Fraction(0)]*(degree+1)
    for k,coefficient in enumerate(power):
        check()
        for j in range(k+1):
            monomial[j]+=coefficient*math.comb(k,j)*(1<<j)*(-1 if(k-j)%2 else 1)
    bernstein=[]
    for i in range(degree+1):
        check();bernstein.append(sum((monomial[j]*Fraction(math.comb(i,j),math.comb(degree,j))
                                        for j in range(i+1)),Fraction(0)))
    denominator=1
    for value in bernstein:denominator=math.lcm(denominator,value.denominator)
    return tuple(value.numerator*(denominator//value.denominator)for value in bernstein),denominator


def _split_midpoint(numerators,denominator):
    """Exact de Casteljau;both child vectors share denominator*2**degree."""
    degree=len(numerators)-1;row=list(numerators);left=[];right=[]
    for level in range(degree+1):
        shift=degree-level
        left.append(row[0]<<shift);right.append(row[-1]<<shift)
        row=[row[j]+row[j+1]for j in range(len(row)-1)]
    return tuple(left),tuple(reversed(right)),denominator<<degree


def _float_bound(value,upward):
    """Display only;overflow becomes None,the exact rational remains supplied."""
    try:rounded=float(value)
    except OverflowError:return None
    if not math.isfinite(rounded):return None
    represented=Fraction.from_float(rounded)
    if upward and represented<value:rounded=math.nextafter(rounded,math.inf)
    elif not upward and represented>value:rounded=math.nextafter(rounded,-math.inf)
    return rounded if math.isfinite(rounded)else None


def _rational(value):return {'numerator':str(value.numerator),'denominator':str(value.denominator)}


def certify_peak(coefficients_complex,T=6.0,cap=None,max_seconds=3.0,max_cells=32768,max_depth=128):
    """Return a certified pass/fail or raise TrustedPeakUnresolved.

    `cap=None` uses the mathematical8/T exactly. Explicit cap is interpreted as
    that binary64 value exactly,and is never rounded up for acceptance. Reported
    lower/upper floats round outward and are display-only;exact rational bounds
    determine decisions. Coefficients need not have unit norm here;the caller
    separately enforces the public incident-energy rule before calling.

    An over-budget or undecided equality is not an unsafe pulse. It must retain
    trusted-numeric/qualification-pending classification. Limits are cooperative
    within fixed-degree exact-integer work;the independent grader keeps its own
    outer wall/process limit.
    """
    seconds=_fraction(max_seconds,'max_seconds')
    if seconds<=0 or seconds>3:raise ValueError('Certificate wall budget must be positive and at most3seconds')
    if type(max_cells)is not int or not 1<=max_cells<=32768:raise ValueError('Cell budget must be within1..32768')
    if type(max_depth)is not int or not 0<=max_depth<=128:raise ValueError('Depth budget must be within0..128')
    started=time.monotonic();duration=_fraction(T,'T')
    if duration<=0:raise ValueError('T must be positive')
    limit=Fraction(8)/duration if cap is None else _fraction(cap,'cap')
    if limit<0:raise ValueError('Peak cap must be nonnegative')
    real,imag,coefficient_sha256=_coefficients(coefficients_complex)
    lower=Fraction(0);terminal_upper=Fraction(0);root_upper=None;heap=[];serial=0
    created=0;processed=0;deepest=0;samples=0;working_upper=None;degree=None

    def global_upper():
        if root_upper is None:return None
        values=[terminal_upper,lower]
        if heap:values.append(-heap[0][0])
        if working_upper is not None:values.append(working_upper)
        if not heap and working_upper is None and created==0 and root_upper is not None:values.append(root_upper)
        return max(values)

    def evidence(reason,passed=None):
        upper=global_upper()
        output={'passed':passed,'method':'exact_binary64_rational_power_polynomial_Bernstein_branch_bound',
            'reason':reason,'lower':_float_bound(lower,False),'upper':_float_bound(upper,True)if upper is not None else None,
            'exact_lower':_rational(lower),'exact_upper':_rational(upper)if upper is not None else None,'exact_cap':_rational(limit),
            'cap':_float_bound(limit,True),'duration':_float_bound(duration,True),
            'cap_semantics':'mathematical8/T'if cap is None else'explicitbinary64cap_no_relaxation',
            'coefficient_binary_sha256':coefficient_sha256,'degree':degree,
            'cells_created':created,'cells_processed':processed,'cells':created,'maximum_depth':deepest,
            'exact_sample_evaluations':samples,'wall_seconds':time.monotonic()-started,
            'wall_budget_seconds':float(max_seconds),'cell_budget':max_cells,'depth_budget':max_depth,
            'float_bounds_are_display_only':True,'energy_rule_enforced_here':False,
            'old_Lipschitz_upper_failure_used_as_rejection':False}
        return output

    def unresolved(reason):raise TrustedPeakUnresolved(reason,evidence(reason,None))
    def check():
        if time.monotonic()-started>=float(max_seconds):unresolved('peak_certificate_wall_budget')

    try:
        power=_power_polynomial(real,imag,duration,check);degree=len(power)-1
        numerators,denominator=_bernstein_on_unit_interval(power,check)
        # Exact endpoint and x=0 samples. The endpoints are zero for sixsines.
        lower=max(Fraction(numerators[0],denominator),Fraction(numerators[-1],denominator),power[0]);samples=3
        root_upper=Fraction(max(numerators),denominator);created=1
        working_upper=root_upper
        if numerators[0]!=0 or numerators[-1]!=0 or lower<0:
            unresolved('peak_polynomial_endpoint_or_nonnegative_construction_guard')
        if lower>limit:return evidence('exact_sample_above_cap',False)
        if root_upper<=limit:
            terminal_upper=root_upper;working_upper=None;created=1;processed=1
            return evidence('whole_polynomial_Bernstein_upper_within_cap',True)
        heapq.heappush(heap,(-root_upper,serial,numerators,denominator,0));created=1;working_upper=None
        while heap:
            check()
            negative_upper,_,cell,cell_den,depth=heapq.heappop(heap);working_upper=-negative_upper;processed+=1;deepest=max(deepest,depth)
            if working_upper<=limit:
                terminal_upper=max(terminal_upper,working_upper);working_upper=None
                continue
            if depth>=max_depth:unresolved('peak_certificate_depth_budget')
            if created+2>max_cells:unresolved('peak_certificate_cell_budget')
            check();left,right,new_den=_split_midpoint(cell,cell_den)
            created+=2;samples+=1;lower=max(lower,Fraction(left[-1],new_den))
            if lower>limit:return evidence('exact_subdivision_sample_above_cap',False)
            for child in(left,right):
                child_upper=Fraction(max(child),new_den)
                if child_upper<=limit:terminal_upper=max(terminal_upper,child_upper)
                else:
                    serial+=1;heapq.heappush(heap,(-child_upper,serial,child,new_den,depth+1))
            working_upper=None
        return evidence('all_continuous_cells_certified_within_cap',True)
    except TrustedPeakUnresolved:
        raise
    except ArithmeticError as error:
        # A trusted exact-arithmetic construction failure is not a model error.
        raise TrustedPeakUnresolved('peak_certificate_arithmetic_guard',evidence('peak_certificate_arithmetic_guard',None))from error
