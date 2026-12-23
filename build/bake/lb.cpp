// Light bake kernel on Embree 4: soft direct light, final gathering with the lightmap as radiance cache, light-volume probes.
// Compiled to lb.so by light.py and driven from Python (ctypes). World space, metres, Y up.
// Eight light groups are carried side by side (NC = 8 x RGB), so that their balance can be changed later without tracing again.
// Units: E is irradiance as three.js uses it (a lamp of intensity I gives I / d^2); radiance leaving a surface = albedo / pi * E.
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <vector>
#include <string>
#include <immintrin.h>
#include <unistd.h>
#include <sys/resource.h>

extern "C" {                       // the wheel ships the library without its headers: the few declarations that are needed
typedef struct RTCDeviceTy* RTCDevice; typedef struct RTCSceneTy* RTCScene; typedef struct RTCGeometryTy* RTCGeometry;
struct alignas(16) RTCRay { float ox, oy, oz, tnear, dx, dy, dz, time, tfar; unsigned mask, id, flags; };
struct RTCHit { float nx, ny, nz, u, v; unsigned prim, geom, inst[9]; };
struct alignas(16) RTCRayHit { RTCRay ray; RTCHit hit; };
RTCDevice rtcNewDevice(const char*); int rtcGetDeviceError(RTCDevice);
RTCScene rtcNewScene(RTCDevice); void rtcSetSceneFlags(RTCScene, int); void rtcCommitScene(RTCScene);
RTCGeometry rtcNewGeometry(RTCDevice, int); void rtcSetSharedGeometryBuffer(RTCGeometry, int, unsigned, int, const void*, size_t, size_t, size_t);
void rtcSetGeometryMask(RTCGeometry, unsigned); void rtcCommitGeometry(RTCGeometry); void rtcAttachGeometryByID(RTCScene, RTCGeometry, unsigned);
struct alignas(64) RTCRay16 { float ox[16], oy[16], oz[16], tnear[16], dx[16], dy[16], dz[16], time[16], tfar[16]; unsigned mask[16], id[16], flags[16]; };
void rtcIntersect1(RTCScene, RTCRayHit*, void*); void rtcOccluded1(RTCScene, RTCRay*, void*); void rtcOccluded16(const int*, RTCScene, RTCRay16*, void*);
}

struct V3 { float x, y, z; };
static inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V3 operator*(V3 a, float s) { return {a.x * s, a.y * s, a.z * s}; }
static inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline V3 norm(V3 a) { float l = std::sqrt(dot(a, a)); return l > 1e-20f ? a * (1 / l) : V3{0, 1, 0}; }
static inline void basis(V3 n, V3& t, V3& b) { float s = n.z >= 0 ? 1.f : -1.f, a = -1 / (s + n.z), c = n.x * n.y * a; t = {1 + s * n.x * n.x * a, s * c, -s * n.x}; b = {c, s + n.y * n.y * a, -n.y}; }
static inline float ss(float a, float b, float x) { float t = (x - a) / (b - a); t = t < 0 ? 0 : t > 1 ? 1 : t; return t * t * (3 - 2 * t); }
static inline float fr(float x) { return x - std::floor(x); }
struct Rng { uint64_t s; explicit Rng(uint64_t k) { s = k * 0x9E3779B97F4A7C15ull + 0xD1B54A32D192ED03ull; next(); next(); }
  uint32_t next() { s ^= s >> 12; s ^= s << 25; s ^= s >> 27; return (uint32_t)((s * 2685821657736338717ull) >> 32); } float f() { return (next() >> 8) * (1.f / 16777216.f); } };

