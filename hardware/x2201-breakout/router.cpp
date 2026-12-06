// The two-layer router route_board.py compiles and runs (negotiated congestion on a 0.1 mm grid).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <queue>
#include <set>
#include <string>
#include <vector>
using namespace std; typedef float F;
const int NX=321,NY=401,N=NX*NY; const double S=.1; const double CLR=.17;
struct Rect{double a,b,c,d;int l,n,pad;}; struct Tm{double a,b,c,d;int l;};
struct Net{string nm;int r;double h;int via,kind;vector<vector<Tm>> t; vector<vector<int>> paths; vector<int> vias;
 vector<char> blk; vector<int> mark[6];};
vector<Rect> R; vector<Net> W; vector<array<double,3>> FV; vector<string> names;
const double HC[5]={.125,.2,.25,.3,.4}; // classes; class 5 = via (h .3)
double hc(int c){return c<5?HC[c]:.3;}
int cls(double h){for(int i=0;i<5;i++)if(fabs(HC[i]-h)<1e-6)return i;abort();}
vector<unsigned short> occ[6]; vector<float> hist[2];
double rd(const Rect&r,double x,double y){double dx=max({r.a-x,x-r.c,0.}),dy=max({r.b-y,y-r.d,0.});return hypot(dx,dy);}
double oct(double x,double y,double cx,double cy){double dx=fabs(x-cx),dy=fabs(y-cy);return max({dx,dy,(dx+dy)/sqrt(2.)});}
bool hasU(const string&s){return s=="AUX"||s=="IO_B"||s=="5Vu"||s=="STEER_A"||s=="STEER_B";}
void statics(Net&n){ n.blk.assign(3*N,0);
 for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){double X=x*S,Y=y*S;int i=y*NX+x;
  for(int k=0;k<3;k++){double h=k==2?.3:n.h;bool b=false;
   if(X<.45+h||Y<.45+h||X>31.55-h||Y>39.55-h)b=true;
   for(int L=0;L<2;L++)if(k==2||k==L){ if(oct(X,Y,2.28,29.71)<(L?2.7:2.4)+h)b=true; if(oct(X,Y,8.71,7.68)<(L?2.7:2.1)+h)b=true;}
   if(!b)for(auto&r:R){ if(k<2&&!(r.l&(1<<k)))continue; double d=rd(r,X,Y); if(d>1)continue;
     if(r.n!=n.r){if(d<h+CLR-1e-6)b=true;} else if(k==2&&r.pad&&d<h+.1)b=true; if(b)break;}
   if(!b)for(auto&v:FV){double d=hypot(X-v[0],Y-v[1]); if((int)v[2]!=n.r){if(d<h+.3+CLR)b=true;}else if(k==2&&d<.65)b=true;}
   if(!b&&k!=1&&!hasU(n.nm)&&n.kind==0&&X>12.2&&X<16.8&&Y>9.4&&Y<16.6)b=true;
   n.blk[k*N+i]=b;}}}
void paint(Net&n,int s){ // s=+1 compute+add, -1 remove
 if(s>0){ static vector<int> st; static int stamp=0; if(st.empty())st.assign(2*N,0);
  for(int c=0;c<6;c++){n.mark[c].clear();stamp++;double H=hc(c);
   auto disc=[&](int nd,double rad,int L){int x0=nd%NX,y0=nd/NX,r=ceil(rad/S);for(int dy=-r;dy<=r;dy++)for(int dx=-r;dx<=r;dx++){
     if((dx*dx+dy*dy)*S*S>=rad*rad-1e-6)continue;int x=x0+dx,y=y0+dy;if(x<0||y<0||x>=NX||y>=NY)continue;
     int q=(c==5?0:L*N)+y*NX+x; if(st[q]!=stamp){st[q]=stamp;n.mark[c].push_back(q);}}};
   for(auto&p:n.paths)for(int v:p)disc(v%N,n.h+H+CLR,v/N);
   for(int v:n.vias){disc(v,.3+H+CLR,0);if(c<5)disc(v,.3+H+CLR,1);}}}
 for(int c=0;c<6;c++)for(int q:n.mark[c])occ[c][q]+=s; if(s<0)for(int c=0;c<6;c++)n.mark[c].clear();}
