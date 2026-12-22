// wx.c - weathering masks in lightmap space by ray casting.  gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC wx.c -o libwx.so -lm
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdio.h>
typedef struct {float lo[3];int a;float hi[3];int n;} Node;   // leaf: n > 0, first triangle a; inner: n = 0, children a, a+1
static Node*ND;static int nn;static int*ORD;static float*TV;static int NT;static float*CE,*LO,*HI;
static void build(int id,int b,int e,int depth){
  Node*q=&ND[id];for(int k=0;k<3;k++){q->lo[k]=1e30f;q->hi[k]=-1e30f;}float cl[3]={1e30f,1e30f,1e30f},ch[3]={-1e30f,-1e30f,-1e30f};
  for(int i=b;i<e;i++){int t=ORD[i];for(int k=0;k<3;k++){if(LO[3*t+k]<q->lo[k])q->lo[k]=LO[3*t+k];if(HI[3*t+k]>q->hi[k])q->hi[k]=HI[3*t+k];float c=CE[3*t+k];if(c<cl[k])cl[k]=c;if(c>ch[k])ch[k]=c;}}
  int n=e-b;if(n<=4||depth>40){q->a=b;q->n=n;return;}
  int bax=-1,bs=0;float bc=1e30f;
  for(int ax=0;ax<3;ax++){float w=ch[ax]-cl[ax];if(w<1e-6f)continue;float bl[16][3],bh[16][3];int c[16]={0};for(int i=0;i<16;i++)for(int k=0;k<3;k++){bl[i][k]=1e30f;bh[i][k]=-1e30f;}
    for(int i=b;i<e;i++){int t=ORD[i];int s=(int)((CE[3*t+ax]-cl[ax])/w*15.999f);c[s]++;for(int k=0;k<3;k++){if(LO[3*t+k]<bl[s][k])bl[s][k]=LO[3*t+k];if(HI[3*t+k]>bh[s][k])bh[s][k]=HI[3*t+k];}}
    float R[16];int rc=0;float l[3]={1e30f,1e30f,1e30f},h[3]={-1e30f,-1e30f,-1e30f};
    for(int i=15;i>0;i--){rc+=c[i];for(int k=0;k<3;k++){if(bl[i][k]<l[k])l[k]=bl[i][k];if(bh[i][k]>h[k])h[k]=bh[i][k];}float dx=h[0]-l[0],dy=h[1]-l[1],dz=h[2]-l[2];R[i]=rc?rc*(dx*dy+dy*dz+dz*dx):0;}
    int lc=0;for(int k=0;k<3;k++){l[k]=1e30f;h[k]=-1e30f;}
    for(int i=0;i<15;i++){lc+=c[i];for(int k=0;k<3;k++){if(bl[i][k]<l[k])l[k]=bl[i][k];if(bh[i][k]>h[k])h[k]=bh[i][k];}if(!lc||lc==n)continue;float dx=h[0]-l[0],dy=h[1]-l[1],dz=h[2]-l[2];float cost=lc*(dx*dy+dy*dz+dz*dx)+R[i+1];if(cost<bc){bc=cost;bax=ax;bs=i;}}}
  int m;if(bax<0)m=(b+e)/2;else{float w=ch[bax]-cl[bax];int i=b,j=e-1;while(i<=j){int s=(int)((CE[3*ORD[i]+bax]-cl[bax])/w*15.999f);if(s<=bs)i++;else{int t=ORD[i];ORD[i]=ORD[j];ORD[j]=t;j--;}}m=i;if(m==b||m==e)m=(b+e)/2;}
  int c=nn;nn+=2;q->a=c;q->n=0;build(c,b,m,depth+1);build(c+1,m,e,depth+1);}
