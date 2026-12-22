// Step 2 of the ray tracing scene: bounding volume hierarchy over the triangle soup.
//   bvh soup.bin tree.bin [stack=24] [passes=3] [grid origin x y z, water level, grid unit: drops what no ray can reach]
// Exact surface area heuristic (all split positions on all three axes, sorted once), leaves of 1..4 triangles, bounded depth,
// then optimisation by reinsertion. Output: node bytes in depth-first order (see unpack.js) and the order of the triangles.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <time.h>
#define CT 1.0f            // cost of a node visit
#define CI 0.9f            // cost of a triangle test
#define LEAF 4
typedef struct { int lo[3], hi[3]; } Box;
typedef struct { Box b; int l, r, parent, n; } Node;   // l < 0: leaf that holds triangle ~l (build) ; n: triangles below
static int nt, nv; static uint16_t *V; static uint32_t *I; static uint8_t *Mt; static Box *TB; static int maxDepth = 24;
static Node *N; static int nn = 0;
static double now(){ struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }
static inline Box empty(){ Box b = {{1<<30,1<<30,1<<30},{-(1<<30),-(1<<30),-(1<<30)}}; return b; }
static inline void grow(Box *a, const Box *b){ for (int k = 0; k < 3; k++){ if (b->lo[k] < a->lo[k]) a->lo[k] = b->lo[k]; if (b->hi[k] > a->hi[k]) a->hi[k] = b->hi[k]; } }
static inline Box join(const Box *a, const Box *b){ Box c = *a; grow(&c, b); return c; }
static inline float area(const Box *b){ float x = b->hi[0] - b->lo[0], y = b->hi[1] - b->lo[1], z = b->hi[2] - b->lo[2]; return x * y + y * z + z * x; }

static int *S[3], *tmp; static float *RA; static uint8_t *side; static int axisCmp;
static int cmp(const void *a, const void *b){ int i = *(const int*)a, j = *(const int*)b, k = axisCmp; int d = (TB[i].lo[k] + TB[i].hi[k]) - (TB[j].lo[k] + TB[j].hi[k]); return d ? d : i - j; }

// Builds down to single triangles; leaves are gathered afterwards.
static int build(int a, int b, int depth){
  int id = nn++, n = b - a; Node *q = &N[id]; q->parent = -1; q->n = n; q->b = empty(); for (int i = a; i < b; i++) grow(&q->b, &TB[S[0][i]]);
  if (n == 1){ q->l = ~S[0][a]; q->r = -1; return id; }
  int lim = depth >= 30 ? 1 << 30 : 0; (void)lim;
  long cap = depth < maxDepth ? (long)LEAF << (maxDepth - depth - 1 > 40 ? 40 : maxDepth - depth - 1) : 1 << 30;   // triangles that still fit below a child
  float best = INFINITY; int bk = -1, bi = 0;
  for (int k = 0; k < 3; k++){ int *s = S[k]; Box r = empty();
    for (int i = b - 1; i > a; i--){ grow(&r, &TB[s[i]]); RA[i] = area(&r); }
    r = empty(); for (int i = a; i < b - 1; i++){ grow(&r, &TB[s[i]]); int nl = i + 1 - a, nr = n - nl; if (nl > cap || nr > cap) continue;
      float c = area(&r) * nl + RA[i + 1] * nr; if (c < best){ best = c; bk = k; bi = i + 1; } } }
  if (bk < 0){ bk = 0; bi = a + n / 2; }
  for (int i = a; i < b; i++) side[S[bk][i]] = i >= bi;
  for (int k = 0; k < 3; k++) if (k != bk){ int *s = S[k], l = a, m = 0; for (int i = a; i < b; i++) if (side[s[i]]) tmp[m++] = s[i]; else s[l++] = s[i]; memcpy(s + l, tmp, m * sizeof(int)); }
  int L = build(a, bi, depth + 1), R = build(bi, b, depth + 1); N[id].l = L; N[id].r = R; N[L].parent = N[R].parent = id; return id;
}

