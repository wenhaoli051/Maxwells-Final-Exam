// Start the calibrated R2 feedback equations on a specified exact stationary branch.
#define main original_frozen_main
#include "frozen_s_laser.cpp"
#undef main

struct Prepared {
    double emission = 0.;
    double carrier = 0.;
    double amplitude = 0.;
    Wave incoming{}, outgoing{};
};

Prepared prepared(const char *path) {
    std::ifstream input(path);
    Prepared value;
    if (!(input >> value.emission >> value.carrier >> value.amplitude) || value.amplitude <= 0.)
        throw std::runtime_error("invalid prelocked state");
    for (auto *ports : {&value.incoming, &value.outgoing}) {
        for (auto &element : *ports) {
            double re, im;
            if (!(input >> re >> im)) throw std::runtime_error("missing prelocked ports");
            element = C(re, im);
        }
    }
    if (std::abs(value.incoming[0] - value.amplitude) > 1.e-10)
        throw std::runtime_error("prehistory has inconsistent laser phase or amplitude");
    return value;
}

struct FilledHistory {
    History recent;
    Wave amplitude;
    double frequency;

    FilledHistory(double dt, double delay, const Wave &a, double f) : recent(dt, delay), amplitude(a), frequency(f) {}

    C at(int port, double step) const {
        if (step >= 0.) return recent.at(port, step);
        return amplitude[port] * std::exp(C(0., -2.*pi*frequency*recent.dt*step));
    }
};

Wave outward(const Optics &optics, const FilledHistory &input, double step) {
    Wave wave{};
    for (int i = 0; i < 8; ++i) wave[i] = input.at(i, step);
    return scatter(optics, wave);
}

Wave inward(const Optics &optics, const FilledHistory &output, double step) {
    Wave wave{};
    const double dt=output.recent.dt;
    const double left=step-optics.delay[0]/dt, right=step-optics.delay[1]/dt;
    const double back=step-optics.delay[2]/dt;
    wave[3]=optics.phasor[0]*output.at(5,left);
    wave[5]=optics.phasor[0]*output.at(3,left);
    wave[7]=optics.phasor[1]*output.at(1,right);
    wave[1]=optics.phasor[1]*output.at(7,right);
    wave[6]=optics.phasor[2]*output.at(6,back);
    return wave;
}

double local_transit(const char *path) {
    std::ifstream input(path);
    std::string line;
    for (int i=0; i<19; ++i)
        if (!std::getline(input, line)) throw std::runtime_error("incomplete original optics input");
    double delay=0.;
    if (!(input >> delay) || delay <= .0001 || delay > .001)
        throw std::runtime_error("invalid local causal transit");
    return delay;
}

int prelocked(const Optics &optics, const Prepared &initial, const char *out, int direction, double dt, double local) {
    if ((direction!=1 && direction!=-1) || (dt!=.0001 && dt!=.00005) || dt>=local)
        throw std::runtime_error("unsupported fixed R2 time step or scan direction");
    std::ofstream output(out,std::ios::binary);
    if (!output) throw std::runtime_error("cannot open trace output");
    const Carrier material;
    FilledHistory incoming(dt,local,initial.incoming,initial.emission);
    FilledHistory outgoing(dt,std::max({optics.delay[0],optics.delay[1],optics.delay[2]}),initial.outgoing,initial.emission);
    C field=initial.amplitude;
    double carrier=initial.carrier;
    const auto intervals=static_cast<std::uint64_t>(std::llround(stop/dt));
    const auto output_stride=static_cast<int>(std::llround(.005/dt));
    for (std::uint64_t sample=0; sample<=intervals; ++sample) {
        const double t=sample*dt, stages=static_cast<double>(sample), delay=local/dt;
        const Wave b=outward(optics,incoming,stages-delay);
        outgoing.recent.set(sample,b);
        auto a=inward(optics,outgoing,stages);
        a[0]=field;
        incoming.recent.set(sample,a);
        const C drive=-rate_field_per_ns*outward(optics,incoming,stages+.5-delay)[0];
        const double free=free_frequency(t+.5*dt,direction);
        const auto linear=[&](double n) { return C(1.,henry)*half_loss_per_ns*n+C(0.,-2.*pi*free); };
        const C middle=march_field(field,linear(carrier),drive,.5*dt);
        const double power=std::norm(middle);
        const double middle_carrier=material.advance(carrier,power,free,.5*dt);
        const C derivative=linear(middle_carrier)*middle+drive;
        if (sample%output_stride==0) {
            const double emission=-std::imag(std::conj(middle)*derivative)/(2*pi*std::max(power,1.e-15));
            const std::array<double,8> row{{t+.5*dt,free,emission,power,middle_carrier,
                                           std::norm(b[0]),std::norm(b[2]),std::norm(b[4])}};
            for (double x : row)
                if (!std::isfinite(x)) throw std::runtime_error("nonfinite prelocked trace");
            output.write(reinterpret_cast<const char *>(row.data()),sizeof row);
        }
        field=march_field(field,linear(middle_carrier),drive,dt);
        carrier=material.advance(carrier,power,free,dt);
        if (!std::isfinite(std::norm(field)) || material.threshold_density+material.threshold_inversion*carrier<0.)
            throw std::runtime_error("field or carrier escaped physical support");
    }
    if (!output) throw std::runtime_error("unable to complete prelocked trace output");
    return 0;
}

int main(int argc,char **argv) {
    try {
        if (argc!=6) throw std::runtime_error("usage: optics initial out direction dt");
        return prelocked(read_optics(argv[1]),prepared(argv[2]),argv[3],std::stoi(argv[4]),std::stod(argv[5]),local_transit(argv[1]));
    } catch (const std::exception &failure) {
        std::cerr << failure.what() << '\n';
        return 1;
    }
}
