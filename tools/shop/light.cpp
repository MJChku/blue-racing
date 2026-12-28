// light solids.bin out.bin rays: the light that reaches every corner and every point of the large faces of the workshop, by following rays.
// All surfaces are matt, the lamps and the panes of the gate shine. Out: irradiance straight from the lamps and from other faces, three numbers each, for
// every corner, then the picture row by row.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <thread>
#include <atomic>
#include <vector>
struct V {float x,y,z;};
static V operator+(V a,V b){return {a.x+b.x,a.y+b.y,a.z+b.z};}static V operator-(V a,V b){return {a.x-b.x,a.y-b.y,a.z-b.z};}static V operator*(V a,float s){return {a.x*s,a.y*s,a.z*s};}static V operator*(V a,V b){return {a.x*b.x,a.y*b.y,a.z*b.z};}
static float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}static V cross(V a,V b){return {a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}static V unit(V a){return a*(1/std::sqrt(std::max(dot(a,a),1e-20f)));}
struct Tri {V a,u,v,n,albedo,glow;};
struct Node {V lo,hi;int left,count;};
struct Rng {uint64_t s;float next(){s^=s<<13;s^=s>>7;s^=s<<17;return float(s>>40)*(1.f/16777216.f);}};
static std::vector<Tri> tri;static std::vector<Node> nodes;static std::vector<int> lamps;static std::vector<float> sum;
static int build(int from,int to){
 const int me=int(nodes.size());nodes.push_back({});V lo{1e9f,1e9f,1e9f},hi=lo*-1,cl=lo,ch=hi;
 auto grow=[](V& l,V& h,V p){l={std::min(l.x,p.x),std::min(l.y,p.y),std::min(l.z,p.z)};h={std::max(h.x,p.x),std::max(h.y,p.y),std::max(h.z,p.z)};};
 for(int i=from;i<to;i++){const Tri& t=tri[i];grow(lo,hi,t.a);grow(lo,hi,t.a+t.u);grow(lo,hi,t.a+t.v);grow(cl,ch,t.a+(t.u+t.v)*(1/3.f));}
 Node n{lo,hi,from,to-from};const V e=ch-cl;const int k=e.x>e.y&&e.x>e.z?0:e.y>e.z?1:2;
 if(to-from>4){const int mid=(from+to)/2;auto c=[k](const Tri& t){const V m=t.a*3+t.u+t.v;return k==0?m.x:k==1?m.y:m.z;};std::nth_element(tri.begin()+from,tri.begin()+mid,tri.begin()+to,[&](const Tri& a,const Tri& b){return c(a)<c(b);});build(from,mid);n.left=build(mid,to);n.count=0;}
 nodes[me]=n;return me;}
static int hit(V o,V d,float& far,bool any){
 const V inv{1/d.x,1/d.y,1/d.z};int stack[64],n=0,best=-1;stack[n++]=0;
 while(n){const int i=stack[--n];const Node& b=nodes[i];const V p=(b.lo-o)*inv,q=(b.hi-o)*inv;
  const float a=std::max({std::min(p.x,q.x),std::min(p.y,q.y),std::min(p.z,q.z),0.f}),z=std::min({std::max(p.x,q.x),std::max(p.y,q.y),std::max(p.z,q.z),far});if(!(a<=z))continue;
  if(!b.count){stack[n++]=b.left;stack[n++]=i+1;continue;}
  for(int k=b.left;k<b.left+b.count;k++){const Tri& t=tri[k];const V h=cross(d,t.v);const float e=dot(t.u,h);if(std::abs(e)<1e-12f)continue;const float f=1/e;const V s=o-t.a;const float u=f*dot(s,h);if(u<0||u>1)continue;const V g=cross(s,t.u);const float v=f*dot(d,g);if(v<0||u+v>1)continue;const float r=f*dot(t.v,g);if(r>1e-5f&&r<far){far=r;best=k;if(any)return k;}}}
 return best;}
static V sampled(V n,Rng& r){const float a=6.2831853f*r.next(),q=r.next(),s=std::sqrt(q);const V u=unit(std::abs(n.y)<.9f?cross(n,V{0,1,0}):cross(n,V{1,0,0})),v=cross(n,u);return unit(u*(std::cos(a)*s)+v*(std::sin(a)*s)+n*std::sqrt(1-q));}
static V capped(V e){const float q=std::max({e.x,e.y,e.z});return q>25?e*(25/q):e;}       // no single ray may leave a bright spot
static V spread(V n,int k,int rays,Rng& r){             // the first direction: evenly over the half sphere
 const int m=std::max(1,int(std::sqrt(float(rays))));const float a=6.2831853f*(k%m+r.next())/m,q=std::min(.9999f,((k/m)+r.next())/std::max(1,(rays+m-1)/m)),s=std::sqrt(q);const V u=unit(std::abs(n.y)<.9f?cross(n,V{0,1,0}):cross(n,V{1,0,0})),v=cross(n,u);return unit(u*(std::cos(a)*s)+v*(std::sin(a)*s)+n*std::sqrt(1-q));}
static V one_lamp(V p,V n,Rng& r,float share,V& q){         // irradiance from one point on one lamp if nothing stands between; `share`, 0 to 1, chooses it
 const float at=share*sum.back();const int i=int(std::lower_bound(sum.begin(),sum.end(),at)-sum.begin());const Tri& t=tri[lamps[i]];float a=r.next(),b=r.next();if(a+b>1){a=1-a;b=1-b;}
 q=t.a+t.u*a+t.v*b;V d=q-p;const float l2=dot(d,d),l=std::sqrt(l2);d=d*(1/l);const float c=dot(d,n),e=-dot(d,t.n);if(c<=0||e<=0)return {0,0,0};
 const float w=(i?sum[i]-sum[i-1]:sum[0])/sum.back(),area=.5f*std::sqrt(dot(cross(t.u,t.v),cross(t.u,t.v)));return t.glow*(c*e*area/(std::max(l2,1e-4f)*w));}
static V from_lamps(V p,V n,Rng& r,float share,int M=8){   // of eight or more such points one is followed, the brighter ones more often
 V pick{},at{};float all=0,mine=0;for(int k=0;k<M;k++){V q;const V e=one_lamp(p,n,r,(k+share)/M,q);const float g=e.x+e.y+e.z;if(g<=0)continue;all+=g;if(r.next()*all<g){pick=e;at=q;mine=g;}}
 if(all<=0)return {0,0,0};V d=at-p;const float l=std::sqrt(dot(d,d));float far=l-2e-4f;if(hit(p,d*(1/l),far,true)>=0)return {0,0,0};return pick*(all/(mine*M));}
// First what comes straight from the lamps, spread evenly over them, then what other faces send on.
static void light(V p,V n,int rays,Rng& r,V& straight,V& sent){
 V out{},first{};for(int k=0;k<rays;k++){V o=p,m=n,w{1,1,1};first=first+from_lamps(o,m,r,(k+r.next())/rays,48);
  for(int b=0;b<6;b++){const V d=b?sampled(m,r):spread(m,k,rays,r);float far=1e9f;const int i=hit(o,d,far,false);if(i<0)break;const Tri& t=tri[i];w=w*t.albedo;m=dot(t.n,d)<0?t.n:t.n*-1;o=o+d*far+m*2e-4f;const float q=std::max({w.x,w.y,w.z});if(q<.02f)break;if(b>1){const float keep=std::min(1.f,q*1.3f);if(r.next()>keep)break;w=w*(1/keep);}out=out+w*capped(from_lamps(o,m,r,r.next()));}}
 straight=first*(1.f/rays);sent=out*(1.f/rays);}
int main(int c,char** a){
 if(c<4)return 1;FILE* f=std::fopen(a[1],"rb");if(!f)return 1;float head[5];auto get=[&](float* p,size_t n){if(std::fread(p,4,n,f)!=n)std::exit(2);};get(head,5);const int T=int(head[0]),S=int(head[1]),F=int(head[2]),W=int(head[3]),H=int(head[4]),rays=std::atoi(a[3]);
 std::vector<float> faces(F*13),t(size_t(T)*15),p(size_t(S)*3),n(size_t(S)*3);get(faces.data(),faces.size());get(t.data(),t.size());get(p.data(),p.size());get(n.data(),n.size());std::fclose(f);
 for(int i=0;i<T;i++){const float* q=&t[size_t(i)*15];Tri k{{q[0],q[1],q[2]},{q[3]-q[0],q[4]-q[1],q[5]-q[2]},{q[6]-q[0],q[7]-q[1],q[8]-q[2]},{},{q[9],q[10],q[11]},{q[12],q[13],q[14]}};k.n=unit(cross(k.u,k.v));tri.push_back(k);}
 build(0,T);float s=0;for(int i=0;i<T;i++)if(tri[i].glow.y>0){s+=tri[i].glow.y*std::sqrt(dot(cross(tri[i].u,tri[i].v),cross(tri[i].u,tri[i].v)));lamps.push_back(i);sum.push_back(s);}
 std::vector<float> out((size_t(S)+size_t(W)*H)*6);struct Job {V p,n;size_t at;};std::vector<Job> jobs;
 for(int i=0;i<S;i++){const V m=unit({n[i*3],n[i*3+1],n[i*3+2]});jobs.push_back({V{p[i*3],p[i*3+1],p[i*3+2]}+m*1.5e-3f,m,size_t(i)});}
 for(int k=0;k<F;k++){const float* q=&faces[k*13];const V o{q[0],q[1],q[2]},u{q[3],q[4],q[5]},v{q[6],q[7],q[8]},m=unit(cross(v,u));const int x0=int(q[9]),y0=int(q[10]),w=int(q[11]),h=int(q[12]);
  for(int y=-3;y<h+3;y++)for(int x=-3;x<w+3;x++){const float a_=std::clamp(x/float(w-1),.002f,.998f),b=std::clamp(y/float(h-1),.002f,.998f);jobs.push_back({o+u*a_+v*b+m*1.5e-3f,m,size_t(S)+size_t(y0+y)*W+x0+x});}}
 std::atomic<size_t> next{0};std::vector<std::thread> team;const int N=c>4?std::atoi(a[4]):8;
 for(int k=0;k<N;k++)team.emplace_back([&]{for(;;){const size_t i=next.fetch_add(256);if(i>=jobs.size())return;for(size_t j=i;j<std::min(jobs.size(),i+256);j++){Rng r{(j+1)*0x9E3779B97F4A7C15ull|1};r.next();r.next();V e,g;light(jobs[j].p,jobs[j].n,rays,r,e,g);float* o=&out[jobs[j].at*6];o[0]=e.x;o[1]=e.y;o[2]=e.z;o[3]=g.x;o[4]=g.y;o[5]=g.z;}}});
 for(auto& x:team)x.join();f=std::fopen(a[2],"wb");std::fwrite(out.data(),4,out.size(),f);std::fclose(f);std::printf("%d corners, %zu points, %zu lamps\n",S,jobs.size(),lamps.size());}
