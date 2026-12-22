// texlib.c - tileable texture primitives (all fields wrap around in x and y).
// Build: gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC texlib.c -o libtex.so -lm
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t u32;
static inline u32 h32(u32 x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;x^=x>>16;return x;}
static inline u32 h2(int x,int y,u32 s){return h32((u32)x*0x9E3779B1U ^ h32((u32)y*0x85EBCA77U ^ h32(s*0xC2B2AE3DU+17)));}
static inline float u01(u32 h){return (h>>8)*(1.0f/16777216.0f);}
static inline int md(int a,int n){a%=n;return a<0?a+n:a;}
static inline float fade(float t){return t*t*t*(t*(t*6-15)+10);}
static inline float clampf(float x,float a,float b){return x<a?a:(x>b?b:x);}

static float GR[256][2];
__attribute__((constructor)) static void init(void){for(int i=0;i<256;i++){float a=i*6.2831853f/256;GR[i][0]=cosf(a);GR[i][1]=sinf(a);}}
static inline float grad2(int ix,int iy,float x,float y,u32 s){const float*g=GR[h2(ix,iy,s)&255];return g[0]*x+g[1]*y;}
static inline float perlin(float x,float y,int px,int py,u32 s){
  int ix=(int)floorf(x),iy=(int)floorf(y);float fx=x-ix,fy=y-iy;
  int x0=md(ix,px),x1=md(ix+1,px),y0=md(iy,py),y1=md(iy+1,py);
  float u=fade(fx),v=fade(fy);
  float a=grad2(x0,y0,fx,fy,s),b=grad2(x1,y0,fx-1,fy,s),c=grad2(x0,y1,fx,fy-1,s),d=grad2(x1,y1,fx-1,fy-1,s);
  return 1.45f*((a+(b-a)*u)+((c+(d-c)*u)-(a+(b-a)*u))*v);
}
// mode 0 plain, 1 ridged (sharp crests), 2 billow
void fbm(float*out,int W,int H,int fx,int fy,int oct,float gain,u32 seed,int mode,const float*wx,const float*wy){
  #pragma omp parallel for schedule(static)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){
    float u=(i+0.5f)/W,v=(j+0.5f)/H;size_t k=(size_t)j*W+i;
    if(wx){u+=wx[k];v+=wy[k];}
    float a=1,s=0,n=0;int px=fx,py=fy;float prev=1;
    for(int o=0;o<oct;o++){
      float p=perlin(u*px,v*py,px,py,seed+o*131);
      if(mode==1){p=1-fabsf(p)*1.6f;p=p<0?0:p*p;float q=p*prev;prev=clampf(p*1.5f,0,1);p=q;}
      else if(mode==2)p=fabsf(p)*2-0.6f;
      s+=a*p;n+=a;a*=gain;px*=2;py*=2;}
    out[k]=s/n;}
}
// Voronoi; distances in pixels. edge = exact distance to the nearest cell border.
void voronoi(float*f1,float*f2,float*edge,float*id,int W,int H,int nx,int ny,float jit,u32 seed,const float*wx,const float*wy){
  float cw=(float)W/nx,ch=(float)H/ny;
  #pragma omp parallel for schedule(static)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){
    size_t k=(size_t)j*W+i;float x=i+0.5f,y=j+0.5f;if(wx){x+=wx[k];y+=wy[k];}
    int cx=(int)floorf(x/cw),cy=(int)floorf(y/ch);
    float d1=1e9,d2=1e9,bx=0,by=0;u32 bh=0;int bi=0,bj=0;
    float PX[25],PY[25];int n=0;
    for(int b=-2;b<=2;b++)for(int a=-2;a<=2;a++){
      int gx=cx+a,gy=cy+b;u32 h=h2(md(gx,nx),md(gy,ny),seed);
      float qx=(gx+0.5f+jit*(u01(h)-0.5f))*cw-x,qy=(gy+0.5f+jit*(u01(h32(h))-0.5f))*ch-y;
      PX[n]=qx;PY[n]=qy;n++;float d=qx*qx+qy*qy;
      if(d<d1){d2=d1;d1=d;bx=qx;by=qy;bh=h;bi=a;bj=b;}else if(d<d2)d2=d;}
    if(f1)f1[k]=sqrtf(d1);
    if(f2)f2[k]=sqrtf(d2);
    if(id)id[k]=u01(h32(bh^0xabcdef));
    if(edge){float e=1e9;for(int m=0;m<25;m++){float dx=PX[m]-bx,dy=PY[m]-by,l=dx*dx+dy*dy;if(l<1e-6f)continue;l=sqrtf(l);
      float t=(0.5f*(bx+PX[m])*dx+0.5f*(by+PY[m])*dy)/l;if(t<e)e=t;}edge[k]=e;}
  }
}
// Rounded, irregular convex quads. q = n*8 floats (x0,y0,..x3,y3) in px, order: around the quad (clockwise in image coords).
// sdf (px, negative inside), id (index), lu,lv local coords -1..1
void quads(float*sdf,int*id,float*lu,float*lv,int W,int H,int n,const float*q,const float*rad,const float*wx,const float*wy,float margin){
  for(size_t k=0;k<(size_t)W*H;k++){sdf[k]=1e9f;id[k]=-1;}
  // parallel over image bands
  #pragma omp parallel for schedule(dynamic,1)
  for(int band=0;band<16;band++){
    int by0=H*band/16,by1=H*(band+1)/16;
    for(int t=0;t<n;t++){const float*p=q+8*t;
      float x0=1e9,x1=-1e9,y0=1e9,y1=-1e9,cx=0,cy=0;
      for(int c=0;c<4;c++){float X=p[2*c],Y=p[2*c+1];if(X<x0)x0=X;if(X>x1)x1=X;if(Y<y0)y0=Y;if(Y>y1)y1=Y;cx+=X/4;cy+=Y/4;}
      float hx=0.5f*(x1-x0),hy=0.5f*(y1-y0),r=rad[t];
      float ex[4],ey[4],nx[4],ny[4],L[4];
      for(int c=0;c<4;c++){int d=(c+1)&3;ex[c]=p[2*d]-p[2*c];ey[c]=p[2*d+1]-p[2*c+1];L[c]=sqrtf(ex[c]*ex[c]+ey[c]*ey[c])+1e-6f;nx[c]=ey[c]/L[c];ny[c]=-ex[c]/L[c];
        if((cx-p[2*c])*nx[c]+(cy-p[2*c+1])*ny[c]>0){nx[c]=-nx[c];ny[c]=-ny[c];}}
      int jy0=(int)floorf(y0-margin),jy1=(int)ceilf(y1+margin),jx0=(int)floorf(x0-margin),jx1=(int)ceilf(x1+margin);
      for(int jj=jy0;jj<=jy1;jj++){int j=md(jj,H);if(j<by0||j>=by1)continue;
        for(int ii=jx0;ii<=jx1;ii++){int i=md(ii,W);size_t k=(size_t)j*W+i;
          float x=ii+0.5f,y=jj+0.5f;if(wx){x+=wx[k];y+=wy[k];}
          // smooth max of half-plane distances gives rounded corners of radius ~r
          float a[4];for(int c=0;c<4;c++)a[c]=(x-p[2*c])*nx[c]+(y-p[2*c+1])*ny[c];
          float ax=a[1]>a[3]?a[1]:a[3],ay=a[0]>a[2]?a[0]:a[2];
          float ux=ax+r,uy=ay+r;float o=sqrtf((ux>0?ux*ux:0)+(uy>0?uy*uy:0));float in=ux>uy?ux:uy;
          float d=(in>0?o:in)-r;
          if(d<sdf[k]){sdf[k]=d;id[k]=t;lu[k]=(x-cx)/hx;lv[k]=(y-cy)/hy;}
        }}}}
}
// Soft capsules (tapered polyline segments). mode 0 add, 1 max, 2 keep-min. value=a*exp(-(d/r)^p)
void capsules(float*out,int W,int H,int n,const float*x0,const float*y0,const float*x1,const float*y1,const float*r0,const float*r1,const float*a0,const float*a1,int mode,float pw){
  #pragma omp parallel for schedule(dynamic,1)
  for(int band=0;band<16;band++){int by0=H*band/16,by1=H*(band+1)/16;
  for(int t=0;t<n;t++){float R=(r0[t]>r1[t]?r0[t]:r1[t])*2.6f+1;
    float X0=x0[t],Y0=y0[t],dx=x1[t]-X0,dy=y1[t]-Y0,l2=dx*dx+dy*dy+1e-9f;
    int ax=(int)floorf(fminf(X0,x1[t])-R),bx=(int)ceilf(fmaxf(X0,x1[t])+R),ay=(int)floorf(fminf(Y0,y1[t])-R),by=(int)ceilf(fmaxf(Y0,y1[t])+R);
    for(int jj=ay;jj<=by;jj++){int j=md(jj,H);if(j<by0||j>=by1)continue;for(int ii=ax;ii<=bx;ii++){
      float x=ii+0.5f-X0,y=jj+0.5f-Y0;float s=clampf((x*dx+y*dy)/l2,0,1);float qx=x-s*dx,qy=y-s*dy;float d=sqrtf(qx*qx+qy*qy);
      float r=r0[t]+(r1[t]-r0[t])*s,a=a0[t]+(a1[t]-a0[t])*s;float q=d/r;if(q>2.6f)continue;
      float v=a*expf(-powf(q,pw));size_t k=(size_t)j*W+md(ii,W);
      if(mode==0)out[k]+=v;else if(mode==1){if(v>out[k])out[k]=v;}else if(v<out[k])out[k]=v;}}}}
}
// Ellipse splats. shape value=(1-d^2)^pw ; mode 0 add, 1 max, 2 min(for negative), 3 replace;  rough = boundary irregularity
void ellipses(float*out,int W,int H,int n,const float*x,const float*y,const float*a,const float*b,const float*th,const float*amp,int mode,float pw,float rough,u32 seed){
  #pragma omp parallel for schedule(dynamic,1)
  for(int band=0;band<16;band++){int by0=H*band/16,by1=H*(band+1)/16;
  for(int t=0;t<n;t++){float R=(a[t]>b[t]?a[t]:b[t])*(1+rough)+1;float c=cosf(th[t]),s=sinf(th[t]);
    u32 h=h32(seed+t*7919);float p1=u01(h)*6.283f,p2=u01(h32(h))*6.283f,p3=u01(h32(h+5))*6.283f;
    for(int jj=(int)floorf(y[t]-R);jj<=(int)ceilf(y[t]+R);jj++){int j=md(jj,H);if(j<by0||j>=by1)continue;
      for(int ii=(int)floorf(x[t]-R);ii<=(int)ceilf(x[t]+R);ii++){
        float X=ii+0.5f-x[t],Y=jj+0.5f-y[t];float u=(X*c+Y*s)/a[t],v=(-X*s+Y*c)/b[t];float d2=u*u+v*v;
        if(rough>0&&d2>1e-6f){float g=atan2f(v,u);float m=1+rough*(0.5f*sinf(2*g+p1)+0.3f*sinf(3*g+p2)+0.25f*sinf(5*g+p3));d2/=m*m;}
        if(d2>=1)continue;float val=amp[t]*powf(1-d2,pw);size_t k=(size_t)j*W+md(ii,W);
        if(mode==0)out[k]+=val;else if(mode==1){if(val>out[k])out[k]=val;}else if(mode==2){if(val<out[k])out[k]=val;}else out[k]=val;}}}}
}
// Trowel / float strokes: circular arcs with fine parallel ridges, painted one over another.
void strokes(float*h,int W,int H,int n,const float*cx,const float*cy,const float*R,const float*a0,const float*da,const float*w,const float*alpha,float lines,u32 seed){
  #pragma omp parallel for schedule(dynamic,1)
  for(int band=0;band<16;band++){int by0=H*band/16,by1=H*(band+1)/16;
  for(int t=0;t<n;t++){u32 s=seed+t*977;
    // bounding box from sampled arc
    float x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
    for(int k=0;k<=8;k++){float a=a0[t]+da[t]*k/8;float X=cx[t]+R[t]*cosf(a),Y=cy[t]+R[t]*sinf(a);if(X<x0)x0=X;if(X>x1)x1=X;if(Y<y0)y0=Y;if(Y>y1)y1=Y;}
    float m=w[t]*0.6f+2;x0-=m;x1+=m;y0-=m;y1+=m;
    for(int jj=(int)y0;jj<=(int)y1;jj++){int j=md(jj,H);if(j<by0||j>=by1)continue;for(int ii=(int)x0;ii<=(int)x1;ii++){
      float X=ii+0.5f-cx[t],Y=jj+0.5f-cy[t];float r=sqrtf(X*X+Y*Y);float q=(r-R[t])/(0.5f*w[t]);if(fabsf(q)>=1)continue;
      float a=atan2f(Y,X)-a0[t];while(a<0)a+=6.2831853f;while(a>6.2831853f)a-=6.2831853f;float z=a/da[t];if(z>=1)continue;
      float win=clampf(z*5,0,1)*clampf((1-z)*3,0,1)*clampf((1-fabsf(q))*5,0,1);
      float L=(q*0.5f+0.5f)*lines;float along=z*3.0f;
      float g=0.55f*perlin(L,along,4096,4096,s)+0.45f*perlin(L*2.3f,along*1.5f,4096,4096,s+3);
      float ridge=0.8f*expf(-powf((fabsf(q)-0.9f)/0.09f,2)); // material squeezed out at the blade edge
      float v=g+(q>0?ridge:0.5f*ridge)-0.15f;
      size_t k=(size_t)j*W+md(ii,W);float al=alpha[t]*win;h[k]=h[k]*(1-al)+v*al;}}}}
}
// Horizon based ambient occlusion from a height field in pixel units.
void hbao(float*ao,const float*h,int W,int H,int dirs,int steps,float radius,float bias){
  #pragma omp parallel for schedule(static)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){float h0=h[(size_t)j*W+i],occ=0;
    float rot=u01(h2(i&3,j&3,9))*6.2831853f/dirs;
    for(int d=0;d<dirs;d++){float a=rot+d*6.2831853f/dirs,cx=cosf(a),sy=sinf(a),mx=bias;
      for(int s=1;s<=steps;s++){float r=radius*powf((float)s/steps,1.6f);if(r<1)r=1;int x=md(i+(int)lrintf(cx*r),W),y=md(j+(int)lrintf(sy*r),H);
        float t=(h[(size_t)y*W+x]-h0)/r;if(t>mx)mx=t;}
      float sn=mx/sqrtf(1+mx*mx);occ+=sn*sn;}
    ao[(size_t)j*W+i]=1-occ/dirs;}
}