// ---------------------------------------------------------------- reinsertion (after Bittner et al. 2013, Meister and Bittner 2018)
// Takes a subtree out and puts it back where it enlarges the tree least; repeated over the nodes with the largest surface.
static int root;
typedef struct { float key; int node; } HE; static HE *heap; static int hn;
static void hpush(float k, int n){ int i = hn++; while (i && heap[(i-1)/2].key > k){ heap[i] = heap[(i-1)/2]; i = (i-1)/2; } heap[i].key = k; heap[i].node = n; }
static HE hpop(){ HE t = heap[0], e = heap[--hn]; int i = 0; for (;;){ int c = 2*i+1; if (c >= hn) break; if (c+1 < hn && heap[c+1].key < heap[c].key) c++; if (heap[c].key >= e.key) break; heap[i] = heap[c]; i = c; } heap[i] = e; return t; }
static void refit(int i){ while (i >= 0){ Box b = join(&N[N[i].l].b, &N[N[i].r].b); N[i].n = N[N[i].l].n + N[N[i].r].n; if (!memcmp(&b, &N[i].b, sizeof b)){ N[i].b = b; } else N[i].b = b; i = N[i].parent; } }
static float *ind;           // unused scratch
static int *order; static float *keyv; static int cmpk(const void *a, const void *b){ float x = keyv[*(const int*)a], y = keyv[*(const int*)b]; return x < y ? 1 : x > y ? -1 : 0; }
static int reinsert(int x){
  int p = N[x].parent; if (p < 0 || p == root) return 0; int g = N[p].parent, s = N[p].l == x ? N[p].r : N[p].l;
  // what is gained by taking x and its parent out
  float gain = area(&N[p].b); { Box b = N[s].b; int q = g, from = p; float d = 0; while (q >= 0){ int o = N[q].l == from ? N[q].r : N[q].l; Box c = join(&b, &N[o].b); float da = area(&N[q].b) - area(&c); if (da <= 0) break; d += da; b = c; from = q; q = N[q].parent; } gain += d; }
  Box bx = N[x].b; float ax = area(&bx), bestc = gain * 0.9999f; int best = -1; hn = 0;
  // take out
  if (N[g].l == p) N[g].l = s; else N[g].r = s; N[s].parent = g; refit(g);
  hpush(0, root); int guard = 0;
  while (hn && guard++ < 4000){ HE e = hpop(); if (e.key + ax >= bestc) break; Node *q = &N[e.node]; Box j = join(&q->b, &bx); float direct = area(&j), c = e.key + direct; if (c < bestc){ bestc = c; best = e.node; }
    if (q->l >= 0){ float k = c - area(&q->b); if (k + ax < bestc){ hpush(k, q->l); hpush(k, q->r); } } }
  int to = best >= 0 ? best : s, moved = best >= 0 && best != s; int tp = N[to].parent;
  N[p].l = to; N[p].r = x; N[p].parent = tp; N[to].parent = p; N[x].parent = p; if (tp < 0) root = p; else if (N[tp].l == to) N[tp].l = p; else N[tp].r = p; refit(p); return moved;
}
static double sah(int i, double ra){ if (N[i].l < 0) return CI * area(&N[i].b) / ra; return CT * area(&N[i].b) / ra + sah(N[i].l, ra) + sah(N[i].r, ra); }

// ---------------------------------------------------------------- leaves, output
static float *cost; static uint8_t *leaf; static int *dep;
static void gather(int i, int d){ if (N[i].l < 0){ cost[i] = CI * area(&N[i].b); leaf[i] = 1; dep[i] = 0; return; } gather(N[i].l, d + 1); gather(N[i].r, d + 1);
  float c = CT * area(&N[i].b) + cost[N[i].l] + cost[N[i].r], f = CI * area(&N[i].b) * N[i].n; if (N[i].n <= LEAF && (f <= c || d >= maxDepth)){ leaf[i] = 1; cost[i] = f; dep[i] = 0; } else { leaf[i] = 0; cost[i] = c; int a = dep[N[i].l], b = dep[N[i].r]; dep[i] = 1 + (a > b ? a : b); } }
// Too deep for the stack: rebuild a subtree balanced.
static int *lst, ln; static void collect(int i){ if (N[i].l < 0) lst[ln++] = ~N[i].l; else { collect(N[i].l); collect(N[i].r); } }
static uint8_t *out; static int on = 0; static uint32_t *ord; static int od = 0, inner = 0, leaves = 0, deepest = 0; static int hist[5];
static void tris(int i){ if (N[i].l < 0) ord[od++] = ~N[i].l; else { tris(N[i].l); tris(N[i].r); } }
static void emit(int i, int d){ if (leaf[i]){ out[on++] = N[i].n; hist[N[i].n]++; leaves++; tris(i); return; }
  out[on++] = 0; inner++; if (d + 1 > deepest) deepest = d + 1; int a = N[i].l, b = N[i].r; if (area(&N[b].b) > area(&N[a].b)){ int t = a; a = b; b = t; }  // the larger child follows its parent
  emit(a, d + 1); emit(b, d + 1); }

