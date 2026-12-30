// Add the independently verified local positive optical transit to the same laser and sweep.
#define main frozen_s_main
#include "frozen_s_laser.cpp"
#undef main

double read_transit(const std::string &name) {
    std::ifstream file(name);
    std::string line;
    for (int i=0;i<19;++i)
        if (!std::getline(file,line)) throw std::runtime_error("optical input ended before the transit delay");
    double local;
    if (!(file>>local) || local<=.0001 || local>.001)
        throw std::runtime_error("unknown local coupler propagation delay");
    return local;
}

Wave local_out(const Optics &optics,const History &incoming,double at) {
    Wave sample{};
    for (int k=0;k<8;++k) sample[k]=incoming.at(k,at);
    return scatter(optics,sample);
}

int simulate_with_transit(const Optics &optics,const std::string &out,int direction,bool mirror,double dt,double local) {
    if ((direction!=1&&direction!=-1) || (dt!=.00010&&dt!=.00005) || dt>=local)
        throw std::runtime_error("unexpected sweep options or noncausal local update");
    std::ofstream file(out,std::ios::binary);
    if (!file) throw std::runtime_error("unable to open backed trace output");
    const Carrier material;
    const double delay_steps=local/dt;
    History incoming(dt,local);
    History outgoing(dt,std::max({optics.delay[0],optics.delay[1],optics.delay[2]}));
    C field=1.;
    double carrier=0.;
    const auto intervals=static_cast<std::uint64_t>(std::llround(stop/dt));
    const auto output_stride=static_cast<int>(std::llround(.005/dt));
    for (std::uint64_t sample=0;sample<=intervals;++sample) {
        const double t=sample*dt;
        const Wave b=local_out(optics,incoming,double(sample)-delay_steps);
        outgoing.set(sample,b);
        auto a=delayed_input(optics,outgoing,double(sample),mirror);
        a[0]=field;
        incoming.set(sample,a);
        const auto mid_response=local_out(optics,incoming,double(sample)+.5-delay_steps);
        const double free=free_frequency(t+.5*dt,direction);
        const auto linear=[&](double normalized_inversion) {
            return C(1.,henry)*half_loss_per_ns*normalized_inversion+C(0.,-2*pi*free);
        };
        const C drive=-rate_field_per_ns*mid_response[0];
        const C midpoint=march_field(field,linear(carrier),drive,.5*dt);
        const double power=std::norm(midpoint);
        const double mid_carrier=material.advance(carrier,power,free,.5*dt);
        const C df=linear(mid_carrier)*midpoint+drive;
        if (sample%output_stride==0) {
            const double emission=-std::imag(std::conj(midpoint)*df)/(2*pi*std::max(power,1.e-15));
            const std::array<double,8> data{{t+.5*dt,free,emission,power,mid_carrier,
                                            std::norm(b[0]),std::norm(b[2]),std::norm(b[4])}};
            for (double x:data)
                if (!std::isfinite(x)) throw std::runtime_error("nonfinite laser trace");
            file.write(reinterpret_cast<const char *>(data.data()),sizeof(double)*data.size());
        }
        field=march_field(field,linear(mid_carrier),drive,dt);
        carrier=material.advance(carrier,power,free,dt);
        if (!std::isfinite(std::norm(field)) || material.threshold_density+material.threshold_inversion*carrier<0.)
            throw std::runtime_error("carrier or field escaped its physical reduction");
    }
    if (!file) throw std::runtime_error("unable to complete trace output");
    return 0;
}

int main(int argc,char **argv) {
    try {
        if (argc!=6) throw std::runtime_error("usage: optics out direction mirror dt");
        return simulate_with_transit(read_optics(argv[1]),argv[2],std::stoi(argv[3]),std::stoi(argv[4])!=0,
                                     std::stod(argv[5]),read_transit(argv[1]));
    } catch (const std::exception &error) {
        std::cerr<<error.what()<<'\n';
        return 1;
    }
}
