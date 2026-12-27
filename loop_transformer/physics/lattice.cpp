#include "lattice.hpp"
#include <atomic>
#include <functional>
#include <limits>
#include <stdexcept>
#include <thread>
#if defined(__clang__)
#define LATTICE_LANES _Pragma("clang loop vectorize(assume_safety)")
#else
#define LATTICE_LANES _Pragma("GCC ivdep")
#endif
namespace phys {
namespace {
constexpr int WAYS=19,SPONGE=8;
// Way k+1 is opposite to way k for odd k.
constexpr int cx[WAYS]={0, 1,-1,0,0,0,0, 1,-1,1,-1, 1,-1,1,-1, 0,0,0,0},cy[WAYS]={0, 0,0,1,-1,0,0, 1,-1,-1,1, 0,0,0,0, 1,-1,1,-1},cz[WAYS]={0, 0,0,0,0,1,-1, 0,0,0,0, 1,-1,-1,1, 1,-1,-1,1};
constexpr float share[WAYS]={1/3.f, 1/18.f,1/18.f,1/18.f,1/18.f,1/18.f,1/18.f, 1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f,1/36.f};
constexpr int back(int k){return k?((k&1)?k+1:k-1):0;}
struct Gate { // threads meet here
 const int all;std::atomic<int> here{0};std::atomic<unsigned> round{0};
 explicit Gate(int n):all(n){}
 void meet(){
  if(all==1)return;
  const unsigned r=round.load(std::memory_order_acquire);
  if(here.fetch_add(1,std::memory_order_acq_rel)==all-1){here.store(0,std::memory_order_relaxed);round.store(r+1,std::memory_order_release);return;}
  for(int spin=0;round.load(std::memory_order_acquire)==r;spin++)if(spin>200)std::this_thread::yield();
 }
};
}
// The arrays hold f - weight, which keeps the small differences that drive the flow in single precision.
Lattice::Lattice(const LatticeSetup& setup,const std::uint8_t* solid,const std::vector<Wall>& walls):s(setup),X(s.nx+2),Y(s.ny+2),Z(s.nz+2){
 if(s.nx<1 || s.ny<1 || s.nz<1 || !(s.viscosity>0) || double(X)*Y*Z>4e7)throw std::invalid_argument("lattice size or viscosity");
 N=std::size_t(X)*Y*Z;kind.assign(N,0);now.assign(N*WAYS,0);next.assign(N*WAYS,0);rho.assign(N,1);ux.assign(N,0);uy.assign(N,0);uz.assign(N,0);
 forces.assign(walls.size()+1,V{});force_sum=forces;
 for(int y=0;y<s.ny;y++)for(int x=0;x<s.nx;x++)for(int z=0;z<s.nz;z++){
  const int k=solid?solid[(std::size_t(y)*s.nx+x)*s.nz+z]:0;if(k>int(walls.size()))throw std::invalid_argument("lattice body without a wall");
  kind[at(x+1,y+1,z+1)]=std::uint8_t(k);}
 if(s.ground)for(int x=0;x<X;x++)for(int z=0;z<Z;z++)kind[at(x,0,z)]=255;
 const int size[3]={s.nx,s.ny,s.nz};
 for(int y=0;y<Y;y++)for(int x=0;x<X;x++)for(int z=0;z<Z;z++){
  // The rim of a closed axis repeats the other side.
  const std::size_t n=at(x,y,z);int p[3]={x,y,z};bool rim=false;
  for(int a=0;a<3;a++)if(s.around[a] && (p[a]==0 || p[a]==size[a]+1)){rim=true;p[a]=p[a]?1:size[a];}
  if(rim && kind[n]!=255)kind[n]=kind[at(p[0],p[1],p[2])];
 }
 for(int y=1;y<=s.ny;y++)for(int x=1;x<=s.nx;x++)for(int z=1;z<=s.nz;z++){
  const std::size_t n=at(x,y,z);if(kind[n])continue;
  for(int k=1;k<WAYS;k++){const std::size_t m=at(x+cx[k],y+cy[k],z+cz[k]);const int b=kind[m];if(!b)continue;
   V u=s.belt;
   if(b!=255){const Wall& w=walls[b-1];const V p{x-.5+.5*cx[k],y-.5+.5*cy[k],z-.5+.5*cz[k]};u=w.velocity+cross(w.spin,p-w.centre);}
   links.push_back({std::uint32_t(n),std::uint32_t(m),std::uint8_t(k),std::uint8_t(b==255?0:b),float(6*share[k]*(cx[k]*u.x+cy[k]*u.y+cz[k]*u.z))});}
 }
 // Thicker air next to an open rim takes up what the rim would throw back.
 calm.resize(std::size_t(SPONGE+1)*Z);
 for(int d=0;d<=SPONGE;d++)for(int z=0;z<Z;z++){
  const int deep=s.around[2]?d:std::min(d,std::clamp(std::min(z,s.nz+1-z)-1,0,SPONGE));
  calm[std::size_t(d)*Z+z]=float(3*std::max(s.viscosity,.03*(1-double(deep)/SPONGE))+.5);}
 for(std::size_t n=0;n<N;n++)equal(n,1,kind[n]?V{}:s.stream);
 settle();
}
// The rim and the walls must be ready for the first step.
void Lattice::settle(){edges();std::vector<V> f(forces.size());bounce(0,1,f.data());now=next;forget();}
void Lattice::equal(std::size_t n,float r,V u){
 const float a=float(u.x),b=float(u.y),c=float(u.z),uu=1.5f*(a*a+b*b+c*c);
 for(int k=0;k<WAYS;k++){const float e=3*(cx[k]*a+cy[k]*b+cz[k]*c);next[k*N+n]=share[k]*((r-1)+r*(e+.5f*e*e-uu));}
 rho[n]=r;ux[n]=a;uy[n]=b;uz[n]=c;
}
// How far a row lies from the next open rim across the stream, in cells, at most SPONGE.
int Lattice::depth(int x,int y)const{
 int d=SPONGE;if(!s.around[0])d=std::min(d,std::min(x-1,s.nx-x));if(!s.around[1])d=std::min(d,s.ground?s.ny-y:std::min(y-1,s.ny-y));return d;
}
void Lattice::seed(const Lattice& o){
 for(int y=1;y<=s.ny;y++)for(int x=1;x<=s.nx;x++)for(int z=1;z<=s.nz;z++){
  const std::size_t n=at(x,y,z);if(kind[n])continue;
  double p[3]={(x-.5)*o.s.nx/s.nx+.5,(y-.5)*o.s.ny/s.ny+.5,(z-.5)*o.s.nz/s.nz+.5};int q[3];const int top[3]={o.s.nx,o.s.ny,o.s.nz};
  for(int a=0;a<3;a++){p[a]=std::clamp(p[a],1.,double(top[a]));q[a]=std::min(top[a]-1,int(p[a]));if(q[a]<1)q[a]=1;p[a]-=q[a];}
  double all=0,r=0;V u{};
  for(int c=0;c<8;c++){const int e[3]={c&1,c>>1&1,c>>2&1};double w=1;for(int a=0;a<3;a++)w*=e[a]?p[a]:1-p[a];
   const std::size_t m=o.at(std::min(q[0]+e[0],top[0]),std::min(q[1]+e[1],top[1]),std::min(q[2]+e[2],top[2]));
   if(w>0 && !o.kind[m]){all+=w;r+=w*o.rho[m];u+=V{o.ux[m],o.uy[m],o.uz[m]}*w;}}
  if(all>1e-6)equal(n,float(r/all),u/all);else equal(n,1,{});
 }
 settle();
}
// Streaming and collision of whole layers. Two relaxation times (Ginzburg et al. 2008): the even half of the departure from equilibrium
// holds the viscosity, the odd half relaxes so that a wall stands half way between two cells whatever the viscosity (product 3/16).
// Regularised collisions were tried first; beside a moving belt they blow up at the low viscosity that is needed here.
// The subgrid model (Hou et al. 1996) adds viscosity where the stress is large.
void Lattice::sweep(int from,int to,bool store){
 const float eddy=float(18*std::sqrt(2.)*s.smagorinsky*s.smagorinsky),gx=float(s.push.x),gy=float(s.push.y),gz=float(s.push.z);
 for(int y=from;y<to;y++)for(int x=1;x<=s.nx;x++){
  const std::size_t row=at(x,y,0);const float* __restrict f[WAYS];float* __restrict g[WAYS];
  for(int k=0;k<WAYS;k++){f[k]=now.data()+k*N+row-(std::ptrdiff_t(cy[k])*X+cx[k])*Z-cz[k];g[k]=next.data()+k*N+row;}
  const std::uint8_t* __restrict wall=kind.data()+row;float *__restrict R=rho.data()+row,*__restrict A=ux.data()+row,*__restrict B=uy.data()+row,*__restrict C=uz.data()+row;
  const int nz=s.nz;const float* __restrict tau=calm.data()+std::size_t(depth(x,y))*Z;
  LATTICE_LANES
  for(int z=1;z<=nz;z++){
   // Halves of each pair of opposite ways: p the sum, m the difference.
   const float air=wall[z]?0.f:1.f,f0=f[0][z];
   const float p1=f[1][z]+f[2][z],m1=f[1][z]-f[2][z],p2=f[3][z]+f[4][z],m2=f[3][z]-f[4][z],p3=f[5][z]+f[6][z],m3=f[5][z]-f[6][z];
   const float p4=f[7][z]+f[8][z],m4=f[7][z]-f[8][z],p5=f[9][z]+f[10][z],m5=f[9][z]-f[10][z],p6=f[11][z]+f[12][z],m6=f[11][z]-f[12][z];
   const float p7=f[13][z]+f[14][z],m7=f[13][z]-f[14][z],p8=f[15][z]+f[16][z],m8=f[15][z]-f[16][z],p9=f[17][z]+f[18][z],m9=f[17][z]-f[18][z];
   const float d=air*(f0+p1+p2+p3+p4+p5+p6+p7+p8+p9),r=1+d,over=1/r;
   const float u=air*((m1+m4+m5+m6+m7)*over+.5f*gx),v=air*((m2+m4-m5+m8+m9)*over+.5f*gy),w=air*((m3+m6-m7+m8-m9)*over+.5f*gz);
   // Departure of the momentum flux from equilibrium. The weights that the arrays leave out amount to a third on each axis.
   const float third=d*(1/3.f),pxx=p1+p4+p5+p6+p7-third-r*u*u,pyy=p2+p4+p5+p8+p9-third-r*v*v,pzz=p3+p6+p7+p8+p9-third-r*w*w;
   const float pxy=p4-p5-r*u*v,pxz=p6-p7-r*u*w,pyz=p8-p9-r*v*w;
   const float size=std::sqrt(pxx*pxx+pyy*pyy+pzz*pzz+2*(pxy*pxy+pxz*pxz+pyz*pyz)),slow=.5f*(tau[z]+std::sqrt(tau[z]*tau[z]+eddy*size*over));
   const float even=1/slow,odd=1/(.5f+(3/16.f)/(slow-.5f)),rest=d-1.5f*r*(u*u+v*v+w*w),push=(1-.5f*odd)*3*r;
   #define PAIR(a,b,sum,difference,part,along,force) {const float e_=along,s_=.5f*(sum),h_=.5f*(difference),\
     S_=s_-even*(s_-part*(rest+4.5f*r*e_*e_)),H_=h_-odd*(h_-part*3*r*e_)+part*push*(force);g[a][z]=air*(S_+H_);g[b][z]=air*(S_-H_);}
   g[0][z]=air*(f0-even*(f0-(1/3.f)*rest));
   PAIR(1,2,p1,m1,(1/18.f),u,gx) PAIR(3,4,p2,m2,(1/18.f),v,gy) PAIR(5,6,p3,m3,(1/18.f),w,gz)
   PAIR(7,8,p4,m4,(1/36.f),u+v,gx+gy) PAIR(9,10,p5,m5,(1/36.f),u-v,gx-gy) PAIR(11,12,p6,m6,(1/36.f),u+w,gx+gz)
   PAIR(13,14,p7,m7,(1/36.f),u-w,gx-gz) PAIR(15,16,p8,m8,(1/36.f),v+w,gy+gz) PAIR(17,18,p9,m9,(1/36.f),v-w,gy-gz)
   #undef PAIR
   R[z]=r;A[z]=u;B[z]=v;C[z]=w;
  }
  if(store){float* __restrict S=sum.data()+row;const std::size_t n=N;
   LATTICE_LANES
   for(int z=1;z<=nz;z++){const float a=A[z],b=B[z],c=C[z];S[z]+=a;S[n+z]+=b;S[2*n+z]+=c;S[3*n+z]+=R[z]-1;S[4*n+z]+=a*a+b*b+c*c;}}
 }
}
// The rim. A closed axis repeats its other side. On an open one the stream comes in where it is strongest; everywhere else is still air of
// even pressure, as around the free jet of a tunnel without walls, so the flow can make room for the body.
void Lattice::edges(){
 const int size[3]={s.nx,s.ny,s.nz},whole[3]={X,Y,Z};const double flow[3]={s.stream.x,s.stream.y,s.stream.z};
 int out=-1;for(int a=0;a<3;a++)if(!s.around[a] && (out<0 || std::abs(flow[a])>std::abs(flow[out])))out=a;
 for(int a=0;a<3;a++){
  const int p=(a+1)%3,q=(a+2)%3,last=whole[p];
  for(int side=0;side<2;side++){
   if(a==1 && side==0 && s.ground)continue;
   int c[3];c[a]=side?size[a]+1:0;int near=side?size[a]:1,far=side?1:size[a];const bool enters=a==out && (side?flow[a]<0:flow[a]>0);
   for(c[p]=0;c[p]<last;c[p]++)for(c[q]=0;c[q]<whole[q];c[q]++){
    const std::size_t n=at(c[0],c[1],c[2]);if(kind[n]==255)continue;
    // Only what the next step takes from here has to be right, and that needs the cell inside, or the one across for a closed axis.
    int i[3]={std::clamp(c[0],1,s.nx),std::clamp(c[1],1,s.ny),std::clamp(c[2],1,s.nz)};i[a]=s.around[a]?far:near;
    for(int b=0;b<3;b++)if(b!=a && s.around[b] && (c[b]==0 || c[b]==size[b]+1))i[b]=c[b]?1:size[b];
    const std::size_t m=at(i[0],i[1],i[2]);
    if(s.around[a]){
     // A corner between a closed and an open axis belongs to the open one.
     bool open=false;for(int b=0;b<3;b++)open|=b!=a && !s.around[b] && (c[b]==0 || c[b]==size[b]+1) && !(b==1 && c[b]==0 && s.ground);
     if(!open)for(int k=0;k<WAYS;k++)next[k*N+n]=next[k*N+m];
    }else if(enters)equal(n,kind[m]?1.f:rho[m],s.stream);
    else equal(n,1,kind[m]?V{}:V{ux[m],uy[m],uz[m]}*.9+s.stream*.1);
   }
  }
 }
}
// The momentum is counted without the still pressure, which a closed skin would cancel anyway.
// Half-way bounce back: what runs into a wall comes back along the same way one step later, with what the moving wall adds.
void Lattice::bounce(int part,int parts,V* f){
 const std::size_t first=links.size()*part/parts,last=links.size()*(part+1)/parts;
 for(std::size_t i=first;i<last;i++){const Link& l=links[i];const int k=l.way;
  const float left=next[k*N+l.air],came=left-l.added*rho[l.air];next[back(k)*N+l.wall]=came;
  const double p=double(left)+came;V& t=f[l.body];t.x+=p*cx[k];t.y+=p*cy[k];t.z+=p*cz[k];}
}
void Lattice::run(int steps,int threads,bool reading){
 threads=std::clamp(threads,1,std::min(64,s.ny));Gate gate(threads);const std::size_t bodies=forces.size();
 std::vector<std::vector<V>> part(threads,std::vector<V>(bodies));if(reading && sum.empty())sum.assign(5*N,0);
 auto work=[&](int me){
  for(int n=0;n<steps;n++){
   const bool store=reading && n%4==0;
   sweep(1+s.ny*me/threads,1+s.ny*(me+1)/threads,store);gate.meet();
   // Rims share corners, so one thread does them; they are a few per cent of the cells.
   if(me==0)edges();
   gate.meet();
   std::fill(part[me].begin(),part[me].end(),V{});bounce(me,threads,part[me].data());gate.meet();
   if(me==0){
    now.swap(next);for(std::size_t b=0;b<bodies;b++){forces[b]={};for(auto& p:part)forces[b]+=p[b];if(reading)force_sum[b]+=forces[b];}
    taken+=reading;samples+=store;
   }
   gate.meet();
  }
 };
 std::vector<std::thread> crew;for(int k=1;k<threads;k++)crew.emplace_back(work,k);
 work(0);for(auto& t:crew)t.join();
}
void Lattice::forget(){sum.clear();std::fill(force_sum.begin(),force_sum.end(),V{});taken=samples=0;}
V Lattice::velocity(int x,int y,int z)const{const std::size_t n=at(x+1,y+1,z+1);return {ux[n],uy[n],uz[n]};}
double Lattice::density(int x,int y,int z)const{return rho[at(x+1,y+1,z+1)];}
Lattice::Mean Lattice::mean(int x,int y,int z)const{
 const std::size_t n=at(x+1,y+1,z+1);if(!samples)return {velocity(x,y,z),density(x,y,z),0};
 const double k=1./samples;const V u{sum[n]*k,sum[N+n]*k,sum[2*N+n]*k};return {u,1+sum[3*N+n]*k,std::sqrt(std::max(0.,sum[4*N+n]*k-dot(u,u)))};
}
double Lattice::mass()const{
 double all=0;for(int y=1;y<=s.ny;y++)for(int x=1;x<=s.nx;x++)for(int z=1;z<=s.nz;z++){const std::size_t n=at(x,y,z);
  if(!kind[n])for(int k=0;k<WAYS;k++)all+=double(now[k*N+n])+share[k];}
 return all;
}
double Lattice::fastest()const{double m=0;for(std::size_t n=0;n<N;n++)if(!kind[n])m=std::max(m,double(ux[n]*ux[n]+uy[n]*uy[n]+uz[n]*uz[n]));return std::sqrt(m);}
bool Lattice::sound()const{for(std::size_t n=0;n<N;n++)if(!kind[n] && !(std::abs(rho[n]-1)<.5f && std::abs(uz[n])<.6f))return false;return true;}
}
