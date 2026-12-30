// Physical delayed two-coupler feedback. Units: t ns, f cycles/ns, field e^{-i omega t}.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using C = std::complex<double>;
constexpr double pi = 3.141592653589793238462643;
constexpr double henry = 5.;
constexpr double k0_laser_ghz = 50.;
constexpr double k_external_ghz = 11.;
constexpr double half_loss_per_ns = pi*(k0_laser_ghz+k_external_ghz);
const double rate_field_per_ns = 2*pi*k_external_ghz/std::sqrt(1+henry*henry);
constexpr double carrier_rec_per_ns = 1.;
constexpr double electron_charge = 1.602176634e-19;
constexpr double volume = 1.e-16;
constexpr double gain_times_volume_si = 1.e-10;
constexpr double transparency_si = 1.e24;
constexpr double source_bias = .25;
constexpr double current_tuning_si = 1.e13;
constexpr double prep = 45.;
constexpr double end_scan = 1230.8823529411764;
constexpr double stop = 1260.8823529411764;
constexpr double fsr = 1.45;
constexpr double extent = 4.2*fsr;

using Wave = std::array<C,8>;
struct Optics {
    std::array<std::array<C,4>,4> matrix{};
    std::array<double,3> delay{};
    std::array<C,3> phasor{};
};

Optics read_optics(const std::string &name) {
    Optics configuration;
    std::ifstream file(name);
    double re, im;
    for (auto &row : configuration.matrix)
        for (auto &value : row) {
            if (!(file >> re >> im)) throw std::runtime_error("invalid local scattering response");
            value = C(re,im);
        }
    for (int i=0;i<3;++i) {
        if (!(file >> configuration.delay[i] >> re >> im) || configuration.delay[i]<=0)
            throw std::runtime_error("invalid propagation link");
        configuration.phasor[i] = C(re,im);
    }
    return configuration;
}

struct History {
    double dt;
    std::vector<Wave> values;

    History(double step,double length) : dt(step), values(static_cast<std::size_t>(std::ceil(length/step))+4) {}

    C at(int port,double step_offset) const {
        if (step_offset<0.) return {};
        auto lo = static_cast<std::size_t>(std::floor(step_offset));
        double ratio = step_offset-lo;
        return (1.-ratio)*values[lo%values.size()][port]+ratio*values[(lo+1)%values.size()][port];
    }

    void set(std::size_t i,const Wave &sample) {values[i%values.size()] = sample;}
};

double free_frequency(double t,int direction) {
    if (t<=prep) return -direction*extent;
    if (t>=end_scan) return direction*extent;
    return direction*extent*(2.*(t-prep)/(end_scan-prep)-1.);
}

Wave delayed_input(const Optics &op,const History &past,double stage,bool mirror) {
    Wave a{};
    const double left = stage-op.delay[0]/past.dt;
    const double right = stage-op.delay[1]/past.dt;
    const double back = stage-op.delay[2]/past.dt;
    a[3] = op.phasor[0]*past.at(5,left);
    a[5] = op.phasor[0]*past.at(3,left);
    a[7] = op.phasor[1]*past.at(1,right);
    a[1] = op.phasor[1]*past.at(7,right);
    if (mirror) a[6] = op.phasor[2]*past.at(6,back);
    return a;
}

Wave scatter(const Optics &optics,const Wave &input) {
    Wave out{};
    for (int i=0;i<4;++i)
        for (int j=0;j<4;++j) {
            out[i] += optics.matrix[i][j]*input[j];
            out[4+i] += optics.matrix[i][j]*input[4+j];
        }
    return out;
}

struct Carrier {
    double threshold_inversion = half_loss_per_ns*1.e9/gain_times_volume_si;
    double threshold_density = transparency_si+threshold_inversion;
    double pump_unit = (source_bias/(electron_charge*volume)*1.e-9-carrier_rec_per_ns*threshold_density)/threshold_inversion;

