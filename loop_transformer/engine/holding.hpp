#pragma once
#include "../physics/holding.hpp"
// The parts and screws of one car, on the laws of physics/holding.hpp. Everything about a certain part is data from the catalogue (hold_*.def).
struct HoldRow {
#define X(name,count) double name;
#include "hold_row.def"
#undef X
};
struct HoldSeat {
#define X(name,count) double name;
#include "hold_seat.def"
#undef X
};
struct HoldKnob {
#define X(name,count) double name;
#include "hold_knob.def"
#undef X
 double turned;
};
struct HoldMachine {
#define X(name,count) double name;
#include "hold_machine.def"
#undef X
};
struct SignalIndex {
#define X(name,count) double name[count];
#include "hold_signal.def"
#undef X
};
constexpr int signal_count=sizeof(SignalIndex)/sizeof(double);
#define X(name,count) constexpr int S_##name=offsetof(SignalIndex,name)/sizeof(double);
#include "hold_signal.def"
#undef X
// State of a joint from its rows: stiffness factor, play m, loads at which it bends and parts N, clamp and friction limit N. `each`: stiff, play, bend, strength, clamp and open of every row.
struct JointState {double stiff=0,play=0,bend=0,strength=0,clamp=0,hold=0,room=0,tears=1e30;};      // room: how far the faces may slide in their holes against friction
struct Grip {int part=-1;V force{},moment{},at{};};      // what a hand does to a part, in the axes of the car: a force at the place `at` of the part as built, and a moment
struct ScrewRow {std::vector<int> screws;HoldRow data;};
struct Holdings {
 phys::Holding h;std::vector<ScrewRow> rows;std::vector<HoldSeat> seats;std::vector<HoldKnob> knobs;HoldMachine machine;std::vector<std::vector<int>> rows_of;int lid[2]={-1,-1};      // the push on the lid of each bank

 std::vector<double> want;                       // clamp of each screw when correctly tightened, N
 std::array<std::vector<int>,16> panel;          // pieces of each of the 16 surfaces that the car reports
 std::vector<int> touched;                       // pieces with a push that comes from a contact
 struct Lent {bool on=false;double mass=0;M inverse_{};V v{},w{},L{};V dv{},dw{};};Lent lent[2];      // of the shell and the engine, see Car::shed()
 V before_v[6]{},before_w[6]{},after_v[6]{},after_w[6]{};bool started=false;double wait=0,fresh=0,owed=0,shaken=0;V blow[2]{},air{};      // before, after: the push of the loose parts in the last step; owed: s that the parts are behind the shell, shaken: m/s2 of shell or engine in the last hundredth of a second, blow: N s on each door in that time
 std::size_t given=0;      // pushes that came with the parts; behind them stand those of the air, see air_pushes()
 std::vector<JointState> last;
 std::array<Grip,4> grips{};bool regrip=false,asleep=false;double calm=0;std::vector<std::pair<V,Q>> still;      // the car on the bench, see bench.cpp
 bool any()const{return !h.pieces.empty();}
};
JointState row_state(const ScrewRow&,const std::vector<phys::Screw>&,const std::vector<double>& want,bool& open);
JointState join(const JointState*,const bool* open,const ScrewRow* const*,int n,const HoldSeat&);
