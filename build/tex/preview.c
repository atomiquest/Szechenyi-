// preview.c - tiny path-free PBR preview: a tiled plane lit by point lamps (GGX + Lambert). usage through preview.py
#include <math.h>
#include <stdlib.h>
#include <string.h>
static inline float cl(float x,float a,float b){return x<a?a:(x>b?b:x);}
static inline void smp(const float*t,int N,int ch,float u,float v,float*o){ // bilinear, wrap, row0 = top
  float x=u*N-0.5f,y=(1-v)*N-0.5f;int ix=(int)floorf(x),iy=(int)floorf(y);float fx=x-ix,fy=y-iy;
  int x0=((ix%N)+N)%N,x1=(x0+1)%N,y0=((iy%N)+N)%N,y1=(y0+1)%N;
  for(int c=0;c<ch;c++){float a=t[((size_t)y0*N+x0)*ch+c],b=t[((size_t)y0*N+x1)*ch+c],d=t[((size_t)y1*N+x0)*ch+c],e=t[((size_t)y1*N+x1)*ch+c];
    o[c]=(a*(1-fx)+b*fx)*(1-fy)+(d*(1-fx)+e*fx)*fy;}
}
// plane z=0, x right, y up(v), viewer at eye. lights: nl*(x,y,z,r,g,b)
void render(float*out,int W,int H,int SS,const float*al,const float*nr,const float*orm,int N,float tile,const float*eye,const float*at,const float*upv,float fov,int nl,const float*li,const float*amb,int wetb){
  float f[3],s[3],u[3];for(int c=0;c<3;c++)f[c]=at[c]-eye[c];float l=sqrtf(f[0]*f[0]+f[1]*f[1]+f[2]*f[2]);for(int c=0;c<3;c++)f[c]/=l;
  s[0]=f[1]*upv[2]-f[2]*upv[1];s[1]=f[2]*upv[0]-f[0]*upv[2];s[2]=f[0]*upv[1]-f[1]*upv[0];l=sqrtf(s[0]*s[0]+s[1]*s[1]+s[2]*s[2]);for(int c=0;c<3;c++)s[c]/=l;
  u[0]=s[1]*f[2]-s[2]*f[1];u[1]=s[2]*f[0]-s[0]*f[2];u[2]=s[0]*f[1]-s[1]*f[0];
  float tf=tanf(fov*0.5f*0.0174533f);
  #pragma omp parallel for schedule(dynamic,4)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){float C[3]={0,0,0};
    for(int k=0;k<SS*SS;k++){float px=(i+((k%SS)+0.5f)/SS)/W*2-1,py=1-(j+((k/SS)+0.5f)/SS)/H*2;px*=tf*W/H;py*=tf;
      float d[3];for(int c=0;c<3;c++)d[c]=f[c]+s[c]*px+u[c]*py;float dl=sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);for(int c=0;c<3;c++)d[c]/=dl;
      if(d[2]>-1e-3f){C[0]+=0.004;C[1]+=0.005;C[2]+=0.008;continue;}
      float t=-eye[2]/d[2];float p[3]={eye[0]+d[0]*t,eye[1]+d[1]*t,0};
      float a[3],n[3],o[3];smp(al,N,3,p[0]/tile,p[1]/tile,a);smp(nr,N,3,p[0]/tile,p[1]/tile,n);smp(orm,N,3,p[0]/tile,p[1]/tile,o);
      l=sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]);for(int c=0;c<3;c++)n[c]/=l;
      float V[3]={-d[0],-d[1],-d[2]};float met=wetb?0:o[2],ro=cl(o[1],0.05,1),A=ro*ro,A2=A*A;
      float nv=cl(n[0]*V[0]+n[1]*V[1]+n[2]*V[2],0.02,1);
      for(int c=0;c<3;c++){float F0=0.04f*(1-met)+a[c]*met;float Fr=F0+(fmaxf(1-ro,F0)-F0)*powf(1-nv,5);
        // environment: dark sky with warm horizon
        float rz=2*nv*n[2]-V[2];float e=amb[c]*(0.35f+1.6f*expf(-fabsf(rz)*4));
        C[c]+=(a[c]*(1-met)*amb[c]+Fr*e)*o[0];}
      for(int q=0;q<nl;q++){const float*g=li+6*q;float Lv[3]={g[0]-p[0],g[1]-p[1],g[2]-p[2]};float r2=Lv[0]*Lv[0]+Lv[1]*Lv[1]+Lv[2]*Lv[2],r=sqrtf(r2);
        for(int c=0;c<3;c++)Lv[c]/=r;float nlm=n[0]*Lv[0]+n[1]*Lv[1]+n[2]*Lv[2];if(nlm<=0)continue;
        float h[3]={Lv[0]+V[0],Lv[1]+V[1],Lv[2]+V[2]};l=sqrtf(h[0]*h[0]+h[1]*h[1]+h[2]*h[2]);for(int c=0;c<3;c++)h[c]/=l;
        float nh=cl(n[0]*h[0]+n[1]*h[1]+n[2]*h[2],0,1),vh=cl(V[0]*h[0]+V[1]*h[1]+V[2]*h[2],0,1);
        float dn=nh*nh*(A2-1)+1;float D=A2/(3.14159f*dn*dn);float G=0.5f/(nlm*sqrtf(nv*nv*(1-A2)+A2)+nv*sqrtf(nlm*nlm*(1-A2)+A2)+1e-6f);
        for(int c=0;c<3;c++){float F0=0.04f*(1-met)+a[c]*met,Fr=F0+(1-F0)*powf(1-vh,5);
          C[c]+=g[3+c]/r2*nlm*(a[c]*(1-met)/3.14159f*(1-Fr)+fminf(D*G*Fr,60));}}
    }
    for(int c=0;c<3;c++)out[((size_t)j*W+i)*3+c]=C[c]/(SS*SS);}
}