// ---------------------------------------------------------------- triangles no ray can reach
// Backs of ornaments, undersides, the hollow inside of the wings, everything sunk into a wall or below the water. Each side of
// each triangle gets a weight: the share of its rays that pass through the air above the pools (up to 12 m), plus 0.6 times the
// weight of whatever the other rays meet. A triangle stays when one of its sides has more than a few percent.
static int *id0; static uint32_t rs = 88172645u;
#pragma omp threadprivate(rs)
 static float rnd(){ rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return (rs >> 8) * (1.0f / 16777216); }
static int walkHit(const float *o, const float *d, float *th){    // nearest triangle or -1; o, d in grid units
  float k[3], b[3], t = 1e9f; int st[128], sp = 0, i = root, hit = -1; for (int j = 0; j < 3; j++){ float x = fabsf(d[j]) < 1e-9f ? 1e-9f : d[j]; k[j] = 1 / x; b[j] = -o[j] * k[j]; }
  for (;;){ Node *q = &N[i];
    if (q->l < 0){ int tr = ~q->l; uint16_t *a = V + 8 * I[tr*3], *p1 = V + 8 * I[tr*3+1], *p2 = V + 8 * I[tr*3+2]; float e[3], f[3], s[3], p[3], r[3];
      for (int j = 0; j < 3; j++){ e[j] = (float)p1[j] - a[j]; f[j] = (float)p2[j] - a[j]; s[j] = o[j] - a[j]; }
      p[0] = d[1]*f[2]-d[2]*f[1]; p[1] = d[2]*f[0]-d[0]*f[2]; p[2] = d[0]*f[1]-d[1]*f[0]; r[0] = s[1]*e[2]-s[2]*e[1]; r[1] = s[2]*e[0]-s[0]*e[2]; r[2] = s[0]*e[1]-s[1]*e[0];
      float det = e[0]*p[0]+e[1]*p[1]+e[2]*p[2]; if (det != 0){ float inv = 1 / det, u = (s[0]*p[0]+s[1]*p[1]+s[2]*p[2])*inv, w = (d[0]*r[0]+d[1]*r[1]+d[2]*r[2])*inv, h = (f[0]*r[0]+f[1]*r[1]+f[2]*r[2])*inv; if (u >= 0 && w >= 0 && u + w <= 1 && h > 0 && h < t){ t = h; hit = tr; } } }
    else { float tn[2]; int c[2] = { q->l, q->r }, ok[2]; for (int m = 0; m < 2; m++){ Box *x = &N[c[m]].b; float n0 = 0, f0 = t; for (int j = 0; j < 3; j++){ float a = x->lo[j]*k[j]+b[j], z = x->hi[j]*k[j]+b[j]; if (a > z){ float y = a; a = z; z = y; } if (a > n0) n0 = a; if (z < f0) f0 = z; } tn[m] = n0; ok[m] = n0 <= f0; }
      if (ok[0] && ok[1]){ int s = tn[1] < tn[0]; st[sp++] = c[!s]; i = c[s]; continue; } if (ok[0] || ok[1]){ i = c[!ok[0]]; continue; } }
    if (!sp) break; i = st[--sp]; }
  *th = t; return hit;
}
static int court(const float *o, const float *d, float tm, const float *G, float unit, float wy){      // does the ray cross the air above a pool before tm?
  float p[3], q[3]; for (int j = 0; j < 3; j++){ p[j] = G[j] + o[j] * unit; q[j] = d[j] * unit; } float a = 0, b = tm;
  if (fabsf(q[1]) < 1e-9f){ if (p[1] < wy || p[1] > 12) return 0; } else { float x = (wy - p[1]) / q[1], y = (12 - p[1]) / q[1]; if (x > y){ float t = x; x = y; y = t; } if (x > a) a = x; if (y < b) b = y; } if (a >= b) return 0;
  { float x0 = a, x1 = b; for (int j = 0; j < 3; j += 2){ float h = j ? 9 : 25, k = fabsf(q[j]) < 1e-9f ? 1e-9f : q[j], x = (-h - p[j]) / k, y = (h - p[j]) / k; if (x > y){ float t = x; x = y; y = t; } if (x > x0) x0 = x; if (y < x1) x1 = y; } if (x0 < x1) return 1; }
  for (int s = 1; s >= -1; s -= 2){ float R = s > 0 ? 20.7f : 19.5f, x = p[0] - 30 * s, A = q[0]*q[0] + q[2]*q[2] + 1e-12f, B = x*q[0] + p[2]*q[2], C = x*x + p[2]*p[2] - R*R, D = B*B - A*C; if (D <= 0) continue; D = sqrtf(D); float x0 = (-B - D) / A, x1 = (-B + D) / A; if (x0 < a) x0 = a; if (x1 > b) x1 = b;
    float k = fabsf(q[0]) < 1e-9f ? 1e-9f : q[0], z = -x / k; if (k * s > 0){ if (z > x0) x0 = z; } else if (z < x1) x1 = z; if (x0 < x1) return 1; }
  return 0;
}
static int cull(const float *G, float wy, float unit){     // grid origin, water level, grid unit in metres
  float *w = calloc(nt * 2, 4), W = (wy - G[1]) / unit; const int R = 16;
  for (int pass = 0; pass < 2; pass++){
    #pragma omp parallel for schedule(dynamic, 2048)
    for (int t = 0; t < nt; t++){ if (TB[t].hi[1] < W - 5) continue; rs = 1 + t * 2654435761u + pass * 77777u; uint16_t *a = V + 8 * I[t*3], *b = V + 8 * I[t*3+1], *c = V + 8 * I[t*3+2];
      float e[3], f[3], n[3]; for (int j = 0; j < 3; j++){ e[j] = (float)b[j] - a[j]; f[j] = (float)c[j] - a[j]; } n[0] = e[1]*f[2]-e[2]*f[1]; n[1] = e[2]*f[0]-e[0]*f[2]; n[2] = e[0]*f[1]-e[1]*f[0]; float l = 1 / sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]); for (int j = 0; j < 3; j++) n[j] *= l;
      if (w[t*2] >= 1 || w[t*2+1] >= 1) continue;                      // one side in the open is enough
      for (int sd = 0; sd < 2; sd++){ float s = sd ? -1 : 1, sum = 0; int r; for (r = 0; r < R && sum < 2; r++){ float u = rnd(), v = rnd(), o[3], d[3]; if (u + v > 1){ u = 1 - u; v = 1 - v; }
          float z = 1 - 2 * rnd(), ph = 6.2831853f * rnd(), q = sqrtf(1 - z * z); d[0] = q * cosf(ph) + n[0] * s; d[1] = z + n[1] * s; d[2] = q * sinf(ph) + n[2] * s; float dl = 1 / sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2] + 1e-9f); for (int j = 0; j < 3; j++){ d[j] *= dl; o[j] = a[j] + e[j] * u + f[j] * v + n[j] * s; }
          if (o[1] < W) continue; float th; int h = walkHit(o, d, &th); if (court(o, d, h < 0 ? 1e6f : th, G, unit, wy)){ sum += 1; continue; }
          if (pass && h >= 0){ uint16_t *x = V + 8 * I[h*3], *y = V + 8 * I[h*3+1], *k = V + 8 * I[h*3+2]; float g[3], m[3]; for (int j = 0; j < 3; j++){ g[j] = (float)y[j] - x[j]; m[j] = (float)k[j] - x[j]; } float dn = d[0]*(g[1]*m[2]-g[2]*m[1]) + d[1]*(g[2]*m[0]-g[0]*m[2]) + d[2]*(g[0]*m[1]-g[1]*m[0]); sum += 0.6f * w[h*2 + (dn > 0)]; } }
        w[t*2+sd] = sum >= 2 ? 1 : sum / R; if (sum >= 2) break; } } }
  int m = 0; for (int t = 0; t < nt; t++) if (w[t*2] > 0.04f || w[t*2+1] > 0.04f){ memmove(I + m * 3, I + t * 3, 12); TB[m] = TB[t]; id0[m] = t; m++; } printf("%d of %d triangles can be reached\n", m, nt); nt = m; free(w); return m;
}
static void sortAll(){ for (int k = 0; k < 3; k++){ for (int i = 0; i < nt; i++) S[k][i] = i; axisCmp = k; qsort(S[k], nt, sizeof(int), cmp); } }