enum { NC = 24, SKY = 3 };                                        // channels; first channel of the sky group
enum { ARCH = 1, SOLID = 2, FINE = 4, WATER = 8, PEOPLE = 16 };
static struct {
  RTCDevice dev; RTCScene sc; size_t nv, nt; std::vector<float> V, N; std::vector<uint32_t> F; std::vector<float> uv, emit; std::vector<uint8_t> map, two, eg; std::vector<uint16_t> Bt; size_t base[6];
  int res[3] = {0, 0, 0}; std::vector<uint16_t> Bm[3]; int sh = 0, sw = 0; std::vector<float> sky; float skyGain = 1; V3 below{.004f, .005f, .008f};
  int mh = 0, mw = 0; std::vector<float> skies; float under[NC] = {0};      // several skies at once, one in each group (evening.py): rows as in sky, NC channels
} G;
static int THREADS = 2;
template <class F> static void par(size_t n, size_t chunk, F f) {      // work is handed out in chunks to THREADS low-priority threads
  std::atomic<size_t> at{0}; std::vector<std::thread> T;
  for (int k = 0; k < THREADS; k++) T.emplace_back([&] { for (;;) { size_t a = at.fetch_add(chunk); if (a >= n) break; f(a, std::min(n, a + chunk)); } });
  for (auto& t : T) t.join();
}
static inline V3 P3(const float* p) { return {p[0], p[1], p[2]}; }

static inline V3 skyAt(V3 d) {
  if (d.y <= 0) return G.below;
  int r = (int)(d.y * G.sh), c = (int)((std::atan2(d.z, d.x) / (2 * (float)M_PI) + .5f) * G.sw); r = r >= G.sh ? G.sh - 1 : r; c = c >= G.sw ? G.sw - 1 : c < 0 ? 0 : c;
  const float* s = &G.sky[(r * G.sw + c) * 3]; return V3{s[0], s[1], s[2]} * G.skyGain;
}
static inline const float* skiesAt(V3 d) {
  if (d.y <= 0) return G.under; int r = (int)(d.y * G.mh), c = (int)((std::atan2(d.z, d.x) / (2 * (float)M_PI) + .5f) * G.mw); r = r >= G.mh ? G.mh - 1 : r; c = c >= G.mw ? G.mw - 1 : c < 0 ? 0 : c; return &G.skies[(r * G.mw + c) * NC];
}
static const uint16_t NONE[NC] = {0};
// Radiance leaving triangle t at barycentric (u, v): half floats, NC channels
static inline const uint16_t* leaving(size_t t, float u, float v) {
  int m = G.map[t]; if (!m || !G.res[m]) return t < G.base[1] ? NONE : &G.Bt[(t - G.base[1]) * NC];
  const float* q = &G.uv[t * 6]; float w = 1 - u - v; int R = G.res[m], x = (int)((q[0] * w + q[2] * u + q[4] * v) * R), y = (int)((q[1] * w + q[3] * u + q[5] * v) * R); x = x < 0 ? 0 : x >= R ? R - 1 : x; y = y < 0 ? 0 : y >= R ? R - 1 : y;
  return &G.Bm[m][((size_t)y * R + x) * NC];
}
struct Sum { __m256 a, b, c;                                                      // NC floats; AVX2 + F16C, so that it runs on any present x86 machine
  void clear() { a = b = c = _mm256_setzero_ps(); }
  void load(const float* f) { a = _mm256_loadu_ps(f); b = _mm256_loadu_ps(f + 8); c = _mm256_loadu_ps(f + 16); }
  void half(const uint16_t* h) { const __m128i* p = (const __m128i*)h; a = _mm256_cvtph_ps(_mm_loadu_si128(p)); b = _mm256_cvtph_ps(_mm_loadu_si128(p + 1)); c = _mm256_cvtph_ps(_mm_loadu_si128(p + 2)); }
  void add(const Sum& o) { a = _mm256_add_ps(a, o.a); b = _mm256_add_ps(b, o.b); c = _mm256_add_ps(c, o.c); }
  void mad(const Sum& o, float k) { __m256 q = _mm256_set1_ps(k); a = _mm256_fmadd_ps(o.a, q, a); b = _mm256_fmadd_ps(o.b, q, b); c = _mm256_fmadd_ps(o.c, q, c); }
  void store(float* f, float k) const { __m256 q = _mm256_set1_ps(k); _mm256_storeu_ps(f, _mm256_mul_ps(a, q)); _mm256_storeu_ps(f + 8, _mm256_mul_ps(b, q)); _mm256_storeu_ps(f + 16, _mm256_mul_ps(c, q)); } };
