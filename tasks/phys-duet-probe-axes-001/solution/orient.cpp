// Score candidate object rotations against frame edges with projected support
// points. Inputs are packed float32, edge maps are byte likelihoods.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <thread>
#include <vector>
using namespace std;
struct V {
  float x, y, z;
  V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
  float dot(V b) const { return x * b.x + y * b.y + z * b.z; }
};
struct M {
  V a, b, c;
  V operator*(V v) const { return {a.dot(v), b.dot(v), c.dot(v)}; }
  M t() const { return {{a.x, b.x, c.x}, {a.y, b.y, c.y}, {a.z, b.z, c.z}}; }
  M operator*(M b) const {
    M m = b.t();
    return M{*this * m.a, *this * m.b, *this * m.c}.t();
  }
};
// Nearest mapped direction on two octahedral hemispheres.
inline V support(V n, const V *map, int w) {
  float scale = (w - 1) * .5f / (abs(n.x) + abs(n.y) + abs(n.z));
  int x = int(n.x * scale + w * .5f), y = int(n.y * scale + w * .5f);
  return map[((n.z < 0 ? w : 0) + y) * w + x];
}
extern "C" void scan(const V *map, int w, const M *kb, const V *kc,
                     const V *angles, int n, const unsigned char *edge,
                     const M *orient, int nm, int frames, float *out,
                     int workers) {
  atomic<int> next(0);
  auto work = [&]() {
    for (;;) {
      int t = next++;
      if (t >= frames)
        break;
      V o = kc[t];
      float ox = o.x / o.z, oy = o.y / o.z;
      const unsigned char *im = edge + t * 320 * 320;
      for (int k = 0; k < nm; k++) {
        M P = kb[t] * orient[k], inv = P.t();
        float val = 0, den = 0, oldx = 0, oldy = 0;
        for (int m = 0; m <= n; m++) {
          int i = m % n;
          V h = angles[i];
          h.z = -ox * h.x - oy * h.y;
          V p = support(inv * h, map, w);
          V v = P * p + o;
          // A second query accounts for perspective.
          h.z = -(h.x * v.x + h.y * v.y) / v.z;
          p = support(inv * h, map, w);
          v = P * p + o;
          float a = v.x / v.z, b = v.y / v.z;
          if (m) {
            float dx = oldx - a, dy = oldy - b;
            float weight = min(sqrtf(dx * dx + dy * dy), 16.f);
            for (float u : {.1f, .5f, .9f}) {
              int xx = int(a + u * dx), yy = int(b + u * dy);
              if (unsigned(xx) < 320 && unsigned(yy) < 320)
                val += weight * im[yy * 320 + xx];
            }
            den += 3 * weight;
          }
          oldx = a;
          oldy = b;
        }
        out[t * nm + k] = val / (255.f * max(1.f, den));
      }
    }
  };
  vector<thread> th;
  for (int i = 0; i < workers; i++)
    th.emplace_back(work);
  for (auto &v : th)
    v.join();
}