void wx_build(int nt,const float*P){NT=nt;ORD=malloc(4*(size_t)nt);LO=malloc(12*(size_t)nt);HI=malloc(12*(size_t)nt);CE=malloc(12*(size_t)nt);ND=malloc(sizeof(Node)*2*(size_t)nt+64);
  for(int t=0;t<nt;t++){ORD[t]=t;for(int k=0;k<3;k++){float a=P[9*t+k],b=P[9*t+3+k],c=P[9*t+6+k];LO[3*t+k]=fminf(a,fminf(b,c));HI[3*t+k]=fmaxf(a,fmaxf(b,c));CE[3*t+k]=.5f*(LO[3*t+k]+HI[3*t+k]);}}
  nn=1;build(0,0,nt,0);TV=malloc(36*(size_t)nt);for(int i=0;i<nt;i++){int t=ORD[i];const float*p=P+9*t;float*o=TV+9*i;for(int k=0;k<3;k++){o[k]=p[k];o[3+k]=p[3+k]-p[k];o[6+k]=p[6+k]-p[k];}}
  free(LO);free(HI);free(CE);}
// nearest hit distance (tmax if none)
static float trace(const float*o,const float*d,float tmax){
  float id[3];for(int k=0;k<3;k++)id[k]=1.f/(fabsf(d[k])<1e-9f?(d[k]<0?-1e-9f:1e-9f):d[k]);int st[64],sp=0;st[sp++]=0;
  while(sp){Node*q=&ND[st[--sp]];float t0=0,t1=tmax;for(int k=0;k<3;k++){float a=(q->lo[k]-o[k])*id[k],b=(q->hi[k]-o[k])*id[k];float mn=a<b?a:b,mx=a<b?b:a;if(mn>t0)t0=mn;if(mx<t1)t1=mx;}if(t0>t1)continue;
    if(q->n){for(int i=q->a;i<q->a+q->n;i++){const float*v=TV+9*i,*e1=v+3,*e2=v+6;float px=d[1]*e2[2]-d[2]*e2[1],py=d[2]*e2[0]-d[0]*e2[2],pz=d[0]*e2[1]-d[1]*e2[0];float det=e1[0]*px+e1[1]*py+e1[2]*pz;if(fabsf(det)<1e-12f)continue;float inv=1/det;
        float tx=o[0]-v[0],ty=o[1]-v[1],tz=o[2]-v[2];float u=(tx*px+ty*py+tz*pz)*inv;if(u<0||u>1)continue;float qx=ty*e1[2]-tz*e1[1],qy=tz*e1[0]-tx*e1[2],qz=tx*e1[1]-ty*e1[0];float w=(d[0]*qx+d[1]*qy+d[2]*qz)*inv;if(w<0||u+w>1)continue;float t=(e2[0]*qx+e2[1]*qy+e2[2]*qz)*inv;if(t>1e-4f&&t<tmax)tmax=t;}}
    else{Node*l=&ND[q->a];int ax=0;float w=0;for(int k=0;k<3;k++){float c=fabsf((l[0].lo[k]+l[0].hi[k])-(l[1].lo[k]+l[1].hi[k]));if(c>w){w=c;ax=k;}}int first=((l[0].lo[ax]+l[0].hi[ax])<(l[1].lo[ax]+l[1].hi[ax]))==(d[ax]>0)?0:1;st[sp++]=q->a+1-first;st[sp++]=q->a+first;}}
  return tmax;}
