#pragma once
#include "motion.hpp"
#include <cstdint>
#include <vector>
// Air on a grid: the lattice Boltzmann method. Each cell holds how much gas moves to each of its 18 neighbours and how much stays. A step
// moves these amounts one cell on and lets them relax towards the local Maxwell distribution, which is the Navier-Stokes equations for slow
// flow. Lattice units throughout: cell 1, step 1, density 1, speed of sound 1/sqrt(3).
namespace phys {
struct LatticeSetup {
 int nx=0,ny=0,nz=0;          // cells with air, z is the direction that is swept fastest
 double viscosity=.01,smagorinsky=0; // kinematic, and the constant of the subgrid model (0: none)
 V stream{};                  // velocity of the air that comes in, also the state at the start
 V push{};                    // body force per mass
 bool around[3]{};            // this axis closes on itself; otherwise the stream enters and leaves there
 bool ground=false;V belt{};  // a wall below y=0 that moves
};
class Lattice {
public:
 // solid: nx*ny*nz bytes, index (y*nx+x)*nz+z. 0 is air, n is a body with the motion walls[n-1].
 struct Wall {V velocity{},centre{},spin{};};      // the surface at p moves with velocity + spin x (p - centre)
 Lattice(const LatticeSetup&,const std::uint8_t* solid,const std::vector<Wall>& walls={});
 // Start from a given velocity field, a function of x, y, z in cells.
 template<class F> void start(F velocity){
  for(int y=1;y<=s.ny;y++)for(int x=1;x<=s.nx;x++)for(int z=1;z<=s.nz;z++){const std::size_t n=at(x,y,z);if(!kind[n])equal(n,1,velocity(x-.5,y-.5,z-.5));}
  settle();
 }
 // Start from the flow of a coarser or finer grid over the same space.
 void seed(const Lattice&);
 // Goes on for so many steps on so many threads. With `reading` the mean flow is taken over them.
 void run(int steps,int threads,bool reading=false);
 V velocity(int x,int y,int z)const;double density(int x,int y,int z)const;
 // Means since the last forget(): velocity, density, and the root mean square of what the velocity swings about its mean.
 struct Mean {V velocity{};double density=1,swing=0;};
 Mean mean(int x,int y,int z)const;void forget();
 V force(int body)const{return forces[body];}      // on the walls of one body over the last step (1..), 0 is the ground
 V mean_force(int body)const{return taken?force_sum[body]/taken:V{};}
 double mass()const;double fastest()const;bool sound()const;    // sound: no cell has blown up
 int cells()const{return s.nx*s.ny*s.nz;}
 const LatticeSetup s;
private:
 struct Link {std::uint32_t air,wall;std::uint8_t way,body;float added;};  // way: from the air cell into the wall; added: what a moving wall adds
 int X,Y,Z;std::size_t N;std::vector<std::uint8_t> kind;std::vector<float> now,next,rho,ux,uy,uz,sum,calm;std::vector<Link> links;
 std::vector<V> forces,force_sum;int taken=0,samples=0;
 std::size_t at(int x,int y,int z)const{return (std::size_t(y)*X+x)*Z+z;}
 void sweep(int from,int to,bool store);void edges();void bounce(int part,int parts,V* f);void equal(std::size_t cell,float density,V u);void settle();int depth(int x,int y)const;
};
}
