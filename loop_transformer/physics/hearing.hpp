#pragma once
#include <algorithm>
#include <cmath>
// What an ear hears of blows in a loud cabin. SI units; levels in dB over 20 uPa. The laws are those of room acoustics; the constants are estimates.
namespace phys {
inline double decibel(double ratio){return 10*std::log10(std::max(1e-30,ratio));}
// A blow of `energy` J that is struck `far` m away. One part in 10,000 of the energy of a metal blow leaves as sound (1e-5 to 1e-3 in measured machines), and the
// ear sums it up over 50 ms. In a room that swallows like `soak` m2 of open window the field is 4 P / soak; the metal between takes 3 dB for each metre.
constexpr double EAR_SUMS=.05;      // s; blows that follow each other faster than this are one noise
inline double blow_level(double energy,double far,double soak=1.5){return decibel(1e-4*std::max(0.,energy)/EAR_SUMS/1e-12*4/soak)-3*far;}
// What it has to beat: rubber on the ground, which grows with the third power of the speed, wind with the fifth and a half, and an engine that turns
// `rate` times a second under the share `load` of its full gas. 100 dB at 133 turns a second and full gas, 77 dB of rolling and 68 dB of wind at 100 km/h: a stripped cabin.
inline double cabin_noise(double speed,double rate,double load){
 const double v=std::max(.1,speed)/27.8;
 return decibel(std::pow(10,7.7)*v*v*v+std::pow(10,6.8)*std::pow(v,5.5)+(rate>0?std::pow(10,10-1.2*(1-std::clamp(load,0.,1.)))*std::pow(rate/133,2.5):0.)+1e4);}
// How far a blow stands out, dB: below 0 nobody notices it. Clatter lies at 1 to 4 kHz, where such noise has about 8 dB less than in all.
inline double stands_out(double level,double noise){return level-noise+8;}
} // namespace phys