static inline uint32_t h32(uint32_t x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;x^=x>>16;return x;}
static inline float u01(uint32_t h){return (h>>8)*(1.f/16777216.f);}
// rasterise UV1 triangles; for every texel remember triangle and barycentrics (thin islands are caught within .75 texel)
void wx_raster(int nt,const float*UV,int W,int*tri,float*bary){float*dist=malloc(4*(size_t)W*W);for(size_t i=0;i<(size_t)W*W;i++){dist[i]=1e9f;tri[i]=-1;}
  for(int t=0;t<nt;t++){float x[3],y[3];for(int k=0;k<3;k++){x[k]=UV[6*t+2*k]*W;y[k]=UV[6*t+2*k+1]*W;}
    float det=(x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0]);if(fabsf(det)<1e-9f)continue;
    int x0=(int)floorf(fminf(x[0],fminf(x[1],x[2]))-1),x1=(int)ceilf(fmaxf(x[0],fmaxf(x[1],x[2]))+1),y0=(int)floorf(fminf(y[0],fminf(y[1],y[2]))-1),y1=(int)ceilf(fmaxf(y[0],fmaxf(y[1],y[2]))+1);
    if(x0<0)x0=0;if(y0<0)y0=0;if(x1>W-1)x1=W-1;if(y1>W-1)y1=W-1;
    for(int j=y0;j<=y1;j++)for(int i=x0;i<=x1;i++){float px=i+.5f,py=j+.5f;float b=((px-x[0])*(y[2]-y[0])-(x[2]-x[0])*(py-y[0]))/det,c=((x[1]-x[0])*(py-y[0])-(px-x[0])*(y[1]-y[0]))/det,a=1-b-c;float d=0;
      if(a<0||b<0||c<0){float best=1e9f,bb=0,bc=0;for(int e=0;e<3;e++){int f=(e+1)%3;float ex=x[f]-x[e],ey=y[f]-y[e];float s=((px-x[e])*ex+(py-y[e])*ey)/(ex*ex+ey*ey+1e-12f);s=s<0?0:s>1?1:s;float qx=x[e]+s*ex-px,qy=y[e]+s*ey-py,dd=sqrtf(qx*qx+qy*qy);if(dd<best){best=dd;float w[3]={0,0,0};w[e]=1-s;w[f]=s;bb=w[1];bc=w[2];}}d=best;b=bb;c=bc;if(d>.75f)continue;}
      size_t k=(size_t)j*W+i;if(d<dist[k]){dist[k]=d;tri[k]=t;bary[2*k]=b;bary[2*k+1]=c;}}}
  free(dist);}
// out: cavity, drip, sheltered (0..1 each)
void wx_masks(const float*P,const float*N,int W,const int*tri,const float*bary,int na,float rad,float*cav,float*drip,float*shel){
  #pragma omp parallel for schedule(dynamic,8)
  for(int j=0;j<W;j++)for(int i=0;i<W;i++){size_t k=(size_t)j*W+i;int t=tri[k];cav[k]=drip[k]=shel[k]=0;if(t<0)continue;float b=bary[2*k],c=bary[2*k+1],a=1-b-c;float p[3],n[3];
    for(int q=0;q<3;q++){p[q]=a*P[9*t+q]+b*P[9*t+3+q]+c*P[9*t+6+q];n[q]=a*N[9*t+q]+b*N[9*t+3+q]+c*N[9*t+6+q];}float l=sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2])+1e-9f;for(int q=0;q<3;q++)n[q]/=l;
    // geometric normal for offsets
    float s=n[2]>=0?1:-1,A=-1/(s+n[2]),B=n[0]*n[1]*A;float T[3]={1+s*n[0]*n[0]*A,s*B,-s*n[0]},V[3]={B,s+n[1]*n[1]*A,-n[1]};
    float o[3]={p[0]+n[0]*.006f,p[1]+n[1]*.006f,p[2]+n[2]*.006f};uint32_t h=h32((uint32_t)k*2654435761u);float occ=0;float r0=u01(h),r1=u01(h32(h));
    for(int q=0;q<na;q++){float u=(q+r0)/na,ph=6.2831853f*fmodf(q*.61803399f+r1,1.f),r=sqrtf(u),z=sqrtf(1-u);float d[3];for(int m=0;m<3;m++)d[m]=T[m]*r*cosf(ph)+V[m]*r*sinf(ph)+n[m]*z;float tt=trace(o,d,rad);occ+=1-tt/rad;}
    cav[k]=occ/na;
    if(fabsf(n[1])<.75f){ // steep face: which ledge above lets water down on it?
      float hl=sqrtf(n[0]*n[0]+n[2]*n[2])+1e-6f,hx=n[0]/hl,hz=n[2]/hl;const float off[5]={.012f,.035f,.08f,.17f,.42f};float dmin=9;int prot=0;float up[3]={0,1,0};
      for(int q=0;q<5;q++){float jx=(u01(h32(h+q*7+1))-.5f)*.05f;float oo[3]={p[0]+hx*off[q]-hz*jx,p[1]+.004f,p[2]+hz*off[q]+hx*jx};float tt=trace(oo,up,3.2f);if(q<4){if(tt<dmin){dmin=tt;}if(tt<3.1f)prot=q+1;}else if(tt<3.1f)shel[k]=1-tt/3.2f;}
      float dr=prot?expf(-dmin/.75f)*(.75f+.25f*(prot>1)):0;drip[k]=dr;}
  }}
