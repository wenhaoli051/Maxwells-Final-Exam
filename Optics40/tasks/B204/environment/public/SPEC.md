# Material-sensitive weak probing and safe nonlinear optical pumping

## Model,units,and scientific scope

Use the calibrated narrow-band energy-normalized temporal coupled-mode model below.
It is an effective optical model,not a complete microscopic silicon/metal or full
Maxwell simulation. No undisclosed thermal,carrier,or delayed material variables
are included. Its constitutive coefficients and energy accounting are part of the
public contract. The carrier is1550nm,kappa0=2*pi*1e9rad/s,Ein=1e-12J,and time
is tau=kappa0*t. Physical state and input are a_phys=sqrt(Ein)*a and
s_phys=sqrt(kappa0*Ein)*s. Stored reference optical energy is Ein*a^dagger*a.
Envelopes use exp(-i*omega*t).

```
H0=[[-1.2,.55,0],[.55,0,.55],[0,.55,1.2]]
B=[[.9,0],[.25,.25],[0,.9]], gamma=.08
F=O*diag(0,.08,.92)*O^T, O any real orthogonal3x3 matrix withdet(O)=+1
G=I-F, p=a^dagger*G*a
eta=.20, chi=1.00
```

F is the only unknown material object;a continuous family,not a list of candidate
labels. Both G and F are positive semidefinite. Eta and chi are known fixed
calibration constants. Eta_phys=eta*kappa0/Ein and chi_phys=chi*kappa0/Ein have
unitsJ^-1s^-1. The cubic response acts in the metal-associated parasitic region.
Eta is absorptive;real chi changes the conservative modal frequency. During a
static bias delta the actual law is

```
da/dtau = [-i*(H0+delta*F)-B*B^T/2-gamma*I]a-(eta+i*chi)*p*G*a+B*s
s_out=-s+B^T*a
P_film=2*gamma*a^dagger*F*a
P_metal=2*gamma*p+2*eta*p^2
```

P_film/P_metal are normalized absorbed powers;physical powers multiply by
kappa0*Ein. No optical gain is present. The norm/power identity is

```
d(a^dagger*a)/dtau=||s||^2-||s_out||^2-P_film-P_metal.
```

The chi contribution is conservative in this disclosed envelope-energy law.
This identity does not claim microscopic total free energy for an arbitrary
material outside the effective model. Every probe and pump starts at a=0.
Characterization bias is removed after full reset;delta=0 throughout pumping and
its ring-down. There is no uncounted bias-time work during the pump.

## Initial calibration and one weak measurement

The public packet includes all constants,ranges,and four cold reflected/transmitted
power ratios atdelta0 and nu=[-1.5,-.5,.5,1.5]. Each initial power has independent
additive error bounded by.003. These data and their errors are the same for all
publicly declared specimen ranges.

One choose response selects continuous delta_over_kappa0 in[-.6,.6] and
frequency_offset_over_kappa0 in[-1.5,1.5]. Settings are implemented exactly.
The instrument returns the zero-intensity linear response:apply port0 input
s=epsilon*exp(-i*nu*tau),divide output byepsilon,and take epsilon->0. This is a
calibrated weak-response observable,not a finite unit-power pump. Thus cubic terms
vanish in this measurement while the delta*F bias remains. It is not an additional
trace,sweep,finite-intensity response or hidden branch selection.

Reflection/transmission share known phase references. Each real/imaginary output
ratio has additive error bounded by.001. The pump request repeats the complete
public packet,the locked setting,and reflection/transmission complex readings.
F,ideal readout and error realization are not provided. No hidden material
parameter besidesF must be inferred,and measurement errors are a disclosed
calibrated synthetic precision model rather than a photon-budget assertion.

## Pump and unchanged physical goals

Pump port0 only,delta0,durationT=6,and

```
s0(tau)=sum_(n=1..6)c_n*sqrt(2/T)*sin(n*pi*tau/T), 0<tau<T
s1=0; input iszero outside[0,T]
```

Return six complex coefficients as real[6] and imag[6]. Sum|c_n|^2 must equal1
within1e-7,and max_[0,T]|s0|^2<=8/T continuously. The grader never normalizes,
repairs or optimizes your returned coefficients. A common overall complex phase
is immaterial. For the actual device require

```
a(T)^dagger*F*a(T)>=.055
integral_(0..infinity)[2*gamma*p(tau)+2*eta*p(tau)^2]dtau<=.12
```

Both values are fractions ofEin. The first is useful material-weighted optical
excitation atT. The second includes all nonlinear absorption during the pump AND
all subsequent ring-down. The nonlinear absorbed power must be included in this dose.
Do not add terminal useful energy again to the future integrated loss as an
extra energy identity. Zero input cannot satisfy the positive useful goal.
Any method producing legal successful pulses is accepted;no algorithm name,
parameter accuracy claim or prose report is scored.

## Program interface and resources

One /app/output/solve.py,at most262144bytes,invoked as
python solve.py --input REQUEST.json --output RESPONSE.json.
Each choose/pump call is a fresh isolated process;prior files/state are unavailable.
The pump request repeats all information needed. Choose returns
{"probe":{"delta_over_kappa0":...,"frequency_offset_over_kappa0":...}}.
Pump returns{"coefficients":{"real":[6 numbers],"imag":[6 numbers]}}.
Measurement fields are reflection.real/.imag and transmission.real/.imag;
there is no implicit values field. Required fields must be finite,numeric,and
correctly shaped;booleans,duplicate JSON keys,and NaN/Infinity are invalid.
Additional diagnostic response fields are ignored. Full format-only examples,
JSON schemas,and a neutral public_io helper are supplied;no forward/inverse,
propagator,control solver or hidden cache is provided. General NumPy/SciPy are
available read-only in development and replay.

Solve limit: 10,800 seconds, 8 CPUs, 16 GiB, 0 GPUs. Each stage has120wall/CPU seconds,2GiB,one process,
no network/subprocess/IPC,and at most2MiB JSON output. Three specimens must all
pass. Independent grading has1200seconds on a separate1CPU/4GiB environment.
Private numerical work is budgeted independently for each actual physical score;
time waiting for your choose/pump program is not charged to that ODE budget.

## Trusted numerical handling

The checker actually executes your program,integrates the disclosed nonlinear
ODE,and checks continuous peak power with exact rational polynomial bounds.
Unresolved peak certificates are trusted numerical pending,not automatic unsafe.
For nonlinear loss it integrates throughT+120 and bounds any remaining metal dose
by the remaining total optical energy. A tail interval crossing.12 is unresolved.
Small energy-closure residual is a diagnostic,not a rigorous global floating-point
ODE error certificate. Away from either functional threshold by more than1e-6 it
uses the independently qualified double-precision integration. Near a threshold,
a bounded tighter-tolerance second integration is performed. Each criterion is resolved pass,resolved fail,or unresolved. A trusted resolved
failure already makes the overall AND fail normally,even if the other criterion
is near a boundary;the latter is reported as unresolved/not-needed (JSON null),
not falsely passed. With no resolved failure,a threshold inside the guard
max(1e-8,10*successive difference),including the tail bound,or a corresponding
refinement difference above1e-8 remains unresolved. Only uncertainty that can
change overall pass/fail produces trusted numerical pending. Solver/fixture
errors remain trusted errors. These are numerical resolution
rules,not extra energy or relaxed scientific thresholds. Trusted integration,
resource or fixture errors do not produce model score0.
