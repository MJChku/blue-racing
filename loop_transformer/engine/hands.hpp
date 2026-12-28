#pragma once
// A person in the car: arms on the steering wheel, feet on the pedals (hands.cpp), and what reaches them of the car (feel.cpp).
struct Hands {
 bool on=false,all=false;            // all: the last push was a whole one, as from a key
 double push=0,foot[2]{};            // wanted: -1 to 1 of what the arms can do, to the right; throttle and brake, 0 to 1
 double effort=0,pedal[2]{};         // what the muscles do of it so far
 double angle=0,speed=0,pull=0;      // of the steering wheel, rad and rad/s, and N m that the column puts on it, right positive
 double firm=0;                      // 2: `push` is the angle, rad, to which the hands take the wheel; 1: they stay on the wheel and turn it as far as the front tyres hold; 0: `push` is a bare force, and the wheel is free without one
 double aim=0,along=0,pace=0,skid=0,slow=0;         // where firm hands want the wheel, rad, and how fast that moves; how fast they turn it, rad/s; how much of the front footprints they feel sliding sideways, -1 to 1, now and a moment ago
};
// Shaking between two cut-off frequencies: mean square, and that of its rate of change, which gives its usual frequency.
struct Shake {
 double low=0,smooth=0,square=0,change=0;
 void add(double x,double from,double to,double h){
  low+=(x-low)*std::min(1.,2*pi*from*h);const double before=smooth;smooth+=(x-low-smooth)*std::min(1.,2*pi*to*h);
  square+=smooth*smooth*h;change+=(smooth-before)*(smooth-before)/h;}
 double level(double time)const{return time>0?std::sqrt(square/time):0;}
 double rate()const{return square>1e-12?std::sqrt(change/square)/(2*pi):0;}
};
struct Feel {bool on=false,seen=false;double time=0,slip[nj]{};V last{};Shake seat[3],rim;};
