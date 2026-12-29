// A small differentiable Gaussian splatter for the CPU: forward, exact backward, Adam. g++ -O3 -march=native -fopenmp -shared -fPIC
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstring>
#include <omp.h>
typedef float F; typedef double DD;
static const int T=16;                                   // tile
static float CUT=9.6f,TSTOP=1e-3f,AMIN=1e-4f;             // where a splat ends; the gradient check widens these
static const int NS=9;                                   // spherical harmonics up to degree 2
// Colour = a sum of nine terms: how the lamps fall as the turntable turns (1, cos, sin, cos2, sin2 of the turn: all that a matt surface needs), and a little sheen that follows the eye.
static float LC[4]={1,0,1,0};
static inline void sh(const F*d,F*y){ const F a=.48860251f; y[0]=.28209479f;for(int k=0;k<4;k++)y[1+k]=a*LC[k];y[5]=a*d[1];y[6]=a*d[2];y[7]=a*d[0];y[8]=.31539157f*(3*d[2]*d[2]-1);}
static inline void dsh(const F*d,F g[9][3]){ const F a=.48860251f; memset(g,0,sizeof(F)*27); g[5][1]=a;g[6][2]=a;g[7][0]=a;g[8][2]=.31539157f*6*d[2];}
struct P{ F u,v,z,a,b,c,o,col[3],X[3]; int x0,x1,y0,y1; F sx,sy,sxy,det; int id; };
extern "C" {
void turn(DD a){LC[0]=std::cos(a);LC[1]=std::sin(a);LC[2]=std::cos(2*a);LC[3]=std::sin(2*a);}
void limits(F c,F t,F a){CUT=c;TSTOP=t;AMIN=a;}
// n splats; p 3n, s 3n (log), q 4n (wxyz, any length), o n (logit), h 27n; cam: K(fx fy cx cy) W(12: R row major 9, t 3); extra: optional nch extra per-splat channels
// out: rgb hw3 (premultiplied), alpha hw, ex hw*nch, depth hw. If g != null: dL/drgb (hw3), dL/dalpha (hw) in, gradients out (gp gs gq go gh, gpose 6, gscreen n = |dL/duv|)
void splat(int n,const F*p,const F*s,const F*q,const F*o,const F*h,const DD*K,const DD*W,int w,int H,F*rgb,F*al,int nch,const F*ex,F*exo,F*dep,
           const F*grgb,const F*gal,F*gp,F*gs,F*gq,F*go,F*gh,DD*gpose,F*gscreen){
  std::vector<P> v(n); std::vector<char> ok(n,0); F R[9],t[3]; for(int i=0;i<9;i++)R[i]=W[i]; for(int i=0;i<3;i++)t[i]=W[9+i];
  F cc[3]; for(int i=0;i<3;i++) cc[i]=-(R[i]*t[0]+R[3+i]*t[1]+R[6+i]*t[2]); const F fx=K[0],fy=K[1],cx=K[2],cy=K[3],blur=.09f;
  #pragma omp parallel for schedule(static)
  for(int i=0;i<n;i++){ P&e=v[i]; const F*x=p+3*i; F X[3]; for(int k=0;k<3;k++)X[k]=R[3*k]*x[0]+R[3*k+1]*x[1]+R[3*k+2]*x[2]+t[k]; if(X[2]<.05f)continue;
    F iz=1/X[2]; e.u=fx*X[0]*iz+cx; e.v=fy*X[1]*iz+cy; e.z=X[2]; memcpy(e.X,X,12);
    F Q[4]={q[4*i],q[4*i+1],q[4*i+2],q[4*i+3]}; F l=1/std::sqrt(Q[0]*Q[0]+Q[1]*Q[1]+Q[2]*Q[2]+Q[3]*Q[3]); for(F&k:Q)k*=l; F a=Q[0],b=Q[1],c=Q[2],d=Q[3];
    F M[9]={1-2*(c*c+d*d),2*(b*c-a*d),2*(b*d+a*c),2*(b*c+a*d),1-2*(b*b+d*d),2*(c*d-a*b),2*(b*d-a*c),2*(c*d+a*b),1-2*(b*b+c*c)};
    F J[6]={fx*iz,0,-fx*X[0]*iz*iz,0,fy*iz,-fy*X[1]*iz*iz}; F A[6]; // J R M S
    for(int r=0;r<2;r++){ F jr[3]; for(int k=0;k<3;k++)jr[k]=J[3*r]*R[k]+J[3*r+1]*R[3+k]+J[3*r+2]*R[6+k]; for(int k=0;k<3;k++)A[3*r+k]=(jr[0]*M[k]+jr[1]*M[3+k]+jr[2]*M[6+k])*std::exp(s[3*i+k]); }
    e.sx=A[0]*A[0]+A[1]*A[1]+A[2]*A[2]+blur; e.sy=A[3]*A[3]+A[4]*A[4]+A[5]*A[5]+blur; e.sxy=A[0]*A[3]+A[1]*A[4]+A[2]*A[5]; e.det=e.sx*e.sy-e.sxy*e.sxy; if(!(e.det>1e-12f))continue;
    e.a=e.sy/e.det; e.b=-e.sxy/e.det; e.c=e.sx/e.det; e.o=1/(1+std::exp(-o[i])); if(e.o<.002f)continue; F rx=std::sqrt(CUT*e.sx),ry=std::sqrt(CUT*e.sy);
    e.x0=std::max(0,(int)std::ceil(e.u-rx)); e.x1=std::min(w-1,(int)std::floor(e.u+rx)); e.y0=std::max(0,(int)std::ceil(e.v-ry)); e.y1=std::min(H-1,(int)std::floor(e.v+ry)); if(e.x0>e.x1||e.y0>e.y1)continue;
    F dir[3]={x[0]-cc[0],x[1]-cc[1],x[2]-cc[2]}; l=1/std::sqrt(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]); for(F&k:dir)k*=l; F y[9]; sh(dir,y); for(int k=0;k<3;k++){ F g=.5f; for(int j=0;j<NS;j++)g+=y[j]*h[27*i+3*j+k]; e.col[k]=std::max(0.f,g);} 
    e.id=i; ok[i]=1; }
  std::vector<int> ord; ord.reserve(n); for(int i=0;i<n;i++)if(ok[i])ord.push_back(i); std::sort(ord.begin(),ord.end(),[&](int a,int b){return v[a].z<v[b].z;});
  int tx=(w+T-1)/T,ty=(H+T-1)/T; std::vector<std::vector<int>> tile(tx*ty); for(int i:ord){P&e=v[i]; for(int y=e.y0/T;y<=e.y1/T;y++)for(int x=e.x0/T;x<=e.x1/T;x++)tile[y*tx+x].push_back(i);}
  bool back=grgb!=nullptr; int nt=omp_get_max_threads(); std::vector<std::vector<F>> G(back?nt:0);          // per thread: du dv da db dc do dcol3 = 9
  if(back)for(auto&g:G)g.assign((size_t)n*9,0);
  #pragma omp parallel
  { std::vector<int> id; std::vector<F> aa,TT,dx_,dy_; F*g=back?G[omp_get_thread_num()].data():nullptr;
    #pragma omp for schedule(dynamic,2)
    for(int ti=0;ti<tx*ty;ti++){ auto&L=tile[ti]; int X0=(ti%tx)*T,Y0=(ti/tx)*T;
      for(int y=Y0;y<std::min(H,Y0+T);y++)for(int x=X0;x<std::min(w,X0+T);x++){ size_t px=(size_t)y*w+x; F C[3]={0,0,0},Tr=1,D=0; id.clear();aa.clear();TT.clear();dx_.clear();dy_.clear(); F E[8]={0};
        for(int i:L){ P&e=v[i]; if(x<e.x0||x>e.x1||y<e.y0||y>e.y1)continue; F dx=x-e.u,dy=y-e.v,m=e.a*dx*dx+2*e.b*dx*dy+e.c*dy*dy; if(m>CUT)continue; F a=std::min(.999f,e.o*std::exp(-.5f*m)); if(a<AMIN)continue; F ww=a*Tr;
          for(int k=0;k<3;k++)C[k]+=ww*e.col[k]; D+=ww*e.z; for(int k=0;k<nch;k++)E[k]+=ww*ex[(size_t)i*nch+k]; if(back){id.push_back(i);aa.push_back(a);TT.push_back(Tr);dx_.push_back(dx);dy_.push_back(dy);} Tr*=1-a; if(Tr<TSTOP)break; }
        if(rgb)for(int k=0;k<3;k++)rgb[3*px+k]=C[k]; if(al)al[px]=1-Tr; if(dep)dep[px]=D; for(int k=0;k<nch;k++)exo[px*nch+k]=E[k];
        if(back){ const F*gc=grgb+3*px; F ga=gal[px]; if(gc[0]==0&&gc[1]==0&&gc[2]==0&&ga==0)continue; F B[3]={0,0,0},TB=1;      // B: colour of what lies behind, TB its transmittance
          for(int k=(int)id.size()-1;k>=0;k--){ int i=id[k]; P&e=v[i]; F a=aa[k],Ti=TT[k],ww=a*Ti; F dLda=Ti*((e.col[0]-B[0])*gc[0]+(e.col[1]-B[1])*gc[1]+(e.col[2]-B[2])*gc[2]+TB*ga); F*q9=g+(size_t)9*i;
            for(int c=0;c<3;c++)q9[6+c]+=ww*gc[c]; if(a<.999f){ F dx=dx_[k],dy=dy_[k],z=dLda*a; q9[0]+=z*(e.a*dx+e.b*dy); q9[1]+=z*(e.b*dx+e.c*dy); q9[2]+=-.5f*z*dx*dx; q9[3]+=-z*dx*dy; q9[4]+=-.5f*z*dy*dy; q9[5]+=z*(1-e.o); }
            for(int c=0;c<3;c++)B[c]=a*e.col[c]+(1-a)*B[c]; TB*=1-a; } } } } }
  if(!back)return; DD gt[3]={0,0,0},gr[3]={0,0,0};
  #pragma omp parallel for schedule(static) reduction(+:gt[:3],gr[:3])
  for(int i=0;i<n;i++){ if(!ok[i]){gscreen[i]=0;continue;} P&e=v[i]; F g[9]={0}; for(auto&k:G)for(int j=0;j<9;j++)g[j]+=k[(size_t)9*i+j]; gscreen[i]=std::sqrt(g[0]*g[0]+g[1]*g[1]+1e-30f);
    // inverse covariance I=[a b;b c] -> covariance S: dL/dS = -I (dL/dI) I, with dL/dI symmetric [da, db/2; db/2, dc]
    F a=e.a,b=e.b,c=e.c,A=g[2],Bb=g[3]*.5f,Cc=g[4]; F m00=A*a+Bb*b,m01=A*b+Bb*c,m10=Bb*a+Cc*b,m11=Bb*b+Cc*c; F S00=-(a*m00+b*m10),S01=-(a*m01+b*m11),S11=-(b*m01+c*m11);
    const F*x=p+3*i; F*X=e.X; F iz=1/X[2]; F Q[4]={q[4*i],q[4*i+1],q[4*i+2],q[4*i+3]}; F len=std::sqrt(Q[0]*Q[0]+Q[1]*Q[1]+Q[2]*Q[2]+Q[3]*Q[3]); for(F&k:Q)k/=len; F qa=Q[0],qb=Q[1],qc=Q[2],qd=Q[3];
    F M[9]={1-2*(qc*qc+qd*qd),2*(qb*qc-qa*qd),2*(qb*qd+qa*qc),2*(qb*qc+qa*qd),1-2*(qb*qb+qd*qd),2*(qc*qd-qa*qb),2*(qb*qd-qa*qc),2*(qc*qd+qa*qb),1-2*(qb*qb+qc*qc)};
    F sc[3]={std::exp(s[3*i]),std::exp(s[3*i+1]),std::exp(s[3*i+2])}; F J[6]={fx*iz,0,-fx*X[0]*iz*iz,0,fy*iz,-fy*X[1]*iz*iz}; F RM[9],B[9]; for(int r=0;r<3;r++)for(int k=0;k<3;k++){RM[3*r+k]=R[3*r]*M[k]+R[3*r+1]*M[3+k]+R[3*r+2]*M[6+k]; B[3*r+k]=RM[3*r+k]*sc[k];}
    F AA[6]; for(int r=0;r<2;r++)for(int k=0;k<3;k++)AA[3*r+k]=J[3*r]*B[k]+J[3*r+1]*B[3+k]+J[3*r+2]*B[6+k];
    F dA[6]; for(int k=0;k<3;k++){dA[k]=2*(S00*AA[k]+S01*AA[3+k]); dA[3+k]=2*(S01*AA[k]+S11*AA[3+k]);}              // S = A A^T
    F dB[9]; for(int r=0;r<3;r++)for(int k=0;k<3;k++)dB[3*r+k]=J[r]*dA[k]+J[3+r]*dA[3+k];
    for(int k=0;k<3;k++)gs[3*i+k]=(dB[k]*RM[k]+dB[3+k]*RM[3+k]+dB[6+k]*RM[6+k])*sc[k];
    F dM[9]; for(int r=0;r<3;r++)for(int k=0;k<3;k++)dM[3*r+k]=(R[r]*dB[k]+R[3+r]*dB[3+k]+R[6+r]*dB[6+k])*sc[k];
    F gQ[4]; gQ[0]=2*(-qd*dM[1]+qc*dM[2]+qd*dM[3]-qb*dM[5]-qc*dM[6]+qb*dM[7]); gQ[1]=2*(qc*dM[1]+qd*dM[2]+qc*dM[3]-2*qb*dM[4]-qa*dM[5]+qd*dM[6]+qa*dM[7]-2*qb*dM[8]);
    gQ[2]=2*(-2*qc*dM[0]+qb*dM[1]+qa*dM[2]+qb*dM[3]+qd*dM[5]-qa*dM[6]+qd*dM[7]-2*qc*dM[8]); gQ[3]=2*(-2*qd*dM[0]-qa*dM[1]+qb*dM[2]+qa*dM[3]-2*qd*dM[4]+qc*dM[5]+qb*dM[6]+qc*dM[7]); F dot=0; for(int k=0;k<4;k++)dot+=gQ[k]*Q[k]; for(int k=0;k<4;k++)gq[4*i+k]=(gQ[k]-dot*Q[k])/len;
    // camera space position: through the mean and through J
    F j00=0,j02=0,j11=0,j12=0; for(int k=0;k<3;k++){j00+=dA[k]*B[k];j02+=dA[k]*B[6+k];j11+=dA[3+k]*B[3+k];j12+=dA[3+k]*B[6+k];}
    F gX[3]; gX[0]=g[0]*fx*iz-j02*fx*iz*iz; gX[1]=g[1]*fy*iz-j12*fy*iz*iz; gX[2]=-(g[0]*fx*X[0]+g[1]*fy*X[1])*iz*iz-(j00*fx+j11*fy)*iz*iz+2*(j02*fx*X[0]+j12*fy*X[1])*iz*iz*iz;
    // colour, view direction
    F dir[3]={x[0]-cc[0],x[1]-cc[1],x[2]-cc[2]}; F l=1/std::sqrt(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]); for(F&k:dir)k*=l; F y[9]; sh(dir,y); F gd[9][3]; dsh(dir,gd); F dd[3]={0,0,0};
    for(int k=0;k<3;k++){ F gk=e.col[k]>0?g[6+k]:0; for(int jn=0;jn<NS;jn++){gh[27*i+3*jn+k]=gk*y[jn]; for(int r=0;r<3;r++)dd[r]+=gk*h[27*i+3*jn+k]*gd[jn][r];} } F dt=dd[0]*dir[0]+dd[1]*dir[1]+dd[2]*dir[2]; F gdir[3]; for(int r=0;r<3;r++)gdir[r]=(dd[r]-dt*dir[r])*l;
    for(int k=0;k<3;k++)gp[3*i+k]=R[k]*gX[0]+R[3+k]*gX[1]+R[6+k]*gX[2]+gdir[k]; go[i]=g[5];
    for(int k=0;k<3;k++)gt[k]+=gX[k]; gr[0]+=X[1]*gX[2]-X[2]*gX[1]; gr[1]+=X[2]*gX[0]-X[0]*gX[2]; gr[2]+=X[0]*gX[1]-X[1]*gX[0]; }
  for(int k=0;k<3;k++){gpose[k]=gr[k];gpose[3+k]=gt[k];}
}
void adam(size_t n,F*x,const F*g,F*m,F*v,F lr,int t){ const F b1=.9f,b2=.999f ; F c1=1/(1-std::pow(b1,t)),c2=1/(1-std::pow(b2,t));
  #pragma omp parallel for schedule(static)
  for(size_t i=0;i<n;i++){ m[i]=b1*m[i]+(1-b1)*g[i]; v[i]=b2*v[i]+(1-b2)*g[i]*g[i]; x[i]-=lr*m[i]*c1/std::sqrt(v[i]*c2+1e-26f);} }
}
// Where each triangle lands: nearest triangle per pixel, by exact edge functions. V 3nv (world), F 3nf, K fx fy cx cy, W R9 t3. face: -1 where nothing is drawn; bary: weights of corners 1 and 2.
extern "C" void raster(int nv,const double*V,int nf,const int*F_,const double*K,const double*W,int w,int H,int solid,int*face,float*depth,float*bary){
  std::vector<double> X(3*(size_t)nv); for(int i=0;i<nv;i++)for(int k=0;k<3;k++)X[3*i+k]=W[3*k]*V[3*i]+W[3*k+1]*V[3*i+1]+W[3*k+2]*V[3*i+2]+W[9+k];
  for(size_t i=0;i<(size_t)w*H;i++){face[i]=-1;depth[i]=1e30f;}
  for(int f=0;f<nf;f++){ const double*a=&X[3*(size_t)F_[3*f]],*b=&X[3*(size_t)F_[3*f+1]],*c=&X[3*(size_t)F_[3*f+2]]; if(a[2]<1e-4||b[2]<1e-4||c[2]<1e-4)continue;
    double u[3]={K[0]*a[0]/a[2]+K[2],K[0]*b[0]/b[2]+K[2],K[0]*c[0]/c[2]+K[2]},v[3]={K[1]*a[1]/a[2]+K[3],K[1]*b[1]/b[2]+K[3],K[1]*c[1]/c[2]+K[3]};
    double A=(u[1]-u[0])*(v[2]-v[0])-(v[1]-v[0])*(u[2]-u[0]); if(A==0||(solid&&A>0))continue;                  // image y runs down, so a front face has negative area
    int x0=std::max(0,(int)std::ceil(std::min({u[0],u[1],u[2]}))),x1=std::min(w-1,(int)std::floor(std::max({u[0],u[1],u[2]}))),y0=std::max(0,(int)std::ceil(std::min({v[0],v[1],v[2]}))),y1=std::min(H-1,(int)std::floor(std::max({v[0],v[1],v[2]})));
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){ double p=((u[1]-x)*(v[2]-y)-(v[1]-y)*(u[2]-x))/A,q=((u[2]-x)*(v[0]-y)-(v[2]-y)*(u[0]-x))/A,r=1-p-q; if(p<0||q<0||r<0)continue;
      double iz=p/a[2]+q/b[2]+r/c[2],z=1/iz; size_t i=(size_t)y*w+x; if(z<depth[i]){depth[i]=z;face[i]=f;bary[2*i]=(q/b[2])*z;bary[2*i+1]=(r/c[2])*z;} } } }