double bcost(int x,int y){double X=x*S,Y=y*S; if(X>4&&X<20&&Y>9&&Y<27)return 4.5; return 2.2;}
int DX[8]={1,1,0,-1,-1,-1,0,1},DY[8]={0,1,1,1,0,-1,-1,-1};
bool route(Net&n,double pres){
 n.paths.clear();n.vias.clear(); int c=cls(n.h);
 vector<char> sib(N,0); if(n.r==(int)(find(names.begin(),names.end(),"GND")-names.begin()))
  for(auto&m:W)if(&m!=&n&&m.r==n.r)for(int v:m.vias){int x0=v%NX,y0=v/NX;for(int dy=-6;dy<=6;dy++)for(int dx=-6;dx<=6;dx++){int x=x0+dx,y=y0+dy;if(x>=0&&y>=0&&x<NX&&y<NY&&hypot(dx,dy)<6)sib[y*NX+x]=1;}}
 auto cells=[&](vector<Tm>&g){vector<int> o;for(auto&t:g)for(int L=0;L<2;L++)if(t.l&(1<<L))for(int y=ceil(t.b/S-1e-6);y<=t.d/S+1e-6;y++)for(int x=ceil(t.a/S-1e-6);x<=t.c/S+1e-6;x++){int q=L*N+y*NX+x;if(!n.blk[q])o.push_back(q);}return o;};
 vector<char> tree(2*N,0); vector<int> tr; auto add=[&](int q){if(!tree[q]){tree[q]=1;tr.push_back(q);}};
 vector<vector<int>> T;for(auto&g:n.t){T.push_back(cells(g));if(T.back().empty()){fprintf(stderr,"no cells %s\n",n.nm.c_str());return false;}}
 for(int q:T[0])add(q); vector<char> done(T.size(),0);done[0]=1; size_t left=T.size()-1; if(n.kind==1)left=1;
 while(left--){ vector<int> tgt(2*N,-1); for(size_t i=0;i<T.size();i++)if(!done[i])for(int q:T[i])tgt[q]=i;
  vector<float> D(2*N,1e9);vector<int> par(2*N,-1);vector<signed char> dir(2*N,-1);
  priority_queue<pair<float,int>,vector<pair<float,int>>,greater<>> pq; for(int q:tr){D[q]=0;pq.push({0,q});} int end=-1;
  while(!pq.empty()){auto[d,q]=pq.top();pq.pop();if(d>D[q])continue; if(n.kind==0&&tgt[q]>=0){end=q;break;}
   int L=q/N,i=q%N,x=i%NX,y=i/NX; if(n.kind==1&&L==1){end=q;break;}
   if(n.kind==0||L==0)for(int k=0;k<8;k++){int X=x+DX[k],Y=y+DY[k];if(X<0||Y<0||X>=NX||Y>=NY)continue;int p=L*N+Y*NX+X;if(n.blk[p])continue;
     double w=(k&1?1.4142:1.)*(L?bcost(X,Y):1.)*(1+hist[L][Y*NX+X])+pres*occ[c][p]; if(dir[q]>=0&&dir[q]!=k){int t=abs(dir[q]-k);t=min(t,8-t);w+=t==1?.6:3;}
     if(d+w<D[p]-1e-5){D[p]=d+w;par[p]=q;dir[p]=k;pq.push({D[p],p});}}
   if(n.via&&!n.blk[2*N+i]&&!sib[i]){int p=(1-L)*N+i;if(!n.blk[p]){double w=(n.kind?3:14)+2*(hist[0][i]+hist[1][i])+pres*2*occ[5][i];if(d+w<D[p]){D[p]=d+w;par[p]=q;dir[p]=-1;pq.push({D[p],p});}}}}
  if(end<0){fprintf(stderr,"fail %s\n",n.nm.c_str());return false;}
  if(n.kind==0){int k=tgt[end];done[k]=1;for(int q:T[k])add(q);}
  vector<int> p;for(int q=end;q>=0;q=par[q]){p.push_back(q);add(q);if(par[q]>=0&&par[q]%N==q%N)n.vias.push_back(q%N);} n.paths.push_back(p);}
 sort(n.vias.begin(),n.vias.end());n.vias.erase(unique(n.vias.begin(),n.vias.end()),n.vias.end());return true;}
int main(int ac,char**av){int its=ac>1?atoi(av[1]):80; ifstream f("problem.txt");int k;f>>k;names.resize(k);for(auto&s:names)f>>s;f>>k;R.resize(k);for(auto&r:R)f>>r.a>>r.b>>r.c>>r.d>>r.l>>r.n>>r.pad;f>>k;FV.resize(k);for(auto&v:FV)f>>v[0]>>v[1]>>v[2];
 f>>k;W.resize(k);for(auto&n:W){int t;f>>n.nm>>n.r>>n.h>>n.via>>n.kind>>t;n.t.resize(t);for(auto&g:n.t){int m;f>>m;g.resize(m);for(auto&q:g)f>>q.a>>q.b>>q.c>>q.d>>q.l;}statics(n);}
 for(int c=0;c<6;c++)occ[c].assign(c==5?N:2*N,0);for(int L=0;L<2;L++)hist[L].assign(N,0);
 double pres=.3; int best=1e9;
 for(int it=0;it<its;it++){ bool fl=false;
  for(auto&n:W){paint(n,-1);for(auto&m:W)if(&m!=&n&&m.r==n.r)for(int c=0;c<6;c++)for(int q:m.mark[c])occ[c][q]--;
   if(!route(n,pres))fl=true;
   for(auto&m:W)if(&m!=&n&&m.r==n.r)for(int c=0;c<6;c++)for(int q:m.mark[c])occ[c][q]++; paint(n,1);}
  int bad=0;set<string> who;
  for(auto&n:W){int c=cls(n.h);for(auto&m:W)if(m.r==n.r)for(int cc=0;cc<6;cc++)for(int q:m.mark[cc])occ[cc][q]--;
   int b=0;for(auto&p:n.paths)for(int q:p)if(occ[c][q]){b++;hist[q/N][q%N]+=.25;} for(int v:n.vias)if(occ[5][v]){b++;hist[0][v]+=.25;hist[1][v]+=.25;}
   for(auto&m:W)if(m.r==n.r)for(int cc=0;cc<6;cc++)for(int q:m.mark[cc])occ[cc][q]++; if(b){bad+=b;who.insert(n.nm);}}
  fprintf(stderr,"it %d bad %d:",it,bad);for(auto&s:who)fprintf(stderr," %s",s.c_str());fprintf(stderr,"\n");
  if(bad<best||!bad){best=bad;ofstream o("out.txt");for(auto&n:W){for(auto&p:n.paths){o<<"P "<<n.nm<<" "<<names[n.r]<<" "<<n.h*2;for(int q:p)o<<" "<<q/N<<" "<<(q%N)%NX<<" "<<(q%N)/NX;o<<"\n";}for(int v:n.vias)o<<"V "<<n.nm<<" "<<names[n.r]<<" "<<v%NX<<" "<<v/NX<<"\n";}}
  if(!bad&&!fl)break; pres=min(pres*1.12,60.);}
}
