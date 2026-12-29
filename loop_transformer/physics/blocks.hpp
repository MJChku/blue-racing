#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
// Equations of many bodies that touch only a few others each: symmetric, positive, in blocks of six by six. Which body is worked out first is chosen
// afresh each time, always the one that ties the fewest others to each other (minimum degree, after Tinney and Walker, Proc. IEEE 55, 1967), so that a heap of
// pieces costs in proportion to its contacts and not to the square of its number. The answer is that of any other order but for the last digits.
namespace phys {
struct Blocks {
 typedef double Four __attribute__((vector_size(32)));
 struct alignas(32) Block {double a[6][8];};           // a[column][row]; the last two rows are empty
 int n=0;std::vector<Block> of,low;std::vector<int> where,row,column;      // the lower half as it was filled in: block of rows `row` and columns `column`
 std::vector<int> turn,seat,start,rows,places;std::vector<std::uint64_t> near;std::vector<int> degree;std::vector<double> x;
 void clear(int bodies){
  if(bodies!=n){n=bodies;where.assign(std::size_t(n)*n,-1);}else for(std::size_t k=0;k<row.size();k++)where[std::size_t(row[k])*n+column[k]]=-1;
  of.clear();row.clear();column.clear();for(int i=0;i<n;i++)at(i,i);}
 Block& at(int i,int j){int& k=where[std::size_t(i)*n+j];if(k<0){k=int(of.size());of.emplace_back();std::memset(&of.back(),0,sizeof(Block));row.push_back(i);column.push_back(j);}return of[std::size_t(k)];}      // i not before j
 double& cell(int i,int j){return at(i/6,j/6).a[j%6][i%6];}
 // m -= a b', the inner loop of it all.
 static void take(Block& m,const Block& a,const Block& b){
  Four up[6],down[6];for(int k=0;k<6;k++){std::memcpy(&up[k],a.a[k],32);std::memcpy(&down[k],a.a[k]+4,32);}
  for(int c=0;c<6;c++){Four u,d;std::memcpy(&u,m.a[c],32);std::memcpy(&d,m.a[c]+4,32);for(int k=0;k<6;k++){const double s=b.a[k][c];const Four f={s,s,s,s};u-=up[k]*f;d-=down[k]*f;}std::memcpy(m.a[c],&u,32);std::memcpy(m.a[c]+4,&d,32);}
 }
 void order(){
  const int words=(n+63)/64;near.assign(std::size_t(n)*words,0);degree.assign(n,0);auto set=[&](int i,int j){near[std::size_t(i)*words+j/64]|=std::uint64_t(1)<<(j%64);};
  for(std::size_t k=0;k<row.size();k++)if(row[k]!=column[k]){set(row[k],column[k]);set(column[k],row[k]);}
  auto count=[&](int i){int c=0;for(int w=0;w<words;w++)c+=__builtin_popcountll(near[std::size_t(i)*words+w]);return c;};
  for(int i=0;i<n;i++)degree[i]=count(i);
  turn.clear();seat.assign(n,-1);start.assign(1,0);rows.clear();
  for(int k=0;k<n;k++){int p=-1;for(int i=0;i<n;i++)if(seat[i]<0 && (p<0 || degree[i]<degree[p]))p=i;
   seat[p]=k;turn.push_back(p);const std::size_t from=rows.size();const std::uint64_t* mine=&near[std::size_t(p)*words];
   for(int w=0;w<words;w++)for(std::uint64_t left=mine[w];left;left&=left-1)rows.push_back(w*64+__builtin_ctzll(left));
   for(std::size_t r=from;r<rows.size();r++){const int i=rows[r];std::uint64_t* to=&near[std::size_t(i)*words];for(int w=0;w<words;w++)to[w]|=mine[w];to[p/64]&=~(std::uint64_t(1)<<(p%64));to[i/64]&=~(std::uint64_t(1)<<(i%64));degree[i]=count(i);}
   start.push_back(int(rows.size()));}
 }
 // The answer takes the place of `b`, six numbers a body.
 void solve(double* b,bool same=false){      // same: the bodies that touch are those of last time
  if(!same)order();
  low.resize(std::size_t(n)+rows.size());places.resize(std::size_t(n)*n);      // low: the columns of the triangle, each with its own body first
  for(int k=0;k<n;k++){const int p=turn[k];std::size_t q=std::size_t(start[k])+k;places[std::size_t(p)*n+p]=int(q);low[q]=of[std::size_t(where[std::size_t(p)*n+p])];
   for(int r=start[k];r<start[k+1];r++){const int i=rows[r];Block& to=low[++q];places[std::size_t(i)*n+p]=int(q);const int hi=std::max(i,p),lo=std::min(i,p),had=where[std::size_t(hi)*n+lo];
    if(had<0)std::memset(&to,0,sizeof to);else if(i>p)to=of[std::size_t(had)];else{const Block& o=of[std::size_t(had)];for(int c=0;c<6;c++){for(int s=0;s<6;s++)to.a[c][s]=o.a[s][c];to.a[c][6]=to.a[c][7]=0;}}}}
  x.resize(std::size_t(6)*n);for(int k=0;k<n;k++)std::copy_n(b+6*turn[k],6,&x[std::size_t(6)*k]);
  for(int k=0;k<n;k++){const std::size_t base=std::size_t(start[k])+k;const int many=start[k+1]-start[k];Block& d=low[base];double inv[6];
   for(int j=0;j<6;j++){double s=d.a[j][j];for(int m=0;m<j;m++)s-=d.a[m][j]*d.a[m][j];inv[j]=1/std::sqrt(std::max(s,1e-12));
    for(int i=j+1;i<6;i++){double t=d.a[j][i];for(int m=0;m<j;m++)t-=d.a[m][i]*d.a[m][j];d.a[j][i]=t*inv[j];}
    d.a[j][j]=inv[j];}
   for(int r=1;r<=many;r++){Block& l=low[base+r];for(int j=0;j<6;j++){double* c=l.a[j];for(int m=0;m<j;m++){const double f=d.a[m][j];const double* o=l.a[m];for(int i=0;i<8;i++)c[i]-=o[i]*f;}for(int i=0;i<8;i++)c[i]*=inv[j];}}
   for(int r=1;r<=many;r++){const int j=rows[start[k]+r-1];for(int s=1;s<=many;s++){const int i=rows[start[k]+s-1];if(seat[i]>=seat[j])take(low[std::size_t(places[std::size_t(i)*n+j])],low[base+s],low[base+r]);}}
   double* y=&x[std::size_t(6)*k];for(int j=0;j<6;j++){double s=y[j];for(int m=0;m<j;m++)s-=d.a[m][j]*y[m];y[j]=s*inv[j];}
   for(int r=1;r<=many;r++){const Block& l=low[base+r];double* z=&x[std::size_t(6)*seat[rows[start[k]+r-1]]];for(int j=0;j<6;j++)for(int i=0;i<6;i++)z[i]-=l.a[j][i]*y[j];}}
  for(int k=n-1;k>=0;k--){const std::size_t base=std::size_t(start[k])+k;const int many=start[k+1]-start[k];const Block& d=low[base];double* y=&x[std::size_t(6)*k];
   for(int r=1;r<=many;r++){const Block& l=low[base+r];const double* z=&x[std::size_t(6)*seat[rows[start[k]+r-1]]];for(int j=0;j<6;j++){double s=0;for(int i=0;i<6;i++)s+=l.a[j][i]*z[i];y[j]-=s;}}
   for(int j=5;j>=0;j--){double s=y[j];for(int m=j+1;m<6;m++)s-=d.a[j][m]*y[m];y[j]=s*d.a[j][j];}}
  for(int k=0;k<n;k++)std::copy_n(&x[std::size_t(6)*k],6,b+6*turn[k]);
 }
};
} // namespace phys
