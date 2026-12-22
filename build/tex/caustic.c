// caustic.c - forward photon splatting through a periodic water surface.  slope maps in, irradiance out (mean 1)
// gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC caustic.c -o libcaustic.so -lm
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static inline uint32_t h32(uint32_t x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;x^=x>>16;return x;}
static inline float u01(uint32_t h){return (h>>8)*(1.f/16777216.f);}
static inline float bic(const float*a,int N,float x,float y){int X=floorf(x),Y=floorf(y);float fx=x-X,fy=y-Y,wx[4],wy[4];
  #define W(w,t) {float t2=t*t,t3=t2*t;w[0]=(1-3*t+3*t2-t3)/6;w[1]=(4-6*t2+3*t3)/6;w[2]=(1+3*t+3*t2-3*t3)/6;w[3]=t3/6;}
  W(wx,fx) W(wy,fy) float r=0;for(int j=0;j<4;j++){const float*p=a+(size_t)((Y+j-1)&(N-1))*N;float s=0;for(int i=0;i<4;i++)s+=wx[i]*p[(X+i-1)&(N-1)];r+=wy[j]*s;}return r;}
void caustic(float*out,const float*sx,const float*sy,const float*hh,int N,int S,float tile,float depth,float lx,float ly,float blur){
  int P=N*S;float px=N/tile;memset(out,0,(size_t)N*N*4);
  #pragma omp parallel
  {float*o=calloc((size_t)N*N,4);
   #pragma omp for schedule(dynamic,16)
   for(int j=0;j<P;j++)for(int i=0;i<P;i++){uint32_t h=h32(i*73856093u^j*19349663u);float u=(i+u01(h))/S,v=(j+u01(h32(h)))/S;
     float a=bic(sx,N,u-.5f,v-.5f),b=bic(sy,N,u-.5f,v-.5f),z=bic(hh,N,u-.5f,v-.5f);
     // incident light: nearly vertical, direction (lx,ly,-1) with a small random spread = angular size of the lamp
     float r=blur*sqrtf(u01(h32(h+1))),t=6.2831853f*u01(h32(h+2));float ix=lx+r*cosf(t),iy=ly+r*sinf(t),iz=-1,l=1/sqrtf(ix*ix+iy*iy+1);ix*=l;iy*=l;iz*=l;
     float nl=1/sqrtf(a*a+b*b+1),nx=-a*nl,ny=-b*nl,nz=nl;float e=1/1.333f,c=-(ix*nx+iy*ny+iz*nz),k=sqrtf(1-e*e*(1-c*c)),q=e*c-k;
     float tx=e*ix+q*nx,ty=e*iy+q*ny,tz=e*iz+q*nz;float s=(depth+z)/-tz;float X=u+tx*s*px-.5f,Y=v+ty*s*px-.5f;
     float rs=(e*c-k)/(e*c+k),rp=(c-e*k)/(c+e*k);float T=1-.5f*(rs*rs+rp*rp);    // Fresnel transmission
     int x=floorf(X),y=floorf(Y);float fx=X-x,fy=Y-y;int x0=x&(N-1),x1=(x+1)&(N-1);float*p0=o+(size_t)(y&(N-1))*N,*p1=o+(size_t)((y+1)&(N-1))*N;
     p0[x0]+=T*(1-fx)*(1-fy);p0[x1]+=T*fx*(1-fy);p1[x0]+=T*(1-fx)*fy;p1[x1]+=T*fx*fy;}
   #pragma omp critical
   for(size_t k=0;k<(size_t)N*N;k++)out[k]+=o[k];
   free(o);}
  double m=0;for(size_t k=0;k<(size_t)N*N;k++)m+=out[k];m/=(double)N*N;for(size_t k=0;k<(size_t)N*N;k++)out[k]/=m;
}
