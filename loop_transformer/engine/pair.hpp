// The way of a large thing that two people carry between them: over place and direction, both with floor under their feet and the thing clear of what stands there.
#pragma once
#include <algorithm>
#include <cmath>
#include <queue>
#include <vector>

namespace pair_ {
constexpr int NX=151,NZ=121;                             // the floor in cells of 10 cm, x from -7.5, z from -6
constexpr int PX=76,PZ=61,TURNS=16;                      // places every 20 cm, 16 directions
constexpr double ROOM=.26,pi=3.141592653589793;          // m from the edge that somebody holds to between his feet
inline int cell(double x,double z){return std::clamp(int(std::lround((x+7.5)*10)),0,NX-1)*NZ+std::clamp(int(std::lround((z+6)*10)),0,NZ-1);}
struct Place {double x=0,z=0,yaw=0;};                    // the middle of the thing, and where the line from one to the other points
struct Floor {const std::vector<unsigned char>& feet;const std::vector<unsigned char>& air;double along,across;double stand[2][2];      // cells: 2 where no foot stands, where the thing would meet something; half the size of the thing; where each of the two stands, along and across it
 bool clear(const Place& p)const{const double s=std::sin(p.yaw),c=std::cos(p.yaw);
  for(const auto& f:stand)if(feet[cell(p.x+s*f[0]+c*f[1],p.z+c*f[0]-s*f[1])]==2)return false;
  const int n=std::max(1,int(std::ceil(along/.1))),m=std::max(1,int(std::ceil(across/.1)));      // the rim first: that is what meets something
  for(int i=-n;i<=n;i++)for(int j=-m;j<=m;j++){if(std::abs(i)!=n&&std::abs(j)!=m&&((i+n)&1||(j+m)&1))continue;const double a=along*i/n,b=across*j/m;if(air[cell(p.x+s*a+c*b,p.z+c*a-s*b)]==2)return false;}
  return true;}
 // Straight from one place to the other, turning on the way.
 bool straight(const Place& a,const Place& b)const{const double y=std::remainder(b.yaw-a.yaw,2*pi),l=std::hypot(b.x-a.x,b.z-a.z)+std::abs(y)*along;const int n=int(l/.12)+1;for(int k=1;k<=n;k++){const double u=double(k)/n;if(!clear({a.x+(b.x-a.x)*u,a.z+(b.z-a.z)*u,a.yaw+y*u}))return false;}return true;}
 mutable int looked=0;
 // The nearest place to p where both can stand and the thing is clear, not further than `most`.
 bool settle(Place& p,double most)const{if(clear(p))return true;double least=1e9;Place best;const int n=int(most/.1);for(int i=-n;i<=n;i++)for(int j=-n;j<=n;j++)for(int t=-2;t<=2;t++){const Place q{p.x+i*.1,p.z+j*.1,p.yaw+t*pi/12};const double d=std::hypot(i*.1,j*.1)+.3*std::abs(t);if(d<least&&d<=most&&clear(q)){least=d;best=q;}}if(least>1e8)return false;p=best;return true;}
 // Empty when there is no way.
 std::vector<Place> way(const Place& from,const Place& to)const{
  auto at=[](int k){return Place{(k/TURNS/PZ)*.2-7.5,(k/TURNS%PZ)*.2-6,(k%TURNS)*2*pi/TURNS};};
  auto near=[](const Place& p){const int t=(int(std::lround(p.yaw/(2*pi/TURNS)))%TURNS+TURNS)%TURNS;return (std::clamp(int(std::lround((p.x+7.5)*5)),0,PX-1)*PZ+std::clamp(int(std::lround((p.z+6)*5)),0,PZ-1))*TURNS+t;};
  looked=0;if(!clear(to))return {};if(straight(from,to))return {to};
  // How far it is at least: the way of its middle alone.
  std::vector<float> least(PX*PZ,1e9f);using P=std::pair<float,int>;std::priority_queue<P,std::vector<P>,std::greater<P>> q;const int goal=near(to),start=near(from);least[goal/TURNS]=0;q.push({0,goal/TURNS});
  while(!q.empty()){const auto [d,c]=q.top();q.pop();if(d>least[c])continue;const int x=c/PZ,z=c%PZ;for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){const int u=x+i,v=z+j;if((!i&&!j)||u<0||v<0||u>=PX||v>=PZ||air[cell(u*.2-7.5,v*.2-6)]==2)continue;const float e=d+.2f*std::sqrt(float(i*i+j*j));if(e<least[u*PZ+v]){least[u*PZ+v]=e;q.push({e,u*PZ+v});}}}
  if(least[start/TURNS]>1e8f)return {};
  std::vector<float> d(PX*PZ*TURNS,1e9f);std::vector<int> back(d.size(),-1);std::vector<signed char> free_(d.size(),-1);
  auto clear_=[&](int k){if(free_[k]<0){free_[k]=clear(at(k));looked++;}return free_[k]>0;};
  const float turn=float((along+ROOM)*2*pi/TURNS);d[start]=0;std::priority_queue<P,std::vector<P>,std::greater<P>> open;open.push({least[start/TURNS],start});bool found=false;
  while(!open.empty()){const float f=open.top().first;const int k=open.top().second;open.pop();if(k==goal){found=true;break;}if(f>d[k]+least[k/TURNS]+1e-4f)continue;const int t=k%TURNS,x=k/TURNS/PZ,z=k/TURNS%PZ;const bool tight=!clear_(k);
   auto go=[&](int n,float by){if(d[k]+by>=d[n]||least[n/TURNS]>1e8f)return;if(n!=goal&&!clear_(n)&&!(tight&&d[k]<.8f))return;d[n]=d[k]+by;back[n]=k;open.push({d[n]+least[n/TURNS],n});};      // out of a tight place as they came in
   for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)if((i||j)&&x+i>=0&&z+j>=0&&x+i<PX&&z+j<PZ)go(((x+i)*PZ+z+j)*TURNS+t,.2f*std::sqrt(float(i*i+j*j)));
   for(int s:{1,TURNS-1})go((k/TURNS)*TURNS+(t+s)%TURNS,turn);}
  if(!found)return {};
  std::vector<Place> l{to};for(int k=back[goal];k>=0&&k!=start;k=back[k])l.push_back(at(k));std::reverse(l.begin(),l.end());
  // Cut the corners that people cut.
  std::vector<Place> cut;Place p=from;for(std::size_t i=0;i<l.size();){std::size_t k=i;for(std::size_t step=l.size();step>0;step/=2)while(k+step<l.size()&&straight(p,l[k+step]))k+=step;p=l[k];cut.push_back(p);i=k+1;}
  return cut;}};
}
