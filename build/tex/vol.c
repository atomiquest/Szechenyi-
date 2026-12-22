// vol.c - tileable 3D noise volumes for raymarched steam.  gcc -O3 -march=native -ffast-math -fopenmp vol.c -o vol -lm ; ./vol outdir
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t u32;
static inline u32 h32(u32 x){x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;x^=x>>16;return x;}
static inline u32 h3(int x,int y,int z,u32 s){return h32((u32)x*0x9E3779B1U^h32((u32)y*0x85EBCA77U^h32((u32)z*0xC2B2AE3DU^h32(s+77))));}
static inline float u01(u32 h){return (h>>8)*(1.f/16777216.f);}
static inline int md(int a,int n){a%=n;return a<0?a+n:a;}
static inline float fd(float t){return t*t*t*(t*(t*6-15)+10);}
static inline float cl(float x){return x<0?0:x>1?1:x;}
static float gr(u32 h,float x,float y,float z){ // random unit gradient
  float c=2*u01(h)-1,a=6.2831853f*u01(h32(h)),s=sqrtf(1-c*c);return x*s*cosf(a)+y*s*sinf(a)+z*c;}
static float perlin(float x,float y,float z,int p,u32 s){ // period p, input in cells
  int X=floorf(x),Y=floorf(y),Z=floorf(z);float fx=x-X,fy=y-Y,fz=z-Z,r=0;float w[3][2]={{1-fd(fx),fd(fx)},{1-fd(fy),fd(fy)},{1-fd(fz),fd(fz)}};
  for(int k=0;k<8;k++){int a=k&1,b=k>>1&1,c=k>>2;r+=w[0][a]*w[1][b]*w[2][c]*gr(h3(md(X+a,p),md(Y+b,p),md(Z+c,p),s),fx-a,fy-b,fz-c);}
  return r*1.5f;}
static float worley(float x,float y,float z,int p,u32 s){ // 1 at the feature point, 0 far away (billows)
  int X=floorf(x),Y=floorf(y),Z=floorf(z);float d=9;
  for(int c=-1;c<=1;c++)for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){u32 h=h3(md(X+a,p),md(Y+b,p),md(Z+c,p),s);
    float qx=X+a+u01(h)-x,qy=Y+b+u01(h32(h))-y,qz=Z+c+u01(h32(h^0x5bd1e995))-z;float e=qx*qx+qy*qy+qz*qz;if(e<d)d=e;}
  return 1-cl(sqrtf(d));}
static float wfbm(float u,float v,float w,int f,int o,float g,u32 s){float a=1,n=0,r=0;for(int i=0;i<o;i++){r+=a*worley(u*f,v*f,w*f,f,s+i*13);n+=a;a*=g;f*=2;}return r/n;}
static float pfbm(float u,float v,float w,int f,int o,float g,u32 s){float a=1,n=0,r=0;for(int i=0;i<o;i++){r+=a*perlin(u*f,v*f,w*f,f,s+i*13);n+=a;a*=g;f*=2;}return r/n;}
static int cmp(const void*a,const void*b){float x=*(float*)a,y=*(float*)b;return x<y?-1:x>y;}
// stretch to 0..255 (0.1 % clipped at each end) then a gamma that puts the mean at 0.5
static void quant(const float*f,int n,uint8_t*o,int st){float*t=malloc(n*4);memcpy(t,f,n*4);qsort(t,n,4,cmp);float lo=t[n/1000],hi=t[n-1-n/1000];free(t);
  double g0=.2,g1=5;for(int it=0;it<40;it++){double g=.5*(g0+g1),m=0;for(int i=0;i<n;i+=3)m+=pow(cl((f[i]-lo)/(hi-lo)),g);m/=(n+2)/3;if(m>.5)g0=g;else g1=g;}
  double m=0,v=0;for(int i=0;i<n;i++){float x=powf(cl((f[i]-lo)/(hi-lo)),.5f*(g0+g1));int q=(int)(x*255+u01(h32(i*31+st)));if(q>255)q=255;o[i*st]=q;m+=q;v+=q*q;}m/=n;printf("  gamma %.2f mean %.1f std %.1f\n",.5*(g0+g1),m,sqrt(v/n-m*m));}
int main(int c,char**a){char P[512];
  {int N=64,n=N*N*N;float*f[4];for(int k=0;k<4;k++)f[k]=malloc(n*4);uint8_t*o=malloc(n*4);
  #pragma omp parallel for schedule(dynamic,1)
  for(int z=0;z<N;z++)for(int y=0;y<N;y++)for(int x=0;x<N;x++){int i=(z*N+y)*N+x;float u=(x+.5f)/N,v=(y+.5f)/N,w=(z+.5f)/N;
    float wl=wfbm(u,v,w,4,3,.45f,11);float p=cl(.5f+.62f*pfbm(u,v,w,3,4,.55f,1));  // Perlin eroded by inverted Worley = cauliflower billows
    float lo=1-wl;lo=lo*.72f;f[0][i]=(p-lo)/(1-lo)*.75f+.35f*wl;
    f[1][i]=wfbm(u,v,w,8,3,.42f,101);
    f[2][i]=wfbm(u,v,w,16,2,.40f,201);
    // curl-advected ridged noise: long thin torn wisps
    float qx=u,qy=v,qz=w;const float e=.5f/64;
    for(int s=0;s<3;s++){float fq=3,amp=.024f;
      #define A(k,dx,dy,dz) perlin((qx+dx)*fq,(qy+dy)*fq,(qz+dz)*fq,3,301+k)
      float dA3y=A(3,0,e,0)-A(3,0,-e,0),dA2z=A(2,0,0,e)-A(2,0,0,-e),dA1z=A(1,0,0,e)-A(1,0,0,-e),dA3x=A(3,e,0,0)-A(3,-e,0,0),dA2x=A(2,e,0,0)-A(2,-e,0,0),dA1y=A(1,0,e,0)-A(1,0,-e,0);
      float k=amp/(2*e*fq);qx+=k*(dA3y-dA2z);qy+=k*(dA1z-dA3x);qz+=k*(dA2x-dA1y);}
    float r=0,am=1,nn=0,pr=1;int F=4;for(int k=0;k<4;k++){float t=expf(-3.6f*fabsf(perlin(qx*F,qy*F,qz*F,F,401+k*7)));t*=.35f+.65f*pr;pr=t;r+=am*t;nn+=am;am*=.62f;F*=2;if(F>32)break;}
    f[3][i]=r/nn;}
  for(int k=0;k<4;k++)quant(f[k],n,o+k,4);
  sprintf(P,"%s/noise3d.bin",a[1]);FILE*g=fopen(P,"wb");fwrite(o,1,n*4,g);fclose(g);}
  {int N=32,n=N*N*N;float*f=malloc(n*4);uint8_t*o=malloc(n);
  #pragma omp parallel for schedule(dynamic,1)
  for(int z=0;z<N;z++)for(int y=0;y<N;y++)for(int x=0;x<N;x++){float u=(x+.5f)/N,v=(y+.5f)/N,w=(z+.5f)/N;f[(z*N+y)*N+x]=wfbm(u,v,w,4,3,.55f,901);}
  quant(f,n,o,1);sprintf(P,"%s/noise3d_hi.bin",a[1]);FILE*g=fopen(P,"wb");fwrite(o,1,n,g);fclose(g);}
}
