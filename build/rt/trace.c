// Test bench: the traversal of site/js/rt/trace.glsl.js written in C on the same texels. Checks it against brute force and
// counts what a ray costs.   trace place.bin tex.bin [width=320] [brute=400]     or, after GAP=1 node scene.mjs:   trace place.bin tex.bin gap gap.bin gap.txt
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#define W2 11
typedef struct { float x, y, z; } V3;
static uint32_t *D, OT, OC, OV, NT, NN; static int STK;
static void load(const char *n){ FILE *f = fopen(n, "rb"); uint32_t h[8]; if (!f || fread(h, 4, 8, f) != 8) exit(1); size_t k = (size_t)h[0] * h[1] * 4; D = malloc(k * 4); if (fread(D, 4, k, f) != k) exit(2); fclose(f); OT = h[2]; OC = h[3]; OV = h[4]; NT = h[5]; NN = h[6]; STK = h[7]; }
static float U = 0.002f; static V3 G0; static float *PL; static int eyes, spots, airN;    // place.bin (scene.mjs)
static inline V3 v3(float x, float y, float z){ V3 v = { x, y, z }; return v; }
static inline V3 add(V3 a, V3 b){ return v3(a.x+b.x, a.y+b.y, a.z+b.z); } static inline V3 sub(V3 a, V3 b){ return v3(a.x-b.x, a.y-b.y, a.z-b.z); }
static inline V3 mul(V3 a, float s){ return v3(a.x*s, a.y*s, a.z*s); } static inline float dot(V3 a, V3 b){ return a.x*b.x + a.y*b.y + a.z*b.z; }
static inline V3 cross(V3 a, V3 b){ return v3(a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x); } static inline V3 norm(V3 a){ return mul(a, 1.0f / sqrtf(dot(a, a) + 1e-20f)); }
static inline uint32_t *tx(uint32_t i){ return D + 4 * ((((i >> (2 + W2)) << 2 | (i & 3)) << W2) + ((i >> 2) & ((1 << W2) - 1))); }
static long visits, tests, rays, maxsp, hits, wasted; static int cullPop = 1, sortAny = 0;
#define MIN(a,b) ((a)<(b)?(a):(b))
#define MAX(a,b) ((a)>(b)?(a):(b))
static inline float sgn0(float x){ return fabsf(x) < 1e-7f ? (x < 0 ? -1e-7f : 1e-7f) : x; }

