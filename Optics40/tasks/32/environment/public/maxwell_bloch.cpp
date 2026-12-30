// 1D complex analytic-field Maxwell–Bloch solver. Units L=c=1.
// H convention: a right-going vacuum plane wave has H=-E.
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using C = std::complex<double>;
constexpr C ii{0.0, 1.0};

struct Settings {
    std::string device, out;
    int cells = 320, stride = 20;
    double dt_fraction = .72, stop = 24000.0, pump = .13, start = 14000.0, ramp = 1800.0;
    double drive = 0.0, injected_w = 20.3, w_atom = 20.5, gamma_perp = 3.0, gamma_parallel = .001;
    double polarization_noise = 0.0, inversion_noise = 0.0, noise_start = 0.0;
    uint64_t seed = 247;
};

Settings options(int argc, char** argv) {
    Settings s;
    if ((argc - 1) % 2 != 0) throw std::invalid_argument("use option/value pairs");
    for (int i=1; i<argc; i+=2) {
        const std::string flag=argv[i], value=argv[i+1];
        if (flag=="--device") s.device=value;
        else if (flag=="--out") s.out=value;
        else if (flag=="--cells") s.cells=std::stoi(value);
        else if (flag=="--stride") s.stride=std::stoi(value);
        else if (flag=="--dt-fraction") s.dt_fraction=std::stod(value);
        else if (flag=="--stop") s.stop=std::stod(value);
        else if (flag=="--pump") s.pump=std::stod(value);
        else if (flag=="--start") s.start=std::stod(value);
        else if (flag=="--ramp") s.ramp=std::stod(value);
        else if (flag=="--drive") s.drive=std::stod(value);
        else if (flag=="--injected-w") s.injected_w=std::stod(value);
        else if (flag=="--w-atom") s.w_atom=std::stod(value);
        else if (flag=="--gamma-perp") s.gamma_perp=std::stod(value);
        else if (flag=="--gamma-parallel") s.gamma_parallel=std::stod(value);
        else if (flag=="--polarization-noise") s.polarization_noise=std::stod(value);
        else if (flag=="--inversion-noise") s.inversion_noise=std::stod(value);
        else if (flag=="--noise-start") s.noise_start=std::stod(value);
        else if (flag=="--seed") s.seed=std::stoull(value);
        else throw std::invalid_argument("unrecognized option: "+flag);
    }
    if ((s.device!="pec-slab" && s.device!="coupled-slabs") || s.out.empty() || s.cells<60 ||
        s.cells>1600 || s.cells%20!=0 || s.stride<1 || s.stride>100 || s.seed==0 ||
        ! (s.dt_fraction>0 && s.dt_fraction<=.95 && s.stop>0 && s.stop<=250000 && s.pump>=0 &&
        s.pump<=2 && s.start>=0 && s.ramp>=0 && s.drive>=0 && s.drive<=2 && s.injected_w>0 &&
        s.w_atom>0 && s.w_atom<35 && s.gamma_perp>0 && s.gamma_parallel>0 && s.polarization_noise>=0 &&
        s.inversion_noise>=0 && s.noise_start>=0)) throw std::invalid_argument("configuration outside physical limits");
    return s;
}

class Random {
public:
    explicit Random(uint64_t seed): state(seed) {}
    double uniform() {
        state ^= state>>12; state ^= state<<25; state ^= state>>27;
        return (static_cast<double>((state*2685821657736338717ULL)>>11)+0.5) * 0x1.0p-53;
    }
    double normal() {
        if (spare) { spare=false; return saved; }
        double a=0.0, b=0.0, r=0.0;
        do { a=2*uniform()-1; b=2*uniform()-1; r=a*a+b*b; } while (r<=0 || r>=1);
        const double scale=std::sqrt(-2*std::log(r)/r);
        spare=true; saved=b*scale; return a*scale;
    }
private:
    uint64_t state;
    bool spare=false;
    double saved=0.0;
};

double smoother(double t, double t0, double ramp) {
    if (t<=t0) return 0.0;
    if (ramp<=0 || t>=t0+ramp) return 1.0;
    const double q=(t-t0)/ramp;
    return q*q*(3-2*q);
}