struct Hit { bool sky, back; float t; size_t tri; };
static inline Hit trace(V3 o, V3 d, float tn, unsigned mask, Sum& L) {
  RTCRayHit r; r.ray = {o.x, o.y, o.z, tn, d.x, d.y, d.z, 0, 1e9f, mask, 0, 0}; r.hit.geom = r.hit.prim = ~0u; r.hit.inst[0] = ~0u; rtcIntersect1(G.sc, &r, nullptr);
  if (r.hit.geom == ~0u && G.mh) { L.load(skiesAt(d)); return {true, false, 1e9f, 0}; }
  if (r.hit.geom == ~0u) { V3 s = skyAt(d); float f[NC] = {0}; memcpy(f + SKY, &s, 12); L.load(f); return {true, false, 1e9f, 0}; }
  size_t t = G.base[r.hit.geom] + r.hit.prim; bool back = r.hit.nx * d.x + r.hit.ny * d.y + r.hit.nz * d.z > 0;
  if (back && !G.two[t]) { L.clear(); return {false, true, r.ray.tfar, t}; }
  L.half(leaving(t, r.hit.u, r.hit.v));
  if (G.eg[t]) { float f[NC] = {0}; memcpy(f + (G.eg[t] - 1) * 3, &G.emit[t * 3], 12); Sum e; e.load(f); L.add(e); }
  return {false, false, r.ray.tfar, t};
}
static inline bool blocked(V3 o, V3 d, float tn, float tf, unsigned mask) { RTCRay r{o.x, o.y, o.z, tn, d.x, d.y, d.z, 0, tf, mask, 0, 0}; rtcOccluded1(G.sc, &r, nullptr); return r.tfar < 0; }

// type 0: globe (sphere of radius rad). type 1: spot with a soft edge between the half angles acos(c1) (full) and acos(c0) (none).
// type 2: floodlight exactly as spotAtten() in lighting.js. type 3: panel (cosine-weighted emitter facing dir, radius rad).
// near: nothing closer to the lamp than this casts a shadow (its own housing).
struct Light { float type, x, y, z, dx, dy, dz, c0, c1, r, g, b, rad, near, far, group, cut, edge; };
static inline float shape(const Light& l, V3 toL, float d2, float dist) {    // relative intensity / d^2 seen from the receiver; toL normalised
  if (l.type == 0) return 1 / std::max(d2, l.rad * l.rad);
  float c = -(toL.x * l.dx + toL.y * l.dy + toL.z * l.dz);
  if (l.type == 3) return c > 0 ? c / std::max(d2, l.rad * l.rad) : 0;
  if (c < l.c0) return 0;
  float k = ss(l.c0, l.c1, c);
  if (l.type == 2) { if (dist > l.far) return 0; float w = d2 / (l.far * l.far); w = 1 - w * w; k *= 1 - std::min(1.f, std::max(0.f, (-toL.y - l.cut) * l.edge)); return k * w * w / (d2 + 2.5f); }
  return k / std::max(d2, std::max(.04f, l.rad * l.rad));
}

