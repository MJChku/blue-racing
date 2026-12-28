// How loud the blows of loose things are for the person in the car, over the noise of that very moment. The laws are in physics/hearing.hpp.
#include "../physics/hearing.hpp"
#include "../physics/motion.hpp"
// rows: where it strikes (left, up, ahead, m from the middle of the car), W, blows a second, kg, as car_feel() and car_held() give them. ear: the same three. out: dB by which each stands out.
extern "C" __attribute__((visibility("default"))) int ear_blows(const double* rows,int n,const double ear[3],double speed,double rate,double load,double* out){
 if(!rows || !ear || !out || n<0)return -1;
 const double noise=phys::cabin_noise(speed,rate,load);
 for(int i=0;i<n;i++,rows+=6)out[i]=phys::stands_out(phys::blow_level(rows[3]*std::max(phys::EAR_SUMS,1/std::max(.5,rows[4])),std::hypot(rows[0]-ear[0],rows[1]-ear[1],rows[2]-ear[2])),noise);
 return 0;
}
