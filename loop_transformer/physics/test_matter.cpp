#include "combustion.hpp"
#include "fluid.hpp"
#include "heat.hpp"
#include "rubber.hpp"

#include <array>
#include <chrono>
#include <cstring>
#include <cmath>
#include <cstdio>

namespace {
struct Checks {
    int total = 0, failed = 0;
    void near(const char* law, double actual, double expected, double tolerance = 1e-9) {
        ++total;
        if (!(std::abs(actual-expected) <= tolerance)) {
            if (++failed <= 20)
                std::fprintf(stderr,"%s: got %.14g, expected %.14g within %.4g\n",law,actual,expected,tolerance);
        }
    }
};

void rubber_tests(Checks& c) {
    using namespace phys;
    // Integrate independent tangential spring rates against a parabolic
    // pressure profile. Sliding stress follows velocity (1,-2).
    for(double strain:{.00001,.015,.045,.12,.5}){
        const double tx=25*strain,ty=-19*2*strain,demand=std::hypot(tx,ty);
        const double vx=1/std::sqrt(5.),vy=-2/std::sqrt(5.),mu=1.23,kin=.98;
        double x=0,y=0,m=0;
        constexpr int n=40000;
        for(int i=0;i<n;i++){
            const double t=(i+.5)/n,p=6*t*(1-t);
            const bool stick=2*t*demand<=mu*p;
            double fx=stick?2*t*tx:kin*p*vx,fy=stick?2*t*ty:kin*p*vy;
            x+=fx/n;y+=fy/n;m+=(t-.5)*fy/n;
        }
        auto b=brush_weights(demand/(3*mu),kin);
        c.near("combined x",tx*b.elastic+vx*b.sliding,x,1.5e-5);
        c.near("combined y",ty*b.elastic+vy*b.sliding,y,1.5e-5);
        c.near("combined moment",ty*b.elastic_trail+vy*b.sliding_trail,m,1.5e-5);
    }
    // A patch of stiffness 21 N/rad per N and half-length 1.05e-5 m per N, trail a third of that, on a yaw spring.
    // Balance of the twist by iteration against the closed form, both scaled to 3800 N.
    const double yaw=21*1.05e-5/3*1e4*1e4;                   // N m/rad, puts the greatest stiffness at 10 kN
    auto held=[&](double n){double twist=0;for(int i=0;i<4000;i++)twist+=.05*(21*n*(1-twist)*1.05e-5*n/3/yaw-twist);return 21*n*(1-twist);};
    for(double n:{500.,3800.,8000.,10000.,14000.})
        c.near("casing twist",casing_twist(n,3800,1e4)*n/3800,held(n)/held(3800),1e-9);
    // A 0.03 m wide foundation on a 0.1 incline changes edge indentation by 1 mm.
    const auto inclined=strip_loads(.1,.03,.002,0);
    c.near("inclined negative strip",inclined.fraction[0],.5);
    c.near("inclined centre strip",inclined.fraction[1],1./3);
    c.near("inclined positive strip",inclined.fraction[2],1./6);
    const auto lifted=strip_loads(1,.09,.001,0);
    c.near("unilateral edge support",lifted.fraction[0],1);
    const auto crowned=strip_loads(0,.3,.002,.003);
    c.near("crowning concentrates load",crowned.fraction[1],2./3);
    const auto shoulders=strip_loads(0,.3,.002,-.003);
    c.near("concave unloaded centre",shoulders.fraction[1],0);
    c.near("loss arm from chord",flex_loss_arm(.25,.05,.04),.006);
    c.near("surface shear at softening interval",hot_shear_fraction(390,350,40),.5);
    const RubberCurve curve{{0.5,1,1},{0.8,10,1},300,2,10,1e5,0.5};
    // At the adhesion peak the second contribution is one standard deviation off its peak.
    c.near("master curve",rubber_friction(curve,1,300,1e5),0.9852245277701068);
    c.near("time-temperature and pressure shift",rubber_friction(curve,-10,310,4e5),0.4926122638850534);
    c.near("relaxation after a half-life",relax_slip(0.2,1,2,4,std::log(2.0)),0.6);
    c.near("rolling moment/load balance",rolling_loss_force(100,0.002,0.1),2);
    c.near("abrasion",abrasion_volume(500,2e-11),1e-8,1e-20);
    const BrushPatch p{0.4,20000,1500,0.8,0.4};
    const double limit = p.load*p.friction, kinetic = p.load*p.sliding_friction;
    const double transport = 10, critical = 6*limit*transport/(p.stiffness*p.length);
    const double pi = std::acos(-1.0);
    // For uniform slip the only direction is the imposed slip itself.
    for (double fraction : {0.15,0.75,1.0,2.0}) for (double u : {0.,transport}) {
        const double speed = fraction*critical;
        const auto axial = brush_patch(p,{u,speed,0,0});
        const auto axial_row = brush_row(p,{u,speed,0,0},1024);
        for (int degree=0; degree<360; ++degree) {
            const double x = std::cos(degree*pi/180), y = std::sin(degree*pi/180);
            const BrushMotion m{u,speed*x,speed*y,0};
            const auto reduced = brush_patch(p,m), row = brush_row(p,m,1024);
            c.near("isotropic Fx",reduced.force_x,axial.force_x*x);
            c.near("isotropic Fy",reduced.force_y,axial.force_x*y);
            c.near("row isotropic Fx",row.force_x,axial_row.force_x*x);
            c.near("row isotropic Fy",row.force_y,axial_row.force_x*y);
            if (u == 0 || fraction >= 1) {
                c.near("full sliding Fx",reduced.force_x,-kinetic*x);
                c.near("full sliding Fy",reduced.force_y,-kinetic*y);
                c.near("full sliding row Fx",row.force_x,-kinetic*x);
                c.near("full sliding row Fy",row.force_y,-kinetic*y);
                c.near("symmetric sliding moment",reduced.moment_z,0);
                c.near("full sliding power",reduced.heat_rate,kinetic*speed);
            }
        }
    }
    const auto fallback = brush_patch({.4,20000,1500,.8},{0,3,4,0});
    c.near("default kinetic coefficient",fallback.force_x,-720);
    c.near("default kinetic coefficient transverse",fallback.force_y,-960);
    const double tiny = 1e-10;
    // In adhesion the free deflection rises linearly to L*slip/U at exit.
    const auto linear = brush_patch(p,{transport,tiny,0,0});
    c.near("initial stiffness per mean deflection",-linear.force_x/(p.length*tiny/(2*transport)),p.stiffness,1e-6);
    const auto signed_moment = [&](double fraction) {
        return brush_patch(p,{transport,0,fraction*critical,0}).moment_z;
    };
    c.near("initial aligning moment",signed_moment(.2)>0,1);
    c.near("opposite lateral slip reverses moment",signed_moment(-.2),-signed_moment(.2));
    c.near("moment zero crossing at d=2/5",signed_moment(.4),0);
    c.near("moment beyond crossing",signed_moment(.6)<0,1);
    c.near("peak exceeds kinetic limit",-brush_patch(p,{transport,critical*.4,0,0}).force_x>kinetic,1);
    const auto spin = brush_patch(p,{10,0,0,1});
    c.near("adhesive turning force",spin.force_y,-20000*.16/120);
    c.near("adhesive turning moment",spin.moment_z,0);
    c.near("adhesive turning share",spin.sliding_share,0);
    const auto fixed = brush_patch(p,{0,0,0,2});
    c.near("pure spin friction moment",fixed.moment_z,-kinetic*3*p.length/16);
    c.near("pure spin heat",fixed.heat_rate,-2*fixed.moment_z);
    c.near("pure spin net force",fixed.force_y,0);
    const auto compare = [&](BrushResult a, BrushResult b, double tol) {
        c.near("continuous Fx",a.force_x,b.force_x,tol);
        c.near("continuous Fy",a.force_y,b.force_y,tol);
        c.near("continuous moment",a.moment_z,b.moment_z,tol);
        c.near("continuous share",a.sliding_share,b.sliding_share,tol);
        c.near("continuous heat",a.heat_rate,b.heat_rate,tol);
    };
    for (double u : {0.,10.}) for (double frac : {.1,.95,1.3}) for (double w : {-1e-10,1e-10}) {
        const BrushMotion m{u,.6*critical*frac,-.8*critical*frac,0};
        compare(brush_patch(p,{u,m.slip_x,m.slip_y,w}),brush_patch(p,m),2e-7);
    }
    for (double w : {-3.,0.,4.}) {
        // Centre velocity chosen so entry speed touches the static threshold.
        const double vy = .8*critical-w*p.length/2;
        const auto boundary = brush_patch(p,{transport,.6*critical,vy,w});
        for (double eps : {-1e-10,1e-10})
            compare(brush_patch(p,{transport,.6*critical,vy+eps,w}),boundary,2e-7);
    }
    // Practical range |spin| L <= slip speed. Normalize errors by physical scales
    // so a change in sign of one small component does not hide a large absolute error.
    for (int degree=0; degree<360; degree+=11) for (double fraction : {.01,.3,.7,1.,1.4,3.})
        for (double turn : {-1.,-.6,-.02,0.,.02,.6,1.}) for (double u : {0.,transport}) for (double mu : {0.,.4}) {
            auto material = p;
            material.sliding_friction = mu;
            const double speed = fraction*critical;
            const BrushMotion m{u,speed*std::cos(degree*pi/180),speed*std::sin(degree*pi/180),
                                turn*speed/p.length};
            const auto a = brush_patch(material,m), b = brush_row(material,m,8192);
            c.near("vector row resultant",std::hypot(a.force_x-b.force_x,a.force_y-b.force_y),0,2e-4*limit);
            c.near("vector row moment",a.moment_z,b.moment_z,1e-4*limit*p.length);
            c.near("vector row sliding length",a.sliding_share,b.sliding_share,1e-4);
            c.near("vector row power",a.heat_rate,b.heat_rate,3e-4*limit*speed);
            const double work = -(a.force_x*m.slip_x+a.force_y*m.slip_y+a.moment_z*m.spin);
            c.near("passive contact",work>=-1e-10,1);
            c.near("mechanical power to heat",a.heat_rate,work);
        }
    for (double spin_rate : {-1e4,-100.,0.,100.,1e4}) for (double u : {0.,.001,10.})
        for (double vy : {-1.,0.,1.}) {
            const BrushMotion m{u,.01,vy,spin_rate};
            const auto a = brush_patch(p,m);
            const double work = -(a.force_x*m.slip_x+a.force_y*m.slip_y+a.moment_z*m.spin);
            c.near("large spin force bound",std::hypot(a.force_x,a.force_y)<=limit+1e-9,1);
            c.near("large spin dissipation",work>=-1e-9 && std::isfinite(work),1);
        }
    // Pure turning at twice the static threshold: after reversal the free
    // spring traverses the yield circle before reaching the opposite side.
    const auto reversal = brush_row(p,{transport,0,0,4*critical/p.length},16384);
    c.near("reversal reattachment",reversal.sliding_share,1-std::sqrt(.5)/2,2e-4);
    compare(brush_patch(p,{0,0,0,0}),{},0);
}

void heat_tests(Checks& c) {
    using namespace phys;
    c.near("node energy",heat_added({800,300},2000).temperature,302.5);
    c.near("plane slab",conduction_power(.2,.05,.01,350,300),50);
    c.near("Newton cooling",convection_power(12,.5,300,310),-60);
    c.near("black enclosure",radiation_power(1,1,400,300),992.315523325);
    c.near("plate laminar",nusselt_plate(10000,1),66.4);
    c.near("plate turbulent",nusselt_plate(1e6,1),1463.54217458,1e-8);
    c.near("cylinder crossflow",nusselt_cylinder(1e4,.7),53.32778867,1e-8);
    c.near("disc laminar",nusselt_rotating_disc(1e4,.71),36);
    c.near("disc mixed",nusselt_rotating_disc(1e6,.71),861.57070363,1e-8);
    // Dittus and Boelter by hand: .023 (5e4)^.8 .7^.4 = 114.5. A long port with steady flow is a pipe.
    c.near("tube",nusselt_tube(5e4,.7),114.5,.5);
    c.near("port",port_heat(.02,1,.04,4e3,1100,500)/port_heat(.02,1,.04,2e3,1100,500),2,.02);
    // Kays and London, table for both streams unmixed: .476 at NTU 1 and equal rates, .740 at NTU 2 and one half; and 1 - e^-NTU against a stream that stays warm.
    c.near("crossflow, equal rates",crossflow_effectiveness(1,1),.476,.01);c.near("crossflow, half",crossflow_effectiveness(2,.5),.740,.01);c.near("against boiling",crossflow_effectiveness(1,0),1-std::exp(-1),1e-12);
    c.near("core with ample water",core_exchange({1000,.2,1e9},2,4,4000),2012*crossflow_effectiveness(1000/2012.,2012/16000.),.5);
    c.near("dimensional film coefficient",convection_coefficient(50,.026,.1),13);
    c.near("effusivity",thermal_effusivity(4,1000,1000),2000);
    c.near("partition at equal interface temperature",heat_share(2000,8000),.2);
    std::array<HeatNode,3> nodes{{{1,260},{2,310},{3,1060.0/3}}};
    const HeatLink links[] = {{0,1,.5},{1,2,3},{2,0,2},{1,0,.5}};
    double scratch[9];
    c.near("implicit solve",heat_network_step(nodes.data(),3,links,4,nullptr,1,nodes.data(),scratch),1);
    double energy = 0;
    for (int i=0; i<3; ++i) {
        c.near("manufactured nodal balance",nodes[i].temperature,310+10*i);
        energy += nodes[i].temperature*nodes[i].capacity;
    }
    c.near("closed network energy",energy,1940);
    const double powers[] = {12,-3,6};
    const HeatLink stiff[] = {{0,1,1e12},{1,2,1e12}};
    heat_network_step(nodes.data(),3,stiff,2,powers,2,nodes.data(),scratch);
    for (const auto n : nodes) c.near("stiff network equilibrium",n.temperature,1970.0/6,2e-9);
    c.near("reject invalid network",heat_network_step(nodes.data(),2,links,4,nullptr,1,nodes.data(),scratch),0);
    const PhaseMaterial water{373,4200,2000,2260000};
    auto state = phase_heat({363,0},water,2,2344000);
    c.near("boiling plateau",state.temperature,373);
    c.near("latent fraction",state.vapor_fraction,0.5);
    state = phase_heat(state,water,2,2300000);
    c.near("superheated vapor",state.temperature,383);
    state = phase_heat(state,water,2,-4644000);
    c.near("condensation and cooling",state.temperature,363);
    c.near("condensed fraction",state.vapor_fraction,0);
    c.near("saturation slope",saturation_temperature(std::exp(1.0)*1e5,1e5,300,500,600000),400);
}

void fluid_tests(Checks& c) {
    using namespace phys;
    const GasProperties gas{250,2};
    const auto v = gas_volume(0.5,1e5,400,gas);
    c.near("ideal gas mass",v.mass,.5);
    c.near("ideal gas energy",v.internal_energy,50000);
    const auto s = gas_state({.25,.75,75000},gas);
    c.near("gas pressure",s.pressure,3e5);
    c.near("gas temperature",s.temperature,400);
    c.near("gas density",s.density,3);
    const GasState upstream{1e5,300,0};
    for (double down : {0.0,5e4,9e4,1e5}) {
        // Reference from throat static temperature, density and kinetic enthalpy drop.
        const GasState downstream{down,280,0};
        const double expected = down == 1e5 ? 0 : down == 9e4 ? .0144015173121 : .0233355856061;
        c.near("nozzle mass flux",gas_orifice(upstream,downstream,{287,1.4},1e-4,1),expected,1e-12);
        c.near("reversed nozzle",gas_orifice(downstream,upstream,{287,1.4},1e-4,1),-expected,1e-12);
    }
    const auto fill = exchange_gas({.5,0,0},gas,.5,300,0);
    c.near("adiabatic filling",fill.volume.internal_energy,75000);
    c.near("filling mass",fill.volume.mass,.5);
    const auto drain = exchange_gas(fill.volume,gas,0,0,.25);
    c.near("adiabatic half-mass blowdown",drain.volume.internal_energy,18750);
    c.near("drain energy ledger",drain.enthalpy_out,56250);
    c.near("drain mass ledger",drain.mass_out,.25);
    const double mean_outlet_temperature = drain.enthalpy_out/(500*drain.mass_out);
    const auto receiver = exchange_gas(v,gas,drain.mass_out,mean_outlet_temperature,0);
    c.near("two-vessel transferred energy",receiver.volume.internal_energy,106250);
    c.near("two-vessel energy conservation",receiver.volume.internal_energy+drain.volume.internal_energy,125000);
    c.near("two-vessel mass conservation",receiver.volume.mass+drain.volume.mass,1);
    const auto empty = exchange_gas(drain.volume,gas,0,0,10);
    c.near("finite inventory",empty.mass_out,.25);
    c.near("empty residual energy",empty.volume.internal_energy,0);
    c.near("empty gas state",gas_state(empty.volume,gas).pressure,0);
    c.near("polytropic compression work",polytropic_work(1e5,.5,.25,2),-50000);
    c.near("isothermal expansion",polytropic_work(1e5,.5,1,1),34657.35902799727);
    c.near("nearly isothermal expansion",polytropic_work(1e5,.5,1,1+1e-12),34657.35902799727,2e-8);
    c.near("Bernoulli elevation and speed",bernoulli_pressure(1e5,1000,3,1,2,9.81),84380);
    c.near("Reynolds",reynolds_number(1000,-.1,.01,.001),1000);
    c.near("Darcy factor",pipe_friction_factor(1000,0),.064);
    c.near("rough pipe",pipe_friction_factor(1e5,.001),.0219662140141,1e-12);
    c.near("Poiseuille pressure drop",pipe_pressure_drop(1000,-.1,2,.01,.001,0),-64);
    c.near("Wood modulus",mixture_bulk_modulus(1e9,.01,1e5,1),1e9/100.99,1e-7);
    c.near("line pressure increment",line_pressure_change(2e9,.01,1e-7),20000);
    c.near("liquid jet",orifice_pressure_drop(.001,1000,.001,.5),2000);
    c.near("damping power sign",orifice_damping_force(-.1,.01,1000,.001,.5),20);
    c.near("dynamic pressure",dynamic_pressure(1.2,50),1500);
    const auto forces = fluid_forces(1500,2,.25,-.8);
    c.near("drag",forces.drag,750);
    c.near("lift",forces.lift,-2400);
    c.near("attached section",thin_surface_lift(-.1,.2),-.6283185307179586);
    c.near("stalled section",thin_surface_lift(.7853981633974483,.2),1.0325286656754198);
    c.near("normal section",thin_surface_lift(1.5707963267948966,.2),0);
    c.near("surface proximity",ground_effect_factor(.25,4),.5);
    c.near("expanded wake",wake_deficit(20,.75,2,10,.1),2.5);
    // Hydrodynamic lift balances 128800 Pa at 20 m/s in deep water.
    c.near("full fluid support",solid_support(20,128800,1),0);
    c.near("quarter fluid support",solid_support(10,128800,1),.75);
    c.near("dry support",solid_support(100,128800,water_wedge(0,{.12,.2,.03,.002,4e-4},10,128800).share),1);
    // Without grooves the film falls as exp(-1.2 sqrt(.644) x/W). From e hollows to one takes W/(1.2 sqrt(.644)).
    c.near("smooth surface",water_wedge(4e-4*2.718281828459045,{.4,.2,.2,0,4e-4},10,128800).share,.2/(1.2*.80249610590955)/.4,1e-12);
    c.near("twice as fast as floating",water_wedge(4e-4*2.718281828459045,{.8,.2,.2,0,4e-4},40,128800).share,2*.2/(1.2*.80249610590955)/.8,1e-9);
    // Grooves that never fill work side by side with the edges: 1/b+1/W.
    c.near("open grooves",water_wedge(4e-4*2.718281828459045,{.12,.2,.03,1e9,4e-4},10,128800).share,1/((1/.03+1/.2)*1.2*.80249610590955)/.12,1e-9);
    c.near("film in the hollows",water_wedge(3e-4,{.12,.2,.2,0,4e-4},10,128800).share,0);
    {double last=0;for(double g:{.0024,.0018,.0012,.0008,.0005,.0002}){const double w=water_wedge(.002,{.12,.2,.03,g,4e-4},10,128800).share;c.near("shallower grooves float more",w>=last,1);last=w;}}
    // Standard atmosphere at 1 km: pressure 89874.6 Pa.
    c.near("altitude density",air_density(281.65,1000),1.111654,3e-6);
    c.near("humid density",air_density(293.15,0,.5),1.1988773,2e-6);
}

void combustion_tests(Checks& c) {
    using namespace phys;
    const auto gas = gasoline_fuel(), methane = methane_fuel();
    c.near("nominal blend energy",gas.heating_value*.001,44000);
    c.near("nominal blend air",gas.stoich_air_fuel*.001,.0147);
    c.near("methane energy",methane.heating_value*.001,50000);
    c.near("methane air",methane.stoich_air_fuel*.001,.0172);
    c.near("cycle air charge",cycle_air_mass(.002,1.25,.8),.002);
    c.near("rich charge",equivalence_ratio(.0147,.0015,gas),1.5);
    c.near("no fuel",indicated_efficiency(4,1.5,0,.8,.5),0);
    c.near("Otto cycle and mixture",indicated_efficiency(4,1.5,.5,.8,.5),.35);
    c.near("spark phasing",spark_timing_factor(.4,.3,4),.96);
    const IgnitionDelay model{.004,600,1e5,1200*std::log(2.0),1};
    c.near("delay at reference",autoignition_delay(model,600,1e5),.004);
    c.near("hot compressed delay",autoignition_delay(model,1200,2e5),.001);
    const double exposure = knock_integral_step(0,autoignition_delay(model,600,1e5),.001);
    c.near("knock threshold in two intervals",knock_integral_step(exposure,autoignition_delay(model,1200,2e5),.00075),1);
    const auto energy = combustion_energy(.0147,.0015,gas,.4,.75,.25);
    c.near("indicated work",energy.work,13200);
    c.near("coolant heat",energy.coolant,7700);
    c.near("exhaust heat",energy.exhaust,23100);
    c.near("unburned energy",energy.unburned,22000);
    c.near("cycle ledger",energy.work+energy.exhaust+energy.coolant+energy.unburned,66000);
    const GasProperties ideal{250,2}; // cp=500, isentropic temperature doubles for a 4:1 pressure rise
    const auto state = exhaust_state(50000,.25,300,175000,ideal);
    c.near("exhaust stagnation temperature",state.temperature,700);
    c.near("exhaust density",state.density,1);
    c.near("expander",turbine_power(.2,800,4e5,1e5,ideal,.8),32000);
    c.near("compressor",compressor_power(.2,300,1e5,4e5,ideal,.75),40000);
    c.near("cooled charge",cooled_charge(330,300,.70),309);
    // At rest nothing is pressed into the pipe: 100 W for 1 s bring a rotor of 2 kg m² to 10 rad/s.
    const Blower map{.1,1,2,20,.5,.75,0,.01};
    c.near("blower starts",blow(map,0,1e5,300,1e3,0,100,4e5,1e5,300,ideal,1).speed,10);
    c.near("gate keeps the impeller whole",blow(map,20,1e5,300,1e3,0,1e6,4e5,1e5,300,ideal,1).speed,20);
    // An impeller at 300 m/s, closed head .5*300^2 = 45 kJ/kg, efficiency .8 and cp 500: into a shut pipe it presses up to (1+.8*45000/150000)^2 = 1.5376 bar and no further.
    const Blower stage2{.1,1,2,3000,.5,.8,0,.01};double pipe=1e5;for(int k=0;k<4000;k++)pipe=blow(stage2,3000,pipe,300,.02,0,1e9,9e5,1e5,300,ideal,.002).pressure;
    c.near("shut pipe",pipe,153760,20);
    // With .6 of its choke flow drawn it holds the head that the ellipse leaves, .8 of that: 1.4205 bar.
    double drawn=0;for(int k=0;k<4000;k++){const auto x=blow(stage2,3000,pipe,300,.02,.6,1e9,9e5,1e5,300,ideal,.002);pipe=x.pressure;drawn=x.flow;}
    c.near("open pipe",pipe,1e5*(1+.8*.8*45000/150000)*(1+.8*.8*45000/150000),20);c.near("what goes out comes in",drawn,.6,1e-3);
    const auto shaft = shaft_power_step(10,2,350,100,50,1.5);
    c.near("shaft kinetic energy",shaft.angular_speed,20);
    const auto stopped = shaft_power_step(10,2,0,250,50,1);
    c.near("shaft stops",stopped.angular_speed,0);
    c.near("unserved shaft work",stopped.energy_shortfall,200);
    c.near("friction pressure",friction_mean_effective_pressure({3e4,.01,1000,50},5e6,10),95000);
}
void benchmark() {
    using namespace phys;
    const BrushPatch p{.15,1.3e6,3500,1.18,.94};
    std::array<BrushMotion,256> cases;
    for (int i=0; i<256; ++i) {
        const double angle = i*.71, speed = .1+.04*i;
        cases[i] = {15,speed*std::cos(angle),speed*std::sin(angle),
                    speed*std::cos(2.3*i)/p.length};
    }
    constexpr int repeats = 8000;
    double checksum = 0;
    const auto start = std::chrono::steady_clock::now();
    for (int i=0; i<repeats; ++i) for (const auto& m : cases) {
        const auto r = brush_patch(p,m);
        checksum += r.force_x+r.force_y+r.moment_z+r.heat_rate+r.sliding_share;
    }
    const std::chrono::duration<double,std::micro> elapsed = std::chrono::steady_clock::now()-start;
    std::printf("%.3f microseconds per turning patch (%zu calls, checksum %.9g)\n",
                elapsed.count()/(repeats*cases.size()),repeats*cases.size(),checksum);
}
} // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::strcmp(argv[1],"--benchmark") == 0) { benchmark(); return 0; }
    Checks checks;
    rubber_tests(checks);
    heat_tests(checks);
    fluid_tests(checks);
    combustion_tests(checks);
    std::printf("%d checks, %d failures\n",checks.total,checks.failed);
    return checks.failed != 0;
}
