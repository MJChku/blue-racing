// Cloth round a limb with two bones that bends: where the folds of a sleeve or a trouser leg lie. g++ -O3 -march=native -std=c++20 -o cloth cloth.cpp
// cloth KIND OUT: runs a tube of cloth (threads that hardly stretch, a little stiffness, weight, friction on the limb and on itself) while the joint bends, and
// writes the cloth at some angles as it would lie on the straight limb, so that the page can bend it with its bones and get the folds of the run back.
// Position based dynamics (Mueller 2007) with compliance (Macklin 2016), small steps. Frame: y from the hand (foot) to the shoulder (hip), z the side to which the joint bends.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <string>
#include <unordered_map>
#include <vector>
struct V{double x=0,y=0,z=0;V operator+(V o)const{return{x+o.x,y+o.y,z+o.z};}V operator-(V o)const{return{x-o.x,y-o.y,z-o.z};}V operator*(double s)const{return{x*s,y*s,z*s};}V& operator+=(V o){x+=o.x;y+=o.y;z+=o.z;return*this;}V& operator-=(V o){x-=o.x;y-=o.y;z-=o.z;return*this;}};
double dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}double norm(V a){return std::sqrt(dot(a,a));}V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
struct Point{double s,limb,cloth;};      // along the limb from its lower end, m; radius of the limb and of the cloth
struct Kind{double lower,upper,from,to,slack,band,wide;V down;std::vector<double> angles;std::vector<Point> p;int rows,cols;};
double at(const Kind& k,double s,double Point::*m){const auto& p=k.p;if(s<=p[0].s)return p[0].*m;for(size_t i=1;i<p.size();i++)if(s<=p[i].s){double t=(s-p[i-1].s)/(p[i].s-p[i-1].s);t=t*t*(3-2*t);return p[i-1].*m*(1-t)+p[i].*m*t;}return p.back().*m;}
int main(int argc,char** argv){
 const std::string kind=argc>1?argv[1]:"sleeve";Kind K;
 // Sleeve: s counts from the wrist; the cloth starts at a buttoned band `from` the wrist.
 K={.270,.300,.036,.545,1.085,.030,.055,{0,-.25,-1},{10,45,80,115},{{0,.030,.0385},{.03,.031,.0385},{.062,.035,.0385},{.115,.042,.0540},{.19,.045,.0580},{.27,.043,.0600},{.36,.046,.0640},{.45,.049,.0660},{.52,.050,.0630},{.57,.050,.0580}},128,80};
 if(kind=="leg")K={.435,.445,.015,.845,1.045,.012,.085,{0,1,0},{5,45,90,130},{{0,.056,.0700},{.08,.054,.0710},{.13,.046,.0760},{.21,.056,.0820},{.32,.058,.0850},{.435,.060,.0870},{.56,.070,.0950},{.70,.080,.1030},{.79,.084,.1010},{.88,.084,.0920}},150,96};
 const int R=K.rows,C=K.cols,N=R*C;const double span=K.to-K.from,dy=span*K.slack/(R-1);std::vector<V> x(N),old(N),v(N);std::vector<double> w(N,1);std::vector<double> nominal(R);
 auto id=[&](int i,int j){return i*C+(j+C)%C;};std::mt19937 rng(4);std::normal_distribution<double> G;
 // The band and the last ring keep to the limb.
 const int band=int(K.band/dy)+1;for(int i=0;i<R;i++){nominal[i]=i<band?K.from+i*dy:K.from+band*dy+(K.to-K.from-band*dy)*(i-band)/(R-1.-band);const double r=at(K,K.from+i*dy/K.slack,&Point::cloth);for(int j=0;j<C;j++){const double a=2*M_PI*j/C;x[id(i,j)]=V{std::sin(a)*r,nominal[i],std::cos(a)*r}+V{G(rng),G(rng),G(rng)}*(i<band||i==R-1?0:.0009);if(i<band||i==R-1)w[id(i,j)]=0;}}
 struct Link{int a,b;double l,c;};std::vector<Link> links;const double h=1/60./24;
 auto rest=[&](int i){return 2*std::sin(M_PI/C)*at(K,K.from+i*dy/K.slack,&Point::cloth);};
 for(int i=0;i<R;i++)for(int j=0;j<C;j++){const double u=rest(i);links.push_back({id(i,j),id(i,j+1),u,1e-7});if(i+1<R){links.push_back({id(i,j),id(i+1,j),dy,1e-7});const double m=.5*(u+rest(i+1)),d=std::hypot(m,dy);links.push_back({id(i,j),id(i+1,j+1),d,6e-5});links.push_back({id(i,j+1),id(i+1,j),d,6e-5});}
  // Stiffness against bending.
  links.push_back({id(i,j),id(i,j+2),2*u*std::cos(M_PI/C),1.6e-3});if(i+2<R)links.push_back({id(i,j),id(i+2,j),2*dy,1.6e-3});}
 std::vector<double> lambda(links.size());const V joint{0,K.lower,0};const double thick=.0016,own=.0042;
 auto turned=[&](V p,double a){const double c=std::cos(a),s=std::sin(a);V q=p-joint;return joint+V{q.x,q.y*c-q.z*s,q.y*s+q.z*c};};      // y towards +z
 std::unordered_map<int64_t,std::vector<int>> grid;std::vector<std::vector<int>> close(N);
 auto run=[&](double from,double to,double time){const int n=int(time/h);for(int f=0;f<n;f++){const double t=std::min(1.,1.25*(f+1.)/n),a=(from+(to-from)*t*t*(3-2*t))*M_PI/180;
   const V u=turned(joint+V{0,1,0},a)-joint;V g=K.down*(9.81/norm(K.down));if(kind=="leg")g=V{0,-9.81,0};
   if(f%6==0){                                       // what is near what
    grid.clear();const double c=own*1.8;auto cell=[&](double q){return int64_t(std::floor(q/c))+4096;};for(int i=0;i<N;i++)grid[(cell(x[i].x)<<40)|(cell(x[i].y)<<20)|cell(x[i].z)].push_back(i);
    for(int i=0;i<N;i++){close[i].clear();const int64_t X=cell(x[i].x),Y=cell(x[i].y),Z=cell(x[i].z);for(int p=-1;p<2;p++)for(int q=-1;q<2;q++)for(int r=-1;r<2;r++){auto it=grid.find(((X+p)<<40)|((Y+q)<<20)|(Z+r));if(it==grid.end())continue;for(int k:it->second){if(k<=i)continue;const int di=std::abs(k/C-i/C);int dj=std::abs(k%C-i%C);dj=std::min(dj,C-dj);if(di<=2&&dj<=2)continue;if(norm(x[k]-x[i])<c)close[i].push_back(k);}}}}
   for(int i=0;i<N;i++){old[i]=x[i];if(w[i]>0){v[i]+=g*h;v[i]=v[i]*.9985;x[i]+=v[i]*h;}}
   for(int j=0;j<C;j++){const double b=2*M_PI*j/C,r=at(K,K.from+(R-1)*dy/K.slack,&Point::cloth);x[id(R-1,j)]=turned({std::sin(b)*r,K.to,std::cos(b)*r},a);}
   std::fill(lambda.begin(),lambda.end(),0);
   for(int it=0;it<2;it++){
    for(size_t k=0;k<links.size();k++){auto& q=links[k];const double ws=w[q.a]+w[q.b];if(ws==0)continue;V d=x[q.b]-x[q.a];const double l=norm(d)+1e-12,A=q.c/(h*h)*1e-3,c=l-q.l,dl=(-c-A*lambda[k])/(ws+A);lambda[k]+=dl;d=d*(dl/l);x[q.a]-=d*w[q.a];x[q.b]+=d*w[q.b];}
    for(int i=0;i<N;i++)for(int k:close[i]){V d=x[k]-x[i];const double l=norm(d)+1e-12;if(l<own){const double ws=w[i]+w[k];if(ws==0)continue;d=d*((own-l)*.5/l/ws);x[i]-=d*w[i];x[k]+=d*w[k];}}
    for(int i=0;i<N;i++){if(w[i]==0)continue;                      // the limb inside: two rows of balls along the bones
     double best=1e9,rad=0;V foot{};for(int b=0;b<2;b++){const V o=b?joint:V{0,0,0},e=b?u:V{0,1,0};const double L=b?K.upper:K.lower,s=std::clamp(dot(x[i]-o,e),0.,L);const V p=o+e*s;const double r=at(K,b?K.lower+s:s,&Point::limb)+thick,d=norm(x[i]-p)-r;if(d<best){best=d;foot=p;rad=r;}}
     if(best<0){V d=x[i]-foot;const double l=norm(d)+1e-12;x[i]=foot+d*(rad/l);d=d*(1/l);V m=x[i]-old[i];const V side=m-d*dot(m,d);x[i]-=side*std::min(1.,.45*(-best)/(norm(side)+1e-9));}}}
   for(int i=0;i<N;i++)if(w[i]>0){v[i]=(x[i]-old[i])*(1/h);const double q=norm(v[i]);if(q>2)v[i]=v[i]*(2/q);}
  }};
 // Output: rows, columns, angles; then for each angle all places and normals on the straight limb.
 std::vector<float> out;double last=K.angles[0];run(last,last,1.2);
 for(double a:K.angles){run(last,a,std::abs(a-last)/60+.8);last=a;const double A=a*M_PI/180;
  std::vector<V> n(N);for(int i=0;i<N;i++){const int r=i/C,j=i%C;V p=x[id(std::min(R-1,r+1),j)]-x[id(std::max(0,r-1),j)],q=x[id(r,j+1)]-x[id(r,j-1)],m=cross(p,q);n[i]=m*(1/(norm(m)+1e-15));}
  double most=0;for(auto& q:links)if(q.c<1e-6)most=std::max(most,norm(x[q.b]-x[q.a])/q.l);
  for(int i=0;i<N;i++){                                // back through the bones: lower, half way, upper, by the row's own place
   const double q=std::clamp((nominal[i/C]-K.lower)/K.wide,-1.,1.);auto ease=[](double t){t=std::clamp(t,0.,1.);return t*t*(3-2*t);};const double on=ease(q),off=ease(-q),mid=1-on-off;
   // blend of turns about x by 0, A/2 and A, about the joint
   const double c=off+mid*std::cos(A/2)+on*std::cos(A),s=mid*std::sin(A/2)+on*std::sin(A),D=c*c+s*s;auto back=[&](V p,double k){return V{p.x,(p.y*c+p.z*s)*k,(-p.y*s+p.z*c)*k};};
   V p=back(x[i]-joint,1/D)+joint,m=back(n[i],1/std::sqrt(D));for(double t:{p.x,p.y,p.z,m.x,m.y,m.z})out.push_back(float(t));}
  std::fprintf(stderr,"%s %g degrees: longest thread %.3f\n",kind.c_str(),a,most);}
 FILE* f=std::fopen(argv[2],"wb");const float head[4]={float(R),float(C),float(K.angles.size()),0};std::fwrite(head,4,4,f);std::vector<float> l;for(double a:K.angles)l.push_back(float(a));for(double s:nominal)l.push_back(float(s));std::fwrite(l.data(),4,l.size(),f);std::fwrite(out.data(),4,out.size(),f);std::fclose(f);}
