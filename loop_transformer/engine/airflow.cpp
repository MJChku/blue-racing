// The air around the car for the smoke in the wind tunnel, on the grid of physics/lattice.hpp. No force of the car is taken from here.
#include "../physics/lattice.hpp"
#include "internal.hpp"
#include <memory>
#include <stdexcept>
#include <thread>
using namespace phys;
namespace {
constexpr double SPEED=.11,THIN=.0025,THICK=.01; // of the stream in cells per step, and the viscosity: as thin as the grid bears, and for a shape that needs more
// Half the resolution: a cell is solid when at least two of its eight are, so thin plates stay.
std::vector<std::uint8_t> halve(const std::uint8_t* a,int x,int y,int z){
 const int X=x/2,Y=y/2,Z=z/2;std::vector<std::uint8_t> b(std::size_t(X)*Y*Z);
 for(int j=0;j<Y;j++)for(int i=0;i<X;i++)for(int k=0;k<Z;k++){int n=0,top=0;
  for(int c=0;c<8;c++)if(const int v=a[(std::size_t(2*j+(c>>1&1))*x+2*i+(c&1))*z+2*k+(c>>2&1)]){n++;top=std::max(top,v);}
  if(n>1)b[(std::size_t(j)*X+i)*Z+k]=std::uint8_t(top);}
 return b;
}
std::unique_ptr<Lattice> tunnel(int x,int y,int z,const std::uint8_t* solid,double yaw,const double* wheel,int wheels,double scale,double viscosity){
 LatticeSetup s;s.nx=x;s.ny=y;s.nz=z;s.viscosity=viscosity*scale;s.smagorinsky=.15;s.ground=true;
 s.stream=V{-std::sin(yaw),0,-std::cos(yaw)}*SPEED;s.belt={0,0,s.stream.z};      // the belt runs along the car, the rest is side wind
 std::vector<Lattice::Wall> walls(1+wheels);
 for(int k=0;k<wheels;k++)walls[k+1]={{},V{wheel[4*k],wheel[4*k+1],wheel[4*k+2]}*scale,{-s.stream.z/(wheel[4*k+3]*scale),0,0}};
 return std::make_unique<Lattice>(s,solid,walls);
}
}
extern "C" int air_flow(const int size[3],const unsigned char* solid,double yaw,const double* wheel,int wheels,const int steps[3],int threads,float* out,double* force){
 if(!size || !solid || !out || !force || !steps || wheels<0 || wheels>16 || (wheels && !wheel) || !(std::abs(yaw)<1))return -1;
 for(int k=0;k<3;k++)if(size[k]<16 || size[k]>512 || size[k]%2 || steps[k]<0)return -1;
 for(int k=0;k<4*wheels;k++)if(!std::isfinite(wheel[k]) || (k%4==3 && wheel[k]<1))return -1;
 const int x=size[0],y=size[1],z=size[2];const std::size_t n=std::size_t(x)*y*z;
 for(std::size_t i=0;i<n;i++)if(solid[i]>wheels+1)return -1;
 if(threads<1)threads=std::max(1,std::min(8,int(std::thread::hardware_concurrency())));
 try{
  // The coarse grid carries the first gusts away, the fine one starts from what it leaves.
  std::unique_ptr<Lattice> fine;
  for(double viscosity:{THIN,THICK}){fine=tunnel(x,y,z,solid,yaw,wheel,wheels,1,viscosity);
  if(steps[0]){const auto half=halve(solid,x,y,z);auto rough=tunnel(x/2,y/2,z/2,half.data(),yaw,wheel,wheels,.5,viscosity);rough->run(steps[0],threads);if(rough->sound())fine->seed(*rough);}
  fine->run(steps[1],threads);fine->run(steps[2],threads,true);if(fine->sound())break;}
  if(!fine->sound())return 0;
  // Still pressure: the mean over a plane well ahead of the car.
  double still=0;int count=0;for(int j=y/4;j<y-8;j++)for(int i=8;i<x-8;i++){still+=fine->mean(i,j,z-9).density;count++;}
  still/=count;const double q=.5*SPEED*SPEED;std::vector<std::uint8_t> known(n);
  for(int j=0;j<y;j++)for(int i=0;i<x;i++)for(int k=0;k<z;k++){const std::size_t c=(std::size_t(j)*x+i)*z+k;
   if(solid[c]){for(int a=0;a<5;a++)out[a*n+c]=0;continue;}
   const auto m=fine->mean(i,j,k);known[c]=1;out[c]=float(m.velocity.x/SPEED);out[n+c]=float(m.velocity.y/SPEED);out[2*n+c]=float(m.velocity.z/SPEED);
   out[3*n+c]=float((m.density-still)/3/q);out[4*n+c]=float(m.swing/SPEED);}
  // The skin lies between an air cell and a solid one. Carry the pressure two cells into the solid, so that a point on the skin finds it.
  for(int pass=0;pass<2;pass++){auto was=known;
   for(int j=0;j<y;j++)for(int i=0;i<x;i++)for(int k=0;k<z;k++){const std::size_t c=(std::size_t(j)*x+i)*z+k;if(was[c])continue;double sum=0;int m=0;
    auto look=[&](bool in,std::size_t at){if(in && was[at]){sum+=out[3*n+at];m++;}};
    look(i>0,c-z);look(i<x-1,c+z);look(j>0,c-std::size_t(x)*z);look(j<y-1,c+std::size_t(x)*z);look(k>0,c-1);look(k<z-1,c+1);
    if(m){out[3*n+c]=float(sum/m);known[c]=1;}}}
  for(int b=0;b<=wheels;b++)put(force+3*b,fine->mean_force(b+1)/q);
 }catch(const std::exception&){return -1;}
 return 1;
}
