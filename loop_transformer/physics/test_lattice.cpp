// The air grid against flows with a known answer. Prints one line per flow and fails when a number leaves its band.
#include "lattice.hpp"
#include <chrono>
#include <iostream>
#include <string>
using namespace phys;
static int bad=0;static double sq(double x){return x*x;}
static void near(double got,double want,double room,const std::string& what){
 const bool ok=std::abs(got-want)<=room;std::cout<<(ok?"ok    ":"WRONG ")<<what<<": "<<got<<", known "<<want<<" +- "<<room<<std::endl;bad+=!ok;}
static int crew=4;
static void channel(){
 // Poiseuille: a body force between two plates gives u = g/(2 nu) y (H-y). One plate is the ground, the other a body.
 const int H=20;LatticeSetup s;s.nx=4;s.ny=H+1;s.nz=4;s.viscosity=.05;s.around[0]=s.around[2]=true;s.ground=true;s.push={0,0,1e-5};
 std::vector<std::uint8_t> solid(s.nx*s.ny*s.nz,0);for(int x=0;x<4;x++)for(int z=0;z<4;z++)solid[(H*4+x)*4+z]=1;
 Lattice a(s,solid.data(),{{}});a.run(30000,2);
 double off=0;const double peak=1e-5*H*H/(8*.05);
 for(int y=0;y<H;y++){const double h=y+.5;off=std::max(off,std::abs(a.velocity(1,y,1).z-1e-5/(2*.05)*h*(H-h)));}
 near(off/peak,0,.01,"Poiseuille profile, largest error over the peak speed");
 near((a.force(0).z+a.force(1).z)/(1e-5*16*H),1,.01,"Poiseuille, wall friction over the push");
 // Couette: the ground moves, the lid rests, the speed falls in a straight line.
 s.push={};s.belt={0,0,.05};Lattice b(s,solid.data(),{{}});b.run(30000,2);off=0;
 for(int y=0;y<H;y++)off=std::max(off,std::abs(b.velocity(1,y,1).z-.05*(1-(y+.5)/H)));
 near(off/.05,0,.005,"Couette profile over a moving belt, largest error");
 near(b.force(0).z/(-.05*.05/H*16),1,.01,"Couette, drag on the belt over nu U/H");
}
static void vortices(){
 // Taylor-Green in a closed box: the speed falls as exp(-2 nu k^2 t). Mass has nowhere to go.
 const int L=32;LatticeSetup s;s.nx=4;s.ny=s.nz=L;s.viscosity=.02;for(bool& x:s.around)x=true;
 Lattice a(s,nullptr);
 a.start([&](double,double y,double z){const double k=2*pi/L;return V{0,.03*std::sin(k*y)*std::cos(k*z),-.03*std::cos(k*y)*std::sin(k*z)};});
 const double before=a.mass(),v0=a.velocity(1,L/4,0).y;a.run(1000,crew);const double k=2*pi/L;
 near(std::log(v0/a.velocity(1,L/4,0).y)/(2*.02*k*k*1000),1,.02,"Taylor-Green decay over 2 nu k^2 t");
 near(a.mass()/before-1,0,1e-6,"mass in a closed box, relative change");
}
static Lattice sphere(double D,double Re,double wide,double lateral,int steps,double* cd){
 const double U=.08;LatticeSetup s;s.nx=s.ny=int(D*wide)|1;s.nz=int(D*lateral);s.viscosity=U*D/Re;s.stream={0,0,U};
 std::vector<std::uint8_t> solid(std::size_t(s.nx)*s.ny*s.nz,0);const V c{s.nx/2.,s.ny/2.,std::floor(D*wide*.5)+.5};
 for(int y=0;y<s.ny;y++)for(int x=0;x<s.nx;x++)for(int z=0;z<s.nz;z++)if(norm(V{x+.5,y+.5,z+.5}-c)<D/2)solid[(std::size_t(y)*s.nx+x)*s.nz+z]=1;
 Lattice a(s,solid.data(),{{}});a.run(steps,crew);a.run(200,crew,true);
 *cd=a.mean_force(1).z/(.5*U*U*pi/4*D*D);return a;
}
static double size=0;
static void ball(){
 // Clift, Grace and Weber: Cd = 24/Re (1 + .1935 Re^.6305), 1.09 at Re 100. The stream is held four diameters away on each side.
 double cd;const double D=size?size:8;const Lattice a=sphere(D,100,8,12,int(300*D),&cd);near(cd,1.09,.1,"sphere at Re 100, drag coefficient");
 double off=0,most=0;for(int y=0;y<a.s.ny;y++)for(int x=0;x<a.s.nx/2;x++)for(int z=0;z<a.s.nz;z++){
  const V p=a.velocity(x,y,z),q=a.velocity(a.s.nx-1-x,y,z);off=std::max({off,std::abs(p.x+q.x),std::abs(p.z-q.z)});most=std::max(most,std::abs(p.x));}
 near(off/.08,0,1e-3,"left and right of the sphere, largest difference over the stream");
 near(norm(V{a.force(1).x,a.force(1).y,0})/std::abs(a.force(1).z),0,1e-3,"side force over drag of the sphere");
 near(a.fastest()/.08,1.1,.25,"fastest air beside the sphere over the stream");
}
static void beam(){
 // Square cylinder at Re 100: Cd 1.44 to 1.55 and St .141 to .150 in free air (Okajima 1982, Sohankar et al. 1998, Sharma and Eswaran 2004).
 const int D=size?int(size):12;const double U=.08;LatticeSetup s;s.nx=1;s.ny=D*20;s.nz=D*24;s.viscosity=U*D/100;s.stream={0,0,U};s.around[0]=true;
 std::vector<std::uint8_t> solid(std::size_t(s.nx)*s.ny*s.nz,0);
 for(int y=s.ny/2-D/2+1;y<s.ny/2+D/2+1;y++)for(int z=D*8;z<D*9;z++)solid[std::size_t(y)*s.nz+z]=1;
 Lattice a(s,solid.data(),{{}});a.start([&](double,double y,double z){return V{0,.02*std::exp(-(sq(y-s.ny/2.)+sq(z-D*10.))/sq(D)),U};});
 a.run(350*D,crew);std::vector<double> lift;double drag=0;const int n=30*D;
 for(int k=0;k<n;k++){a.run(10,crew);lift.push_back(a.force(1).y);drag+=a.force(1).z/n;}
 int turns=0,first=-1,last=-1;for(int k=1;k<n;k++)if(lift[k-1]<0 && lift[k]>=0){if(first<0)first=k;else turns++;last=k;}
 near(drag/(.5*U*U*D),1.5,.12,"square cylinder at Re 100, drag coefficient");
 near(turns?turns/((last-first)*10.)*D/U:0,.146,.01,"square cylinder at Re 100, Strouhal number");
}
static void crews(){
 // The number of threads changes nothing, not even the last bit; a wall that turns drives the air round.
 LatticeSetup s;s.nx=17;s.ny=19;s.nz=23;s.viscosity=.002;s.smagorinsky=.12;s.stream={.02,0,.08};s.ground=true;s.belt=s.stream;
 std::vector<std::uint8_t> solid(17*19*23,0);for(int y=2;y<9;y++)for(int x=6;x<11;x++)for(int z=6;z<13;z++)solid[(y*17+x)*23+z]=1;
 const std::vector<Lattice::Wall> walls{{{},{8.5,5.5,9.5},{.01,0,0}}};Lattice a(s,solid.data(),walls),b(s,solid.data(),walls);a.run(500,1);b.run(500,5);bool same=true;
 for(int y=0;y<19;y++)for(int x=0;x<17;x++)for(int z=0;z<23;z++)same&=norm(a.velocity(x,y,z)-b.velocity(x,y,z))==0;
 near(!same,0,0,"one thread and five differ");near(!a.sound(),0,0,"blown up");
 // An empty tunnel at an angle over a belt that moves with the air stays as it is.
 Lattice c(s,nullptr);c.run(500,3);double off=0;for(int y=0;y<19;y++)for(int x=0;x<17;x++)for(int z=0;z<23;z++)off=std::max(off,norm(c.velocity(x,y,z)-s.stream));
 near(off/.08,0,1e-4,"empty tunnel, largest change of the stream");
}
int main(int argc,char** argv){
 const std::string only=argc>1?argv[1]:"";if(argc>2)crew=std::stoi(argv[2]);if(argc>3)size=std::stod(argv[3]);
 auto go=[&](const char* name,void(*f)()){if(!only.empty() && only!=name)return;auto t=std::chrono::steady_clock::now();f();std::cout<<name<<" took "<<std::chrono::duration<double>(std::chrono::steady_clock::now()-t).count()<<" s"<<std::endl;};
 go("channel",channel);go("vortices",vortices);go("ball",ball);go("beam",beam);go("crews",crews);
 if(!bad)std::cout<<"air grid passed\n";
 return bad>0;
}