extern "C" {
int lb_init(size_t nv, const float* V, const float* N, size_t nt, const uint32_t* F, const float* uv, const uint8_t* map, const uint8_t* two, const float* emit, const uint8_t* eg, const size_t* base, int threads) {
  THREADS = threads;
  G.nv = nv; G.nt = nt; G.V.assign(V, V + nv * 3); G.V.resize(nv * 3 + 8, 0); G.N.assign(N, N + nv * 3); G.F.assign(F, F + nt * 3); G.uv.assign(uv, uv + nt * 6); G.map.assign(map, map + nt); G.two.assign(two, two + nt); G.emit.assign(emit, emit + nt * 3); G.eg.assign(eg, eg + nt); G.Bt.assign((nt - base[1]) * NC, 0); memcpy(G.base, base, sizeof(size_t) * 6);      // the building keeps its light in the maps, not per triangle
  G.dev = rtcNewDevice(("threads=" + std::to_string(threads)).c_str()); G.sc = rtcNewScene(G.dev); rtcSetSceneFlags(G.sc, 1 << 1 | 1 << 2 /* compact, robust */);
  for (int k = 0; k < 5; k++) { size_t n = base[k + 1] - base[k]; if (!n) continue; RTCGeometry g = rtcNewGeometry(G.dev, 0);
    rtcSetSharedGeometryBuffer(g, 1, 0, 0x9003, G.V.data(), 0, 12, nv); rtcSetSharedGeometryBuffer(g, 0, 0, 0x5003, G.F.data() + base[k] * 3, 0, 12, n); rtcSetGeometryMask(g, 1u << k); rtcCommitGeometry(g); rtcAttachGeometryByID(G.sc, g, k); }
  rtcCommitScene(G.sc); return rtcGetDeviceError(G.dev);
}
void lb_sky(int h, int w, const float* s, float gain, const float* below) { G.sh = h; G.sw = w; G.sky.assign(s, s + h * w * 3); G.skyGain = gain; G.below = P3(below); }
// Light of several skies side by side and of nothing else: windows and water no longer glow. under: what comes from below the horizon.
void lb_skies(int h, int w, const float* s, const float* under) { G.mh = h; G.mw = w; G.skies.assign(s, s + (size_t)h * w * NC); memcpy(G.under, under, sizeof G.under); std::fill(G.eg.begin(), G.eg.end(), 0); }
void lb_radiance_map(int m, int res, const uint16_t* B) { G.res[m] = res; G.Bm[m].assign(B, B + (size_t)res * res * NC); }
void lb_radiance_tri(size_t a, size_t n, const uint16_t* B) { memcpy(&G.Bt[(a - G.base[1]) * NC], B, n * NC * 2); }
// After the last lb_raster() nobody asks for the smooth normals any more.
void lb_no_normals() { std::vector<float>().swap(G.N); }

// Which triangle covers each lightmap texel? out: tri (-1 none), position, geometric and smooth normal, dP per texel step in u and v.
// Only the rows r0 .. r1 - 1 are done; the arrays hold just these.
void lb_raster(int m, int R, int r0, int r1, float grow, int32_t* tri, float* P, float* Ng, float* Ns, float* J) {
  std::vector<float> D((size_t)R * (r1 - r0), 1e9f); std::fill(tri, tri + (size_t)R * (r1 - r0), -1);
  for (size_t t = 0; t < G.nt; t++) { if (G.map[t] != m) continue; const float* q = &G.uv[t * 6]; float X[3], Y[3]; for (int i = 0; i < 3; i++) { X[i] = q[i * 2] * R - .5f; Y[i] = q[i * 2 + 1] * R - .5f; }
    float det = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0]);
    int x0 = std::max(0, (int)std::ceil(std::min(X[0], std::min(X[1], X[2])) - grow)), x1 = std::min(R - 1, (int)std::floor(std::max(X[0], std::max(X[1], X[2])) + grow)), y0 = std::max(r0, (int)std::ceil(std::min(Y[0], std::min(Y[1], Y[2])) - grow)), y1 = std::min(r1 - 1, (int)std::floor(std::max(Y[0], std::max(Y[1], Y[2])) + grow)); if (y0 > y1) continue;
    const uint32_t* f = &G.F[t * 3]; V3 A = P3(&G.V[f[0] * 3]), BB = P3(&G.V[f[1] * 3]), C = P3(&G.V[f[2] * 3]), e1 = BB - A, e2 = C - A, gn = norm(cross(e1, e2)), ju{0, 0, 0}, jv{0, 0, 0};
    if (std::fabs(det) > 1e-7f) { float i = 1 / det; ju = (e1 * (Y[2] - Y[0]) - e2 * (Y[1] - Y[0])) * i; jv = (e2 * (X[1] - X[0]) - e1 * (X[2] - X[0])) * i; }
    for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { float b1 = 0, b2 = 0, d = 1e9f; bool in = false;
        if (std::fabs(det) > 1e-7f) { b1 = ((x - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (y - Y[0])) / det; b2 = ((X[1] - X[0]) * (y - Y[0]) - (x - X[0]) * (Y[1] - Y[0])) / det; in = b1 >= 0 && b2 >= 0 && b1 + b2 <= 1; if (in) d = 0; }
        if (!in) for (int i = 0; i < 3; i++) { int j = (i + 1) % 3; float ex = X[j] - X[i], ey = Y[j] - Y[i], l = ex * ex + ey * ey, s = l > 1e-12f ? ((x - X[i]) * ex + (y - Y[i]) * ey) / l : 0; s = s < 0 ? 0 : s > 1 ? 1 : s; float px = X[i] + ex * s - x, py = Y[i] + ey * s - y, dd = std::sqrt(px * px + py * py);
            if (dd < d) { d = dd; float w[3] = {0, 0, 0}; w[i] = 1 - s; w[j] = s; b1 = w[1]; b2 = w[2]; } }
        size_t o = (size_t)(y - r0) * R + x; if (d > grow || d >= D[o]) continue; D[o] = d; tri[o] = (int32_t)t;
        float b0 = 1 - b1 - b2; V3 p = A * b0 + BB * b1 + C * b2, n = norm(P3(&G.N[f[0] * 3]) * b0 + P3(&G.N[f[1] * 3]) * b1 + P3(&G.N[f[2] * 3]) * b2); if (dot(n, gn) < .2f) n = gn;
        memcpy(P + o * 3, &p, 12); memcpy(Ng + o * 3, &gn, 12); memcpy(Ns + o * 3, &n, 12); memcpy(J + o * 6, &ju, 12); memcpy(J + o * 6 + 3, &jv, 12); } }
}
// How far may a sample move inside its texel (4 values, 0..0.5: -u +u -v +v) before it runs into something?
void lb_extent(size_t n, const float* P, const float* Ng, const float* J, unsigned mask, float* X) {
  par(n, 2048, [&](size_t a, size_t b) { for (size_t i = a; i < b; i++) { V3 g = P3(Ng + i * 3), o = P3(P + i * 3) + g * .004f; for (int k = 0; k < 4; k++) { V3 d = P3(J + i * 6 + (k >> 1) * 3) * (k & 1 ? .5f : -.5f); float l = std::sqrt(dot(d, d)); X[i * 4 + k] = l > 1e-5f && !blocked(o, d * (1 / l), 0, l, mask) ? .5f : 0; } } });
}
static inline V3 jitter(const float* J, const float* X, size_t i, float a, float b) {
  if (!J) return {0, 0, 0}; const float* x = X + i * 4; return P3(J + i * 6) * (-x[0] + (x[0] + x[1]) * a) + P3(J + i * 6 + 3) * (-x[2] + (x[2] + x[3]) * b);
}
// Direct light with soft shadows. samples: shadow rays for a light that matters here; faint ones get fewer, below cut none.
void lb_direct(size_t n, const float* P, const float* Ng, const float* Ns, const float* J, const float* X, int nl, const Light* L, int samples, float cut, unsigned mask, uint32_t seed, float* E) {
  par(n, 512, [&](size_t a, size_t b) { for (size_t i = a; i < b; i++) { V3 p = P3(P + i * 3), g = P3(Ng + i * 3), s = P3(Ns + i * 3); float acc[NC] = {0}; Rng R(((uint64_t)seed << 40) ^ i);
      for (int k = 0; k < nl; k++) { const Light& l = L[k]; V3 c{l.x, l.y, l.z}, d = c - p; float d2 = dot(d, d), dist = std::sqrt(d2); V3 w = d * (1 / dist); if (dot(w, s) < -l.rad / dist - .02f || dot(w, g) < -l.rad / dist - .02f) continue;
        float q = shape(l, w, d2, dist) * std::max(l.r, l.g); if (l.type != 0 && q <= 0 && l.rad < .3f) continue; q *= std::max(dot(w, s), .15f); if (q < cut) continue;
        int m = q > .12f ? samples : q > .03f ? std::max(1, samples / 2) : std::max(1, samples / 4); if (l.rad < .02f && !J) m = 1; float u0 = R.f(), v0 = R.f(), u1 = R.f(), v1 = R.f(), sum = 0;
        RTCRay16 K; alignas(64) int on[16]; float part[16]; int nr = 0;               // shadow rays to one lamp are nearly parallel: traced sixteen at a time
        auto flush = [&] { if (!nr) return; for (int q = 0; q < 16; q++) { on[q] = q < nr ? -1 : 0; K.tnear[q] = K.time[q] = 0; K.mask[q] = mask; K.id[q] = K.flags[q] = 0; } rtcOccluded16(on, G.sc, &K, nullptr); for (int q = 0; q < nr; q++) if (K.tfar[q] >= 0) sum += part[q]; nr = 0; };
        for (int j = 0; j < m; j++) { V3 o = p + jitter(J, X, i, fr(u1 + j * .7548777f), fr(v1 + j * .5698403f)) + g * .003f; float rr = std::sqrt((j + u0) / m) * l.rad, ph = 2 * (float)M_PI * fr(v0 + j * .618034f); V3 t, bt; basis(w, t, bt); V3 h = c + t * (rr * std::cos(ph)) + bt * (rr * std::sin(ph)) - o;
          float e2 = dot(h, h), e = std::sqrt(e2); h = h * (1 / e); float cs = dot(h, s); if (cs <= 0 || dot(h, g) <= 0) continue; float f = shape(l, h, e2, e) * cs; if (f <= 0) continue; if (e - l.near < .01f) { sum += f; continue; }
          K.ox[nr] = o.x; K.oy[nr] = o.y; K.oz[nr] = o.z; K.dx[nr] = h.x; K.dy[nr] = h.y; K.dz[nr] = h.z; K.tfar[nr] = e - l.near; part[nr] = f; if (++nr == 16) flush(); }
        flush();
        sum /= m; float* e = acc + (int)l.group * 3; e[0] += sum * l.r; e[1] += sum * l.g; e[2] += sum * l.b; }
      memcpy(E + i * NC, acc, sizeof acc); } });
}
// Everything else a surface sees: sky, windows, glowing water, lit walls. H: harmonic mean distance, ok: share of rays that did not start inside something,
// A: how closely it is hemmed in (0 open .. 1), by whatever stands nearer than reach.
void lb_gather(size_t n, const float* P, const float* Ng, const float* Ns, const float* J, const float* X, int spp, unsigned mask, uint32_t seed, float reach, float* E, float* H, float* ok, float* A) {
  par(n, 256, [&](size_t a, size_t b) { for (size_t i = a; i < b; i++) { V3 p = P3(P + i * 3), g = P3(Ng + i * 3), s = P3(Ns + i * 3), t, bt; basis(s, t, bt); Rng R(((uint64_t)seed << 40) ^ (i * 7 + 3)); float u0 = R.f(), v0 = R.f(), u1 = R.f(), v1 = R.f(); Sum sum, h_; sum.clear(); double hh = 0, near = 0; int bad = 0;
      for (int k = 0; k < spp; k++) { float u = (k + u0) / spp, ph = 2 * (float)M_PI * fr(v0 + k * .61803399f), r = std::sqrt(u), z = std::sqrt(std::max(0.f, 1 - u)); V3 d = t * (r * std::cos(ph)) + bt * (r * std::sin(ph)) + s * z; float c = dot(d, g); if (c <= 0) d = norm(d - g * (2 * c - .02f));
        Hit h = trace(p + jitter(J, X, i, fr(u1 + k * .7548777f), fr(v1 + k * .5698403f)) + g * .003f, d, 0, mask, h_); if (h.back) { bad++; continue; }
        sum.add(h_); if (!h.sky) { hh += 1 / std::max(h.t, .004f); if (h.t < reach) near += 1 - h.t / reach; } }
      int good = spp - bad; float w = good ? (float)M_PI / good : 0; sum.store(E + i * NC, w); H[i] = hh > 0 ? (float)(good / hh) : 1e3f; ok[i] = (float)good / spp; A[i] = good ? (float)(near / good) : 1; } });
}
// Light field at free points, averaged over a box. O: 4 x NC per point: mean radiance, then mean of radiance x direction (x, y, z).
// Positions behind walls are recognised by the back faces they see and are left out.
void lb_probes(size_t n, const float* C, const float* Hs, float ymin, int groups, int rays, int nl, const Light* L, float cut, unsigned mask, unsigned shadow, uint32_t seed, float* O, float* ok) {
  std::vector<V3> dirs(rays); for (int k = 0; k < rays; k++) { float z = 1 - (2 * k + 1.f) / rays, r = std::sqrt(1 - z * z), ph = 2 * (float)M_PI * fr(k * .61803399f); dirs[k] = {r * std::cos(ph), z, r * std::sin(ph)}; }
  par(n, 64, [&](size_t a, size_t b) { for (size_t i = a; i < b; i++) { Rng R(((uint64_t)seed << 40) ^ (i * 13 + 5)); Sum A[4], T[4], h_; for (auto& x : A) x.clear(); int good = 0; std::vector<float> D(NC * 4, 0.f); float s0 = R.f(), s1 = R.f(), s2 = R.f();
      for (int q = 0; q < groups; q++) { float j[3] = {fr(s0 + q * .8191725f), fr(s1 + q * .6710436f), fr(s2 + q * .5497005f)}; V3 o; float* ox = &o.x; for (int k = 0; k < 3; k++) ox[k] = C[i * 3 + k] + Hs[i * 3 + k] * (2 * j[k] - 1); if (o.y < ymin) o.y = ymin + (ymin - o.y) * .2f;
        // random rotation of the direction set
        float u = R.f(), v = R.f(), w = R.f(), qa = std::sqrt(1 - u), qb = std::sqrt(u), qx = qa * std::sin(6.2831853f * v), qy = qa * std::cos(6.2831853f * v), qz = qb * std::sin(6.2831853f * w), qw = qb * std::cos(6.2831853f * w);
        V3 m0{1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)}, m1{2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)}, m2{2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)};
        for (auto& x : T) x.clear(); int bad = 0; bool out = false;
        for (int k = 0; k < rays; k++) { V3 d{dot(m0, dirs[k]), dot(m1, dirs[k]), dot(m2, dirs[k])}; Hit h = trace(o, d, 0, mask, h_); if (h.back) { if (++bad * 8 > rays) { out = true; break; } continue; }
          T[0].add(h_); T[1].mad(h_, d.x); T[2].mad(h_, d.y); T[3].mad(h_, d.z); }
        if (out) continue; good++; for (int c = 0; c < 4; c++) A[c].mad(T[c], 1.f / rays);
        for (int k = 0; k < nl; k++) { const Light& l = L[k]; float ph = 6.2831853f * R.f(), rr = std::sqrt(R.f()) * l.rad; V3 c{l.x, l.y, l.z}, w = norm(c - o), t, bt; basis(w, t, bt); V3 h = c + t * (rr * std::cos(ph)) + bt * (rr * std::sin(ph)) - o; float d2 = dot(h, h), d = std::sqrt(d2); h = h * (1 / d);
          float f = shape(l, h, l.type == 0 ? d2 + .12f : d2, d) * (.25f / (float)M_PI); if (f * std::max(l.r, l.g) < cut) continue; if (d - l.near > .01f && blocked(o, h, 0, d - l.near, shadow)) continue; const float e[3] = {l.r * f, l.g * f, l.b * f}, y[4] = {1, h.x, h.y, h.z}; for (int q = 0; q < 4; q++) for (int c = 0; c < 3; c++) D[q * NC + (int)l.group * 3 + c] += e[c] * y[q]; } }
      float w = good ? 1.f / good : 0; float f[NC]; for (int q = 0; q < 4; q++) { A[q].store(f, w); for (int c = 0; c < NC; c++) O[(i * 4 + q) * NC + c] = f[c] + D[q * NC + c] * w; } ok[i] = (float)good / groups; } });
}
// First surface along each ray (for previews): triangle (-1 sky), barycentric u, v, distance.
void lb_first(size_t n, const float* O, const float* D, unsigned mask, int32_t* tri, float* uvt) {
  par(n, 4096, [&](size_t a, size_t b) { for (size_t i = a; i < b; i++) { RTCRayHit r; r.ray = {O[i * 3], O[i * 3 + 1], O[i * 3 + 2], .05f, D[i * 3], D[i * 3 + 1], D[i * 3 + 2], 0, 1e9f, mask, 0, 0}; r.hit.geom = ~0u; r.hit.inst[0] = ~0u; rtcIntersect1(G.sc, &r, nullptr);
      tri[i] = r.hit.geom == ~0u ? -1 : (int32_t)(G.base[r.hit.geom] + r.hit.prim); uvt[i * 3] = r.hit.u; uvt[i * 3 + 1] = r.hit.v; uvt[i * 3 + 2] = r.ray.tfar; } });
}
// Smooths noise over neighbours on the same surface, found in space rather than in the atlas: no seams, no bleeding between charts.
// The radius follows the distance to the surroundings (H), so shadows at contacts keep their edge.
void lb_smooth(size_t n, const float* P, const float* N, const float* W, const float* H, const float* rmin, float k, float rmax, const float* E, float* O, int nc) {
  size_t M = 1; while (M < n * 2) M <<= 1; std::vector<uint32_t> head(M, ~0u), next(n); float ic = 1 / rmax;
  auto key = [&](int x, int y, int z) { uint32_t h = (uint32_t)x * 73856093u ^ (uint32_t)y * 19349663u ^ (uint32_t)z * 83492791u; h ^= h >> 15; h *= 2654435761u; h ^= h >> 13; return (size_t)h & (M - 1); };
  for (size_t i = 0; i < n; i++) { if (W[i] <= 0) continue; size_t h = key((int)std::floor(P[i * 3] * ic), (int)std::floor(P[i * 3 + 1] * ic), (int)std::floor(P[i * 3 + 2] * ic)); next[i] = head[h]; head[h] = (uint32_t)i; }
  par(n, 1024, [&](size_t a, size_t b) { for (size_t i = a; i < b; i++) { V3 p = P3(P + i * 3), g = P3(N + i * 3); float r = std::min(rmax, std::max(rmin[i], H[i] * k)), r2 = r * r; float s = 1e-9f, e[NC] = {0}; size_t seen[27]; int ns = 0;
      int x0 = (int)std::floor((p.x - r) * ic), x1 = (int)std::floor((p.x + r) * ic), y0 = (int)std::floor((p.y - r) * ic), y1 = (int)std::floor((p.y + r) * ic), z0 = (int)std::floor((p.z - r) * ic), z1 = (int)std::floor((p.z + r) * ic);
      for (int z = z0; z <= z1; z++) for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { size_t h = key(x, y, z); bool dup = false; for (int q = 0; q < ns; q++) dup |= seen[q] == h; if (dup) continue; if (ns < 27) seen[ns++] = h;
        for (uint32_t j = head[h]; j != ~0u; j = next[j]) { V3 d = P3(P + j * 3) - p; float d2 = dot(d, d); if (d2 >= r2) continue; float c = dot(g, P3(N + j * 3)); if (c < .7f) continue; float o = std::fabs(dot(d, g)); if (o > .25f * r) continue;
          float hj = std::min(rmax, std::max(rmin[j], H[j] * k)); float w = (1 - d2 / r2) * W[j] * c * c * c * c * (hj < r ? hj / r : 1); s += w; const float* v = E + (size_t)j * nc; for (int q = 0; q < nc; q++) e[q] += w * v[q]; } }
      if (s > 1e-6f) for (int q = 0; q < nc; q++) O[i * nc + q] = e[q] / s; else memcpy(O + i * nc, E + i * nc, nc * 4); } });
}
}
