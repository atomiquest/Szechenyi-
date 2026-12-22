// blue.c - void-and-cluster blue noise, 4 independent 128x128 rank maps (0..255), raw RGBA to stdout file.  gcc -O3 -march=native -ffast-math -fopenmp blue.c -o blue -lm
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <stdint.h>
#include <string.h>
#define N 128
#define M (N*N)
static float K[2*N][2*N];
static inline uint64_t rn(uint64_t*s){uint64_t z=(*s+=0x9E3779B97F4A7C15ULL);z=(z^(z>>30))*0xBF58476D1CE4E5B9ULL;z=(z^(z>>27))*0x94D049BB133111EBULL;return z^(z>>31);}
static void add(float*E,int p,float s){int px=p%N,py=p/N;for(int y=0;y<N;y++){const float*k=&K[N-py+y][N-px];float*e=E+y*N;for(int x=0;x<N;x++)e[x]+=s*k[x];}}
static int ext(const float*E,const uint8_t*b,int want,int mx){int r=-1;float v=mx?-1e30f:1e30f;for(int i=0;i<M;i++)if(b[i]==want&&(mx?E[i]>v:E[i]<v)){v=E[i];r=i;}return r;}
static void vac(uint8_t*out,int st,uint64_t seed,float sig){float*E=calloc(M,4),*E1=malloc(M*4);uint8_t*b=calloc(M,1),*b1=malloc(M);int*rk=malloc(M*4);uint64_t s=seed;
  for(int i=0;i<M;i++)E[i]=1e-6f*(rn(&s)&1023)/1023.f;int n1=M/10;for(int c=0;c<n1;){int p=rn(&s)%M;if(!b[p]){b[p]=1;add(E,p,1);c++;}}
  for(int it=0;it<20000;it++){int c=ext(E,b,1,1);b[c]=0;add(E,c,-1);int v=ext(E,b,0,0);b[v]=1;add(E,v,1);if(v==c)break;}
  memcpy(b1,b,M);memcpy(E1,E,M*4);
  for(int r=n1-1;r>=0;r--){int c=ext(E,b,1,1);b[c]=0;add(E,c,-1);rk[c]=r;}
  memcpy(b,b1,M);memcpy(E,E1,M*4);
  for(int r=n1;r<M;r++){int v=ext(E,b,0,0);b[v]=1;add(E,v,1);rk[v]=r;}   // largest void; past half this equals the tightest cluster of zeros
  for(int i=0;i<M;i++)out[i*st]=rk[i]*256/M;free(E);free(E1);free(b);free(b1);free(rk);}
int main(int c,char**a){float sig=1.9f;for(int y=0;y<2*N;y++)for(int x=0;x<2*N;x++){int dx=abs(x-N),dy=abs(y-N);dx=dx>N/2?N-dx:dx;dy=dy>N/2?N-dy:dy;K[y][x]=expf(-(dx*dx+dy*dy)/(2*sig*sig));}
  uint8_t*o=malloc(M*4);
  #pragma omp parallel for schedule(dynamic,1)
  for(int k=0;k<4;k++)vac(o+k,4,1234567+k*7919,sig);
  FILE*f=fopen(a[1],"wb");fwrite(o,1,M*4,f);fclose(f);}