int main(int c, char **v){
  FILE *f = fopen(v[1], "rb"); uint32_t h[2]; if (!f || fread(h, 4, 2, f) != 2) return 1; nv = h[0]; nt = h[1]; if (c > 3) maxDepth = atoi(v[3]); int passes = c > 4 ? atoi(v[4]) : 3;
  V = malloc(nv * 16); I = malloc(nt * 12); Mt = malloc(nt); if (fread(V, 16, nv, f) != nv || fread(I, 12, nt, f) != nt || fread(Mt, 1, nt, f) != nt) return 2; fclose(f); double t0 = now();
  TB = malloc(nt * sizeof(Box)); for (int t = 0; t < nt; t++){ TB[t] = empty(); for (int k = 0; k < 3; k++){ uint16_t *p = V + 8 * I[t*3+k]; for (int j = 0; j < 3; j++){ if (p[j] < TB[t].lo[j]) TB[t].lo[j] = p[j]; if (p[j] > TB[t].hi[j]) TB[t].hi[j] = p[j]; } } }
  id0 = malloc(nt * 4); for (int i = 0; i < nt; i++) id0[i] = i; for (int k = 0; k < 3; k++) S[k] = malloc(nt * sizeof(int)); sortAll();
  tmp = malloc(nt * 4); RA = malloc((nt + 1) * 4); side = malloc(nt); N = malloc(2 * nt * sizeof(Node)); ind = 0;
  root = build(0, nt, 0); if (c > 9){ float G[3] = { atof(v[5]), atof(v[6]), atof(v[7]) }; cull(G, atof(v[8]), atof(v[9])); sortAll(); nn = 0; root = build(0, nt, 0); printf("culled: %.1f s\n", now() - t0); } double t1 = now(); double ra = area(&N[root].b); printf("sweep: %.2f s, cost %.2f\n", t1 - t0, sah(root, ra));
  heap = malloc(400000 * sizeof(HE)); order = malloc(nn * 4); keyv = malloc(nn * 4);
  for (int p = 0; p < passes; p++){ int m = 0; for (int i = 0; i < nn; i++){ int q = N[i].parent; keyv[i] = area(&N[i].b); if (q >= 0 && q != root) order[m++] = i; }
    qsort(order, m, 4, cmpk); int lim = m * (p == 0 ? 0.5 : 0.5), mv = 0; for (int i = 0; i < lim; i++) mv += reinsert(order[i]); printf("reinsertion %d: %d of %d moved, cost %.2f, %.1f s\n", p, mv, lim, sah(root, ra), now() - t1); if (mv < lim / 200) break; }
  cost = malloc(nn * 4); leaf = calloc(nn, 1); dep = malloc(nn * 4); gather(root, 0); printf("cost with leaves %.2f, depth %d\n", cost[root] / ra, dep[root]);
  if (dep[root] > maxDepth){                       // keep the stack bounded: rebuild the smallest subtrees that break the limit
    lst = malloc(nt * 4); int *st = malloc(nn * 4), *sd = malloc(nn * 4), sp = 0, fixed = 0; st[0] = root; sd[0] = 0; sp = 1;
    while (sp){ int i = st[--sp], d = sd[sp]; if (d + dep[i] <= maxDepth) continue; int L = N[i].l, R = N[i].r; long room = (long)LEAF << (maxDepth - d - 1);
      if (d + 1 < maxDepth && !(d + 1 + dep[L] > maxDepth && N[L].n > room / 2) && !(d + 1 + dep[R] > maxDepth && N[R].n > room / 2)){ st[sp] = L; sd[sp++] = d + 1; st[sp] = R; sd[sp++] = d + 1; continue; }
      ln = 0; collect(i); for (int k = 0; k < 3; k++){ memcpy(S[k], lst, ln * 4); axisCmp = k; qsort(S[k], ln, 4, cmp); } int par = N[i].parent, base = nn; if (base + 2 * ln > 2 * nt + 0){ N = realloc(N, (base + 2 * ln + 2 * nt) * sizeof(Node)); }
      int q = build(0, ln, d); N[q].parent = par; if (par < 0) root = q; else if (N[par].l == i) N[par].l = q; else N[par].r = q; fixed++; }
    cost = realloc(cost, nn * 4); leaf = realloc(leaf, nn); memset(leaf, 0, nn); dep = realloc(dep, nn * 4); gather(root, 0); printf("rebuilt %d subtrees to stay within %d levels: cost %.2f, depth %d\n", fixed, maxDepth, cost[root] / ra, dep[root]); }
  out = malloc(2 * nt); ord = malloc(nt * 4); emit(root, 0);
  printf("%d inner nodes, %d leaves (1:%d 2:%d 3:%d 4:%d), stack %d, %.1f s\n", inner, leaves, hist[1], hist[2], hist[3], hist[4], deepest, now() - t0);
  f = fopen(v[2], "wb"); uint32_t o[4] = { on, od, inner, deepest }; fwrite(o, 4, 4, f); fwrite(out, 1, on, f); for (int i = 0; i < od; i++) ord[i] = id0[ord[i]]; fwrite(ord, 4, od, f); fclose(f); return 0;
}