    double advance(double n,double optical_power,double free,double dt) const {
        double selected_current_delta = 2*pi*free*1.e9/current_tuning_si;
        double increment = selected_current_delta/(electron_charge*volume)*1.e-9/threshold_inversion;
        double damp = carrier_rec_per_ns+pump_unit*optical_power;
        double drive = pump_unit*(1.-optical_power)+increment;
        double stationary = drive/damp;
        return stationary+(n-stationary)*std::exp(-damp*dt);
    }
};

C march_field(C a,C linear,C remote,double dt) {
    const C advance = std::exp(dt*linear);
    if (std::abs(dt*linear)<1.e-6)
        return advance*a + dt*(1.+.5*dt*linear)*remote;
    return advance*a+(advance-1.)*remote/linear;
}

int simulate(const Optics &optics,const std::string &out,int direction,bool mirror,double dt) {
    if ((direction!=1&&direction!=-1) || (dt!=.00010&&dt!=.00005))
        throw std::runtime_error("unexpected sweep options");
    std::ofstream file(out,std::ios::binary);
    if (!file) throw std::runtime_error("unable to open trace output");
    const Carrier material;
    if (!(material.pump_unit>0)) throw std::runtime_error("the nominal pump is not above threshold");
    History history(dt,std::max(optics.delay[0],optics.delay[1]));
    C field=1.;
    double carrier=0.;
    const auto intervals=static_cast<std::uint64_t>(std::llround(stop/dt));
    const auto output_stride=static_cast<int>(std::llround(.005/dt));
    const C direct_loss=-rate_field_per_ns*optics.matrix[0][0];
    for (std::uint64_t sample=0; sample<=intervals; ++sample) {
        const double t=sample*dt;
        auto at_start=delayed_input(optics,history,double(sample),mirror);
        at_start[0]=field;
        const auto b=scatter(optics,at_start);
        history.set(sample,b);
        const auto return_at_middle=scatter(optics,delayed_input(optics,history,double(sample)+.5,mirror))[0];
        const double free=free_frequency(t+.5*dt,direction);
        const auto linear=[&](double normalized_inversion) {
            return C(1.,henry)*half_loss_per_ns*normalized_inversion+C(0.,-2*pi*free)+direct_loss;
        };
        const C driving=-rate_field_per_ns*return_at_middle;
        const C half_field=march_field(field,linear(carrier),driving,.5*dt);
        const double middle_power=std::norm(half_field);
        const double middle_carrier=material.advance(carrier,middle_power,free,.5*dt);
        const C d=linear(middle_carrier)*half_field+driving;
        if (sample%output_stride==0) {
            const double emission=-std::imag(std::conj(half_field)*d)/(2*pi*std::max(middle_power,1.e-15));
            const std::array<double,8> data{{t+.5*dt,free,emission,middle_power,middle_carrier,
                                            std::norm(b[0]),std::norm(b[2]),std::norm(b[4])}};
            for (double value:data)
                if (!std::isfinite(value)) throw std::runtime_error("nonfinite laser trace");
            file.write(reinterpret_cast<const char *>(data.data()),sizeof(double)*data.size());
        }
        field=march_field(field,linear(middle_carrier),driving,dt);
        carrier=material.advance(carrier,middle_power,free,dt);
        if (!std::isfinite(std::norm(field)) || material.threshold_density+material.threshold_inversion*carrier<0.)
            throw std::runtime_error("carrier or field escaped its physical reduction");
    }
    if (!file) throw std::runtime_error("unable to complete trace output");
    return 0;
}

int main(int argc,char **argv) {
    try {
        if (argc!=6) throw std::runtime_error("usage: optics out direction mirror dt");
        return simulate(read_optics(argv[1]),argv[2],std::stoi(argv[3]),std::stoi(argv[4])!=0,std::stod(argv[5]));
    } catch (const std::exception &error) {
        std::cerr<<error.what()<<'\n';
        return 1;
    }
}
