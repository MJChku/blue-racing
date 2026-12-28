// The engine as a whole: what its pipes leave of the pressures, and the torque that its cylinders make less what rubs. The laws are in physics/.
#include <cstring>
#include "../physics/combustion.hpp"
#include "../physics/work_cycle.hpp"
namespace {
using namespace phys;
#define X(name,count) double name[count];
struct BreathIn {
#include "breath.def"
};
struct BreathOut {
#include "breath_out.def"
};
struct MotorIn {
#include "motor.def"
};
struct MotorOut {
#include "motor_out.def"
};
#undef X
bool finite(const double* p,size_t n){for(size_t i=0;i<n;i++)if(!std::isfinite(p[i]))return false;return true;}
// Loss of ram pressure in a pipe through which `flow` kg/s of density rho pass.
double loss(const double* pipe,double flow,double rho){const double area=.25*pi*pipe[1]*pipe[1];return area>0?pipe[0]*flow*flow/(2*rho*area*area):0;}
}
#pragma GCC visibility push(default)
extern "C" int engine_breath(const double* p,double* q){
 BreathIn in;if(!finite(p,sizeof in/sizeof(double)))return -1;
 std::memcpy(&in,p,sizeof in);BreathOut out{};
 constexpr GasProperties air{287,1.4},burnt{287,1.34};constexpr double hot=1150,waste=.40;       // K in front of the turbines, and the share that the gates can lead past them (estimates)
 const double held=in.air[1]+std::max(0.,in.boost[0]);
 out.inlet_temperature[0]=in.air[0];
 for(int j=0;j<16;j++){
  const double cycles=in.rpm[j]/120;double flow=.95*held/(287*310)*in.swept[0]*cycles,back=0;
  for(int turn=0;turn<3;turn++){
   const double before=in.air[1]-loss(in.filter,.5*flow,in.air[1]/(287*in.air[0]));
   const double rise=in.air[0]*(std::pow((held+loss(in.throttle,flow,held/(287*320)))/std::max(3e4,before),(air.gamma-1)/air.gamma)-1)/.74;       // behind the compressors
   const double T=in.boost[0]>0?in.air[0]+std::max(0.,rise)*(1-in.cooler[0]):in.air[0];if(j==8)out.inlet_temperature[0]=T;
   // Each of eight cylinders draws and blows for about a third of the time: the mean square of the flow is three times the square of the mean.
   out.inlet_pressure[j]=std::max(2e4,(in.boost[0]>0?held:before-loss(in.throttle,flow,1.15))-3*loss(in.runner,flow/8,held/(287*T)));
   flow=.95*out.inlet_pressure[j]/(287*T)*in.swept[0]*cycles;const double gas=flow*1.08;
   back=in.air[1];for(int k=0;k<2;k++)back+=loss(in.silencer,.5*gas,back/(287*1000))+loss(in.downpipe,.5*gas,back/(287*1000)),back=k?back:in.air[1]+.5*(back-in.air[1]);
   double ratio=1;
   if(in.turbine_area[0]>0){
    // Power for the compressors, and a nozzle that has to swallow what the gates cannot take (choked above 1.86).
    const double need=std::max(0.,rise)*1005*flow/(.72*gas*1150*hot);ratio=std::pow(std::max(.2,1-need),-burnt.gamma/(burnt.gamma-1));
    const double least=gas*(1-waste)*std::sqrt(hot)/(in.turbine_area[0]*.0397)/back;       // the ratio if it were choked
    ratio=std::max(ratio,least>1.86?least:1+.86*(least/1.86)*(least/1.86));
   }
   if(turn==2){
    // With the gates shut all the gas goes through the nozzle. Less boost needs less power, and makes less gas.
    out.reach[j]=1;
    if(in.turbine_area[0]>0 && in.boost[0]>0){
     auto drives=[&](double share){const double p=in.air[1]+share*in.boost[0],part=p/held,choked=part*gas*std::sqrt(hot)/(in.turbine_area[0]*.0397)/back;
      const double most=choked>1.86?choked:1+.86*(choked/1.86)*(choked/1.86);
      // The impellers must also be able to press so high at that flow without flying apart.
      if(p>before*std::pow(1+.74*head_coefficient*tip_limit*tip_limit*head_left(part*flow/std::max(.05,in.turbo[1]))/(1005*in.air[0]),3.5))return false;
      return turbine_power(gas,hot,most,1,burnt,.72)>=compressor_power(flow,in.air[0],1,std::max(1.,p/before),air,.74);};
     if(!drives(1)){double low=0,high=1;for(int k=0;k<12;k++){const double m=.5*(low+high);(drives(m)?low:high)=m;}out.reach[j]=low;}
    }
   }
   out.turbine_ratio[j]=ratio;
   out.outlet_pressure[j]=back*ratio+3*loss(in.primary,gas/8,back*ratio/(287*hot));out.air_flow[j]=flow;
  }
 }
 std::memcpy(q,&out,sizeof out);return 0;
}
extern "C" int engine_motor(const double* p,double* q){
 MotorIn in;if(!finite(p,sizeof in/sizeof(double)))return -1;
 std::memcpy(&in,p,sizeof in);MotorOut out{};
 const double swept=8*.25*pi*in.bore[0]*in.bore[0]*in.stroke[0],held=swept*in.inlet_pressure[0]/(287*in.inlet_temperature[0]);
 RubbingInput r{0,in.bore[0]*1e3,in.stroke[0]*1e3,8,in.main[0]*1e3,in.main[1]*1e3,5,1,0,in.lift[0]*1e3,32,10,std::max(5.,in.compression[0]),in.inlet_pressure[0]/in.outside[0]};
 const double knots[]={1000,5000,9000},usual[]={756,749,732};       // N on the cams of one cylinder: the springs that the measured engines are taken to have (estimate)
 double sums[5]{},side[3]{},spring[3];for(int k=0;k<3;k++)spring[k]=in.springs[k]/usual[k];
 // The spark jumps at about two fifths of the final compression. From cycle to cycle the voltage it needs scatters by 8 % (estimate).
 // A gap below half a millimetre gives its first flame too little room: it loses a tenth of the cycles for each tenth of a millimetre (estimate).
 const double dense=.4*in.compression[0]*in.inlet_pressure[0]/101325*293/in.inlet_temperature[0];
 for(int n=0;n<8;n++){const double need=spark_voltage(in.plug_gap[n],dense);
  out.fires[n]=.5*std::erfc((need-in.coil[n])/(.08*std::max(1.,need)*std::sqrt(2.)))*clip(1-std::max(0.,5e-4-in.plug_gap[n])/1e-3,0.,1.);}
 const double rich=mixture_work(in.mixture[0]);
 for(int j=0;j<16;j++){
  double work=0,fresh=0,cooled=0;
  for(int n=0;n<8;n++){work+=in.sound[n]*out.fires[n]*in.work[16*n+j];fresh+=in.fresh[16*n+j];
   if(in.sound[n]>0)cooled+=in.wall[16*n+j]+port_heat(1.07*in.fresh[16*n+j]*in.rpm[j]/120,1/3.,in.port[0],in.port[1],1150,480)*120/in.rpm[j];}
  const FuelData fuel=gasoline_fuel();out.cooled[j]=fresh>0?cooled/(fresh/fuel.stoich_air_fuel*fuel.heating_value):0;
  out.fill[j]=fresh/held;r.rpm=in.rpm[j];const auto rub=rubbing(r);const double x=r.rpm;
  out.drag[j]=(rub.shaft+rub.pistons+rub.valves*sample(knots,spring,3,x)+rub.auxiliaries)*swept/(4*pi)+std::max(0.,sample(in.bearing_rpm,in.bearing_torque,5,x))
   +.1*.0375*1e8*std::max(0.,3e-5-in.end_play[0])          // washers without play are pressed on by block and crank, 1e8 N/m (estimate), and rub at .1 on 37 mm
   +in.extra[0]+in.extra[1]*x;
  out.torque[j]=work>0?std::max(0.,work*rich/(4*pi)-out.drag[j]):0;
  const double u=x/5000;double power=1;for(double& s:sums){s+=power;power*=u;}
  for(int k=0;k<3;k++)side[k]+=out.drag[j]*std::pow(u,k);
 }
 // The best parabola through the drag, which the car uses at every speed.
 double m[3][4];for(int i=0;i<3;i++){for(int k=0;k<3;k++)m[i][k]=sums[i+k];m[i][3]=side[i];}
 for(int i=0;i<3;i++)for(int k=i+1;k<3;k++){const double f=m[k][i]/m[i][i];for(int l=i;l<4;l++)m[k][l]-=f*m[i][l];}
 for(int i=2;i>=0;i--){double x=m[i][3];for(int k=i+1;k<3;k++)x-=m[i][k]*out.friction[k];out.friction[i]=x/m[i][i];}
 out.friction[1]/=5000;out.friction[2]/=2.5e7;
 std::memcpy(q,&out,sizeof out);return 0;
}
#pragma GCC visibility pop
