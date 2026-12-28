#pragma once
// The car on the bench for other C++ of the garage: its screws and parts where the drive has them too. There is no second copy and no second law.
// `car` stands in world `w`; numbers of screws and parts are those of the catalogue. One thread at a time may touch a world. No call lets time pass.
#include "../physics/fastening.hpp"
struct World;
namespace bench __attribute__((visibility("default"))) {
int screws(const World* w,int car);                                    // how many there are; 0 without a car
// To read: turns, clamp, good, cross, mark (it grows with each change). Valid until the car is given other parts (car_hold) or leaves the world.
const phys::Screw* screw(const World* w,int car,int k);
// Pulls at a screw with `moment` N m, on (above 0) or back, over at most `most` turns. `lift`: m that the part stands off its seat. `resists` of
// fastening.hpp says beforehand what it takes. The screws beside it on a soft gasket give way in the same call.
phys::Pull turn(World* w,int car,int k,double moment,double most,double lift=0);
// The thread bites by `turns` of a turn while the screw leans by `lean` rad against its hole. False if it is broken, gone or in already.
bool bite(World* w,int car,int k,double turns,double lean);
// What is put on it: friction of thread and head over that of a screw as delivered, and the share of its lock. Below 0: as it is.
bool treat(World* w,int car,int k,double rub,double locked);
bool fresh(World* w,int car,int k);                                    // a new one out of the bag, not in yet
bool there(const World* w,int car,int part);
bool take(World* w,int car,int part);                                  // a part goes into the hands; false while a screw of it is still in its thread
bool put(World* w,int car,int part);                                   // it sits in its place again, no screw in it yet
}