int run(const Settings& s) {
    const bool pec=s.device=="pec-slab";
    const int padding=s.cells/4;
    const int left=pec ? 0 : padding;
    const int right=left+s.cells;
    const int n=right+padding;
    const int monitor=right+padding/2;
    const double dx=1.0/s.cells, dt=s.dt_fraction*dx;
    const int64_t steps=std::llround(s.stop/dt);
    std::vector<C> e(n+1), h(n), p(n+1), disp(n+1);
    std::vector<double> d(n+1), pump(n+1), inv_eps(n+1), average(n+1), average2(n+1);
    std::vector<int> active;
    Random seeded(s.seed);
    for(int k=0; k<=n; ++k) {
        const double x=(k-left)*dx;
        // Dual-volume averaging at a jump gives the Yee diagonal permittivity.
        const double a=x-.5*dx, b=x+.5*dx;
        auto intersection=[&](double lo,double hi) {return std::max(0.,std::min(b,hi)-std::max(a,lo))/dx;};
        const double filling=pec ? intersection(0.,1.) : intersection(0.,.42)+intersection(.50,1.);
        inv_eps[k]=1./(1.+8.*filling);
        pump[k]=s.pump*filling;
        if (pump[k]>1e-12 && k>0 && k<n) active.push_back(k);
        d[k]=pump[k];
        if (filling>0) {
            // Smooth broadband start. Its random microscopic phase does not set the pump or injection.
            e[k]=1e-5*std::sin(3.141592653589793*x)*C(seeded.uniform()-.5,seeded.uniform()-.5);
            disp[k]=e[k]/inv_eps[k];
        }
    }
    const C half=dt/2.*C(s.gamma_perp,s.w_atom);
    const C transient=(1.-half)/(1.+half);
    const C coupling=-ii*s.gamma_perp*dt/(1.+half);
    const double half_relax=.5*dt*s.gamma_parallel;
    const double dt_relax=dt*s.gamma_parallel/(1.+half_relax);
    const double relax_c=(1.-half_relax)/(1.+half_relax);
    const double mur=(s.dt_fraction-1)/(s.dt_fraction+1);
    const C past_spatial=std::exp(ii*s.injected_w*dx);
    const C boundary_advance=std::exp(-ii*s.injected_w*dt);
    C incoming_phase=std::exp(-ii*s.injected_w*((n-right)*dx));
    const C detector_phase=std::exp(ii*s.injected_w*((n-monitor)*dx));
    std::ofstream times(s.out+"_trace.csv"), inversion(s.out+"_inversion.csv"), status(s.out+"_status.txt");
    if(!times || !inversion || !status) throw std::runtime_error("cannot write output files");
    times<<std::setprecision(12)<<"t,e_re,e_im,drive_re,drive_im,left_e_re,left_e_im\n";
    double window_start=std::max(s.stop*.80,s.start+s.ramp);
    if(s.drive==0) window_start=s.stop*.80;
    uint64_t inversion_samples=0;
    for(int64_t m=0; m<steps; ++m) {
        const double t=m*dt;
        const C east=e[n], east_prev=e[n-1], west=e[0], west_next=e[1];
        const double bnow=s.drive*smoother(t,s.start,s.ramp), bnext=s.drive*smoother(t+dt,s.start,s.ramp);
        const C old_in=bnow*incoming_phase;
        incoming_phase*=boundary_advance;
        const C new_in=bnext*incoming_phase;
        for(int k=0; k<n; ++k) h[k]+=s.dt_fraction*(e[k+1]-e[k]);
        for(int k=1; k<n; ++k) disp[k]+=s.dt_fraction*(h[k]-h[k-1]);
        const bool noisy=t>=s.noise_start && (s.polarization_noise>0 || s.inversion_noise>0);
        for(const int k:active) {
            const C prev=p[k];
            const C field_base=.5*(e[k]+inv_eps[k]*disp[k]);
            const C em_p=.5*inv_eps[k]*coupling;
            const C p0=transient*prev;
            auto advance=[&](double midpoint) {return (p0+coupling*midpoint*field_base)/(1.+em_p*midpoint);};
            auto relax=[&](C pol) {
                const C field=field_base-(.5*inv_eps[k])*pol;
                const double burn=std::imag(std::conj(field)*(.5*(pol+prev)));
                return relax_c*d[k]+dt_relax*(pump[k]+burn);
            };
            C pol=advance(d[k]);
            double dn=relax(pol);
            pol=advance(.5*(d[k]+dn));
            dn=relax(pol);
            if(noisy) {
                // Explicit, stated classical white Langevin convention. Each real component
                // has covariance q_p(x) delta(x-x') delta(t-t') with q_p∝D+1.
                if(s.polarization_noise>0) {
                    const double sig=std::sqrt(s.polarization_noise*std::max(0.,1.+d[k])*dt/dx);
                    pol+=sig*C(seeded.normal(),seeded.normal());
                }
                if(s.inversion_noise>0) dn+=std::sqrt(s.inversion_noise*dt/dx)*seeded.normal();
            }
            p[k]=pol;
            d[k]=dn;
        }
        for(int k=1; k<n; ++k) e[k]=inv_eps[k]*(disp[k]-p[k]);
        e[0]=pec ? C{} : west_next+mur*(e[1]-west);
        e[n]=east_prev-old_in*past_spatial+mur*(e[n-1]-new_in*past_spatial-east+old_in)+new_in;
        if (m%s.stride==0) {
            if (!std::isfinite(std::abs(e[monitor])) || std::abs(e[monitor])>1e5)
                throw std::runtime_error("unstable field");
            const C at_monitor=new_in*detector_phase;
            const C outgoing=e[monitor]-at_monitor;
            const C from_left=pec ? C{} : e[padding/2];
            times<<t+dt<<','<<outgoing.real()<<','<<outgoing.imag()<<','<<at_monitor.real()<<','<<at_monitor.imag()<<','
                 <<from_left.real()<<','<<from_left.imag()<<'\n';
            if (t>=window_start) {
                for(const int k:active) { average[k]+=d[k]; average2[k]+=d[k]*d[k]; }
                ++inversion_samples;
            }
        }
    }
    const double denom=std::max(1.,static_cast<double>(inversion_samples));
    inversion<<std::setprecision(12)<<"x,D_mean,D_rms_fluctuation,D0\n";
    for(const int k:active) {
        const double mean=average[k]/denom;
        const double rms=std::sqrt(std::max(0.,average2[k]/denom-mean*mean));
        inversion<< ((k-left)*dx) <<','<<mean<<','<<rms<<','<<pump[k]<<'\n';
    }
    status<<std::setprecision(12)<<"device "<<s.device<<"\ncells "<<s.cells<<"\ndt "<<dt<<"\nsteps "<<steps
          <<"\nmonitor "<<(monitor-left)*dx<<"\ninversion_samples "<<inversion_samples<<"\n";
    return 0;
}

int main(int argc, char** argv) {
    try { return run(options(argc,argv)); }
    catch(const std::exception& e) { std::cerr<<e.what()<<'\n';return 2; }
}