static inline int tri(uint32_t *t, V3 o, V3 d, float tmax, float *th, float *u, float *v){
  V3 a = v3(t[0] & 65535, t[0] >> 16, t[1] & 65535), e = v3((float)((t[1] >> 16) & 8191) - 4096, (float)(t[2] & 8191) - 4096, (float)((t[2] >> 13) & 8191) - 4096);
  V3 f = v3((float)((t[1] >> 29) | ((t[2] >> 26) << 3) | (((t[3] >> 26) & 15) << 9)) - 4096, (float)(t[3] & 8191) - 4096, (float)((t[3] >> 13) & 8191) - 4096);
  V3 s = sub(o, a), p = cross(d, f), q = cross(s, e); float det = dot(e, p), inv = 1.0f / det, uu = dot(s, p) * inv, vv = dot(d, q) * inv, tt = dot(f, q) * inv;
  const float E = 2e-5f;
  if (uu >= -E && vv >= -E && uu + vv <= 1 + E && tt > 0 && tt < tmax && fabsf(det) > 0){ *th = tt; *u = uu; *v = vv; return 1; } return 0;
}
// returns triangle + 1
static uint32_t trav(V3 ro, V3 rd, float tmax, int any, float *tOut, float *bu, float *bv){
  V3 o = mul(sub(ro, G0), 1 / U), d = mul(v3(sgn0(rd.x), sgn0(rd.y), sgn0(rd.z)), 1 / U), k = v3(1/d.x, 1/d.y, 1/d.z), b = v3(-o.x*k.x, -o.y*k.y, -o.z*k.z);
  uint32_t st[64], cur = 0, hit = 0; float sd[64]; int sp = 0; rays++;
  for (;;){
    if (cur < 0x80000000u){ visits++;
      uint32_t *A = tx(cur), *B = tx(cur + 1); float ta, tb; int ha, hb;
      #define BOX(A,tn,h) { float x0 = (A[0]&65535)*k.x+b.x, y0 = (A[1]&65535)*k.y+b.y, z0 = (A[2]&65535)*k.z+b.z, x1 = (A[0]>>16)*k.x+b.x, y1 = (A[1]>>16)*k.y+b.y, z1 = (A[2]>>16)*k.z+b.z; \
        tn = MAX(MAX(MIN(x0,x1), MIN(y0,y1)), MAX(MIN(z0,z1), 0.0f)); float tf = MIN(MIN(MAX(x0,x1), MAX(y0,y1)), MIN(MAX(z0,z1), tmax)); h = tn <= tf * 1.0000005f; }
      BOX(A, ta, ha) BOX(B, tb, hb)
      if (ha && hb){ int s = any && !sortAny ? 0 : tb < ta; st[sp] = s ? A[3] : B[3]; sd[sp++] = s ? ta : tb; if (sp > maxsp) maxsp = sp; cur = s ? B[3] : A[3]; continue; }
      if (ha || hb){ cur = ha ? A[3] : B[3]; continue; }
    } else {
      uint32_t i = cur & 0x0fffffff, *t = tx(i); float th, u, v; tests++;
      if (!(any && (t[3] >> 30 & 1)) && tri(t, o, d, tmax, &th, &u, &v)){ tmax = th; hit = i - OT + 1; *bu = u; *bv = v; if (any) break; }
      if (cur & 0x30000000u){ cur -= 0x0fffffffu; continue; }
    }
    int go = 0; while (sp > 0){ cur = st[--sp]; if (!cullPop || any || sd[sp] < tmax){ go = 1; break; } wasted++; } if (!go) break;
  }
  *tOut = tmax; if (hit) hits++; return hit;
}
static uint32_t brute(V3 ro, V3 rd, float tmax, float *tOut){ V3 o = mul(sub(ro, G0), 1 / U), d = mul(v3(sgn0(rd.x), sgn0(rd.y), sgn0(rd.z)), 1 / U); uint32_t h = 0; float t, u, v; for (uint32_t i = 0; i < NT; i++) if (tri(tx(OT + i), o, d, tmax, &t, &u, &v)){ tmax = t; h = i + 1; } *tOut = tmax; return h; }
static V3 gn(uint32_t i, V3 rd){ uint32_t *t = tx(OT + i); V3 e = v3((float)((t[1] >> 16) & 8191) - 4096, (float)(t[2] & 8191) - 4096, (float)((t[2] >> 13) & 8191) - 4096), f = v3((float)((t[1] >> 29) | ((t[2] >> 26) << 3) | (((t[3] >> 26) & 15) << 9)) - 4096, (float)(t[3] & 8191) - 4096, (float)((t[3] >> 13) & 8191) - 4096); V3 n = norm(cross(e, f)); return dot(n, rd) > 0 ? mul(n, -1) : n; }
static uint32_t rs = 7; static float rnd(){ rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return (rs >> 8) * (1.0f / 16777216); }
static V3 cosdir(V3 n){ float a = 6.2831853f * rnd(), r = sqrtf(rnd()); V3 t = norm(fabsf(n.y) < 0.9f ? cross(v3(0,1,0), n) : cross(v3(1,0,0), n)), s = cross(n, t); return norm(add(add(mul(t, r * cosf(a)), mul(s, r * sinf(a))), mul(n, sqrtf(MAX(0, 1 - r * r))))); }
static void report(const char *n){ if (rays) printf("  %-22s %8ld rays  %5.1f visits  %4.1f tests  %5.1f loop steps  %4.0f%% hit  stack %ld\n", n, rays, (double)visits / rays, (double)tests / rays, (double)(visits + tests) / rays, 100.0 * hits / rays, maxsp); visits = tests = rays = hits = maxsp = wasted = 0; }
static struct { V3 p, d; float half, near, far; } SP[16];
// gap: how far the traced surface stands in front of (+) or behind (-) the drawn one, along the normal of the drawn one
static int cmpf(const void *a, const void *b){ float x = *(const float*)a, y = *(const float*)b; return x < y ? -1 : x > y; }
static void gap(const char *file, const char *names){
  FILE *f = fopen(file, "rb"), *g = fopen(names, "r"); fseek(f, 0, SEEK_END); long n = ftell(f) / 28; rewind(f); float *s = malloc(n * 28), *front = malloc(n * 4), *q = malloc(n * 4); if (fread(s, 28, n, f) != n) return; char line[200]; long i = 0; int li = 0;
  float *all[2] = { malloc(n * 4), malloc(n * 4) }; long an[2] = { 0, 0 }; printf("%-44s samples  lost   behind 99%%   in front: 95%%   99%%  99.9%%   max (mm)\n", "traced surface against drawn surface");
  while (fgets(line, 200, g)){ line[strcspn(line, "\n")] = 0; long m = 0, lost = 0, tot = 0; for (; i < n && (int)s[i*7+6] == li; i++){ float *p = s + i * 7; V3 P = v3(p[0], p[1], p[2]), N = v3(p[3], p[4], p[5]); float best = 1e9f, at = 0.10f; tot++;
      for (int k = 0; k < 12; k++){ float t, a, b; uint32_t h = trav(add(P, mul(N, at)), mul(N, -1), at + 0.10f, 0, &t, &a, &b); if (!h) break; float o = at - t; V3 e = gn(h - 1, mul(N, -1)); if (fabsf(dot(e, N)) > 0.7f && fabsf(o) < fabsf(best)) best = o; at = o - 1e-4f; }
      if (best > 1){ lost++; continue; } q[m++] = best; int far = P.y > 9.2f || fabsf(P.z) > 34; all[far][an[far]++] = best; }
    li++; if (!m) continue; qsort(q, m, 4, cmpf); printf("%-44s %7ld  %3.0f%%   %8.1f   %12.1f %6.1f %7.1f %6.1f\n", line, tot, 100.0 * lost / tot, -1e3 * q[m/100], 1e3 * q[(long)(m*.95)], 1e3 * q[(long)(m*.99)], 1e3 * q[(long)(m*.999)], 1e3 * q[m-1]); }
  for (int k = 0; k < 2; k++){ float *a = all[k]; long m = an[k]; if (!m) continue; qsort(a, m, 4, cmpf); printf("%-44s %7ld         %8.1f   %12.1f %6.1f %7.1f %6.1f\n", k ? "ALL above 9.2 m or beyond |z| 34" : "ALL near parts", m, -1e3 * a[m/100], 1e3 * a[(long)(m*.95)], 1e3 * a[(long)(m*.99)], 1e3 * a[(long)(m*.999)], 1e3 * a[m-1]); }
}
int main(int c, char **v){
  { FILE *f = fopen(v[1], "rb"); float h[8]; if (!f || fread(h, 4, 8, f) != 8) return 1; G0 = v3(h[0], h[1], h[2]); U = h[3]; eyes = h[5]; spots = h[6]; airN = h[7]; int n = eyes * 6 + spots * 9 + airN * 3; PL = malloc(n * 4); if (fread(PL, 4, n, f) != n) return 1; fclose(f);
    for (int i = 0; i < spots; i++){ float *q = PL + eyes * 6 + i * 9; SP[i].p = v3(q[0], q[1], q[2]); SP[i].d = v3(q[3], q[4], q[5]); SP[i].half = q[6]; SP[i].near = q[7]; SP[i].far = q[8]; } c--; v++; }
  float *AIR = PL + eyes * 6 + spots * 9; load(v[1]);
  if (c > 3 && !strcmp(v[2], "cmp")){                // does any ray from the courtyard notice that triangles are missing?
    int n = 400000, bad = 0, lost = 0; static V3 o[400000], d[400000]; static float t[2][400000]; static uint8_t fr[400000]; for (int i = 0; i < n; i++){ float *q = AIR + 3 * (int)(rnd() * airN); o[i] = v3(q[0], i % 4 ? 0.2f + 2.6f * rnd() : 11 * rnd(), q[2]); d[i] = norm(v3(rnd() - .5f, (rnd() - .35f) * .8f, rnd() - .5f)); }
    for (int k = 0; k < 2; k++){ if (k) load(v[3]); for (int i = 0; i < n; i++){ float a, b; uint32_t h = trav(o[i], d[i], 500, 0, &t[k][i], &a, &b); if (!h) t[k][i] = 500; else if (k){ uint32_t *q = tx(OT + h - 1); V3 e = v3((float)((q[1] >> 16) & 8191) - 4096, (float)(q[2] & 8191) - 4096, (float)((q[2] >> 13) & 8191) - 4096), g = v3((float)((q[1] >> 29) | ((q[2] >> 26) << 3) | (((q[3] >> 26) & 15) << 9)) - 4096, (float)(q[3] & 8191) - 4096, (float)((q[3] >> 13) & 8191) - 4096); fr[i] = dot(cross(e, g), d[i]) < 0; } } }
    for (int i = 0; i < n; i++) if (fr[i] && o[i].y + d[i].y * t[1][i] > -0.16f && fabsf(t[0][i] - t[1][i]) > 0.02f){ bad++; if (bad <= 8 && getenv("SHOW")) printf("  from %.1f %.1f %.1f to %.1f %.1f %.1f, now %.1f m instead of %.1f\n", o[i].x, o[i].y, o[i].z, o[i].x + d[i].x * t[1][i], o[i].y + d[i].y * t[1][i], o[i].z + d[i].z * t[1][i], t[0][i], t[1][i]); if (t[0][i] >= 500) lost++; } printf("culling check: %d of %d rays miss a front face of the complete scene (%.3f%%), %d of them see the sky instead\n", bad, n, 100.0 * bad / n, lost); return bad > n / 2000; }
  if (c > 4 && !strcmp(v[2], "gap")){ gap(v[3], v[4]); return 0; }
  int W = c > 2 ? atoi(v[2]) : 320, H = W * 9 / 16, B = c > 3 ? atoi(v[3]) : 400; if (c > 4) cullPop = atoi(v[4]); if (c > 5) sortAny = atoi(v[5]);
  int bad = 0; for (int i = 0; i < B; i++){ V3 o = v3((rnd()-.5f)*100, rnd()*9, (rnd()-.5f)*50), d = norm(v3(rnd()-.5f, rnd()-.5f, rnd()-.5f)); if (i % 5 == 0) d = v3(i%2 ? 1 : -1, 0, 0); if (i % 7 == 0) d.y = 0; float a, b, x, y; uint32_t p = trav(o, d, 1e4f, 0, &a, &x, &y), q = brute(o, d, 1e4f, &b); if ((p == 0) != (q == 0) || (p && fabsf(a - b) > 1e-4f * (1 + b))) { bad++; if (bad < 5) printf("  mismatch %u %u t %f %f\n", p, q, a, b); }
    float e; int an = trav(o, d, 20, 1, &e, &x, &y) != 0, bn = q && b < 20; if (an != bn && !(q && (tx(OT + q - 1)[3] >> 30 & 1))) { bad++; printf("  any-hit mismatch t %f\n", b); } }
  if (B) printf("brute force check: %d rays, %d mismatches\n", B, bad);
  visits = tests = rays = hits = maxsp = 0;
  V3 *P = malloc(W * H * sizeof(V3)), *Nn = malloc(W * H * sizeof(V3)); uint8_t *ok = malloc(W * H); long tot[8] = {0};
  long S[4][5] = {{0}};
  for (int vi = 0; vi < eyes; vi++){ V3 eye = v3(PL[vi*6], PL[vi*6+1], PL[vi*6+2]), look = v3(PL[vi*6+3], PL[vi*6+4], PL[vi*6+5]);
    V3 fw = norm(sub(look, eye)), rt = norm(cross(fw, v3(0,1,0))), up = cross(rt, fw); float th = tanf(31 * M_PI / 180); int w = 0; V3 *wp = malloc(W * H * sizeof(V3)), *wd = malloc(W * H * sizeof(V3)); printf("view %d\n", vi + 1);
    #define KEEP(k) { S[k][0] += rays; S[k][1] += visits; S[k][2] += tests; S[k][3] += hits; if (maxsp > S[k][4]) S[k][4] = maxsp; }
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++){ V3 d = norm(add(fw, add(mul(rt, ((x + .5f) / W * 2 - 1) * th * 16 / 9), mul(up, (1 - (y + .5f) / H * 2) * th)))); float t, a, b; uint32_t q = trav(eye, d, 300, 0, &t, &a, &b); int i = y * W + x; ok[i] = q > 0; float tw = d.y < 0 ? (-.15f - eye.y) / d.y : 1e9f; V3 hp = add(eye, mul(d, t));
      if (tw < t || (!q && tw < 1e8f)){ V3 s = add(eye, mul(d, tw)); if (fabsf(s.x) < 52 && fabsf(s.z) < 22){ ok[i] = 0; V3 nn = norm(v3((rnd()-.5f)*.12f, 1, (rnd()-.5f)*.12f)); V3 r = sub(d, mul(nn, 2 * dot(d, nn))); r.y = fabsf(r.y); wp[w] = add(s, v3(0,.002f,0)); wd[w++] = r; } }
      if (q){ Nn[i] = gn(q - 1, d); P[i] = add(hp, mul(Nn[i], 0.01f)); } }
    KEEP(0) report("primary");
    for (int i = 0; i < W * H; i++) if (ok[i]) for (int s = 0; s < spots; s++){ V3 l = sub(SP[s].p, P[i]); float ds = sqrtf(dot(l, l)); V3 L = mul(l, 1 / ds); if (ds > SP[s].far || dot(L, Nn[i]) <= 0 || dot(mul(L, -1), norm(sub(SP[s].d, SP[s].p))) < cosf(SP[s].half * M_PI / 180)) continue; float t, a, b; trav(P[i], L, ds - SP[s].near, 1, &t, &a, &b); }
    KEEP(1) report("shadow (floodlights)");
    for (int i = 0; i < W * H; i++) if (ok[i]){ float t, a, b; trav(P[i], cosdir(Nn[i]), 60, 0, &t, &a, &b); }
    KEEP(2) report("diffuse");
    for (int i = 0; i < w; i++){ float t, a, b; trav(wp[i], wd[i], 150, 0, &t, &a, &b); }
    KEEP(3) report("mirrored by the water"); free(wp); free(wd);
  }
  printf("mean over the views\n"); const char *nm[4] = { "primary", "shadow (floodlights)", "diffuse", "mirrored by the water" }; for (int k = 0; k < 4; k++){ rays = S[k][0]; visits = S[k][1]; tests = S[k][2]; hits = S[k][3]; maxsp = S[k][4]; report(nm[k]); }
  return bad != 0;
}
