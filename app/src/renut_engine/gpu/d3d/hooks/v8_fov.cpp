/**
 * @file    gpu/d3d/hooks/v8_fov.cpp
 * @brief   vigilante8-nx (2026-12-19): finding the game's field of view (FILA R7). Diagnostic, off by default:
 *          --v8_fov_scan=N scans the guest's memory N seconds after start for perspective matrices (D3D's
 *          [xs 0 0 0 | 0 ys 0 0 | 0 0 zf 1 | 0 0 zn 0], big-endian floats, either layout) and then for the floats the
 *          vertical / horizontal angle found could have come from (radians, degrees, half angles), and logs them
 *          ([v8] fov). Called from D3DDevice_Swap_hook (device.cpp). Windows only (VirtualQuery skips unmapped pages).
 */
#include <rex/cvar.h>
#include <rex/runtime.h>
#include <rex/system/xmemory.h>

#include <algorithm>
#include <atomic>
#include <map>
#include <mutex>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

#include "renut_engine/gpu/log.h"

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

REXCVAR_DEFINE_INT32(v8_fov, 90, "Vigilante8",
                     "Horizontal field of view in degrees (16:9), 90 to 105. 90: the game's own (measured: its camera "
                     "has 90 horizontal, 58.7 vertical); more shows more around the car. Live.");
REXCVAR_DEFINE_INT32(v8_radar, 100, "Vigilante8",
                     "The radar's (the HUD's map, bottom left) size in percent, 60 to 100. 100: the game's own. Live.");
REXCVAR_DEFINE_INT32(v8_fov_scan, 0, "Vigilante8",
                     "Diagnostic: scan the guest's memory this many seconds after start for the camera's perspective "
                     "matrix and the angle it came from, logged as [v8] fov. 0: off");

namespace renut::gpu {
namespace {

// Gameplay frames: the frame (counted at Swap, V8FovFrame) of the last shadow map pass (render/draw.cpp).
std::atomic<uint32_t> g_frame{0}, g_shadow_frame{0xFFFFFF00u};

float BeFloat(const uint8_t *p) {
  uint32_t v = (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | p[3];
  float f;
  std::memcpy(&f, &v, 4);
  return f;
}

template <typename F>
void ForEachReadable(uint8_t *base, uint64_t size, F &&visit) {
#if defined(_WIN32)
  uint8_t *p = base;
  uint8_t *end = base + size;
  while (p < end) {
    MEMORY_BASIC_INFORMATION mbi{};
    if (!VirtualQuery(p, &mbi, sizeof(mbi)))
      break;
    uint8_t *region_end = static_cast<uint8_t *>(mbi.BaseAddress) + mbi.RegionSize;
    const DWORD readable = PAGE_READONLY | PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE;
    if (mbi.State == MEM_COMMIT && (mbi.Protect & readable) && !(mbi.Protect & PAGE_GUARD)) {
      uint8_t *a = std::max(p, base);
      uint8_t *b = std::min(region_end, end);
      if (b > a)
        visit(a, b);
    }
    p = region_end;
  }
#else
  (void)base, (void)size, (void)visit;
#endif
}

bool Zero(float f) { return std::fabs(f) < 1e-6f; }

void Scan() {
  auto *memory = rex::Runtime::instance()->memory();
  uint8_t *base = memory->TranslateVirtual<uint8_t *>(0);
  struct Hit {
    uint32_t guest;
    float ys, xs;
  };
  std::vector<Hit> hits;
  ForEachReadable(base, 0x100000000ull, [&](uint8_t *a, uint8_t *b) {
    for (uint8_t *p = a; p + 64 <= b && hits.size() < 200; p += 4) {
      // Quick reject before decoding 16 floats: m[1] and m[2] are zero.
      if (p[4] | p[5] | p[6] | p[7] | p[8] | p[9] | p[10] | p[11])
        continue;
      float m[16];
      for (int i = 0; i < 16; ++i)
        m[i] = BeFloat(p + i * 4);
      if (!(m[0] > 0.2f && m[0] < 6.0f && m[5] > 0.2f && m[5] < 6.0f))
        continue;
      if (!(Zero(m[1]) && Zero(m[2]) && Zero(m[3]) && Zero(m[4]) && Zero(m[6]) && Zero(m[7]) && Zero(m[8]) &&
            Zero(m[9]) && Zero(m[12]) && Zero(m[13]) && Zero(m[15])))
        continue;
      const bool row = std::fabs(std::fabs(m[11]) - 1.0f) < 1e-4f;  // [.. zf 1 | .. zn 0]
      const bool col = std::fabs(std::fabs(m[14]) - 1.0f) < 1e-4f;  // transposed
      if (!row && !col)
        continue;
      const float ratio = m[5] / m[0];
      if (ratio < 0.9f || ratio > 2.6f)
        continue;
      hits.push_back({uint32_t(p - base), m[5], m[0]});
    }
  });
  RGPU_INFO("[v8] fov: {} perspective matrices", hits.size());
  std::vector<float> wanted;
  for (size_t i = 0; i < hits.size() && i < 40; ++i) {
    const float v = 2.0f * std::atan(1.0f / hits[i].ys);
    const float h = 2.0f * std::atan(1.0f / hits[i].xs);
    RGPU_INFO("[v8] fov: matrix at {:08X}: ys {:.5f} xs {:.5f} -> vertical {:.3f} deg, horizontal {:.3f} deg",
              hits[i].guest, hits[i].ys, hits[i].xs, v * 57.29578f, h * 57.29578f);
    for (float a : {v, h}) {
      for (float c : {a, a * 0.5f, a * 57.29578f, a * 28.64789f})
        if (std::find_if(wanted.begin(), wanted.end(), [&](float w) { return std::fabs(w - c) < 1e-4f * c; }) ==
            wanted.end())
          wanted.push_back(c);
    }
  }
  if (wanted.empty())
    return;
  int found = 0;
  ForEachReadable(base, 0x100000000ull, [&](uint8_t *a, uint8_t *b) {
    for (uint8_t *p = a; p + 4 <= b && found < 120; p += 4) {
      if (!(p[0] | p[1]))
        continue;
      const float f = BeFloat(p);
      if (!(f > 0.1f && f < 200.0f))
        continue;
      for (float w : wanted)
        if (std::fabs(f - w) < 2e-4f * w) {
          RGPU_INFO("[v8] fov: {:.5f} at {:08X}", f, uint32_t(p - base));
          ++found;
          break;
        }
    }
  });
  RGPU_INFO("[v8] fov: {} angle candidates", found);
}

std::atomic<int> g_probe_left{0};
std::mutex g_probe_mutex;
std::map<int, int> g_probe_seen;  // vertical angle in tenths of a degree -> draws

// A world-view-projection in four vertex constants: clip = (dot(r0, p), dot(r1, p), dot(r2, p), dot(r3, p)). With a
// rigid world and view (any uniform scale cancels), r0, r1 and r3 are orthogonal and |r1.xyz| / |r3.xyz| is the
// projection's ys = cot(vertical / 2).
bool Wvp(const float *r0, const float *r1, const float *r3, float &ys, float &xs) {
  auto dot = [](const float *a, const float *b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; };
  const float n0 = std::sqrt(dot(r0, r0)), n1 = std::sqrt(dot(r1, r1)), n3 = std::sqrt(dot(r3, r3));
  if (!(n0 > 1e-6f && n1 > 1e-6f && n3 > 1e-6f))
    return false;
  if (std::fabs(dot(r0, r1)) > 1e-3f * n0 * n1 || std::fabs(dot(r0, r3)) > 1e-3f * n0 * n3 ||
      std::fabs(dot(r1, r3)) > 1e-3f * n1 * n3)
    return false;
  ys = n1 / n3;
  xs = n0 / n3;
  const float ratio = ys / xs;
  return ratio > 1.2f && ratio < 2.6f && ys > 0.2f && ys < 6.0f;
}

}  // namespace

// vigilante8-nx (2026-12-19): from DrawLocked (render/draw.cpp) while active: the vertex shader's 256 float constants
// (host floats), the draw's target size. Logs the vertical angles of the world-view-projections it finds in them.
bool V8FovProbeActive() { return g_probe_left.load(std::memory_order_relaxed) > 0; }
void V8FovProbe(const float (*c)[4], uint32_t target_width, uint32_t target_height) {
  if (g_probe_left.fetch_sub(1) <= 0)
    return;
  for (int i = 0; i + 3 < 256; ++i) {
    float ys, xs;
    // registers as rows, or a row-major matrix (its columns in the registers)
    bool hit = Wvp(c[i], c[i + 1], c[i + 3], ys, xs);
    if (!hit) {
      float t[4][4];
      for (int a = 0; a < 4; ++a)
        for (int b = 0; b < 4; ++b)
          t[a][b] = c[i + b][a];
      hit = Wvp(t[0], t[1], t[3], ys, xs);
    }
    if (hit) {
      const int tenths = int(std::lround(2.0 * std::atan(1.0 / ys) * 572.9578));
      std::lock_guard lock(g_probe_mutex);
      if (g_probe_seen[tenths]++ == 0)
        RGPU_INFO("[v8] fov: draw to {}x{}: constants c{}-c{}: vertical {:.1f} deg, horizontal {:.1f} deg", target_width,
                  target_height, i, i + 3, tenths / 10.0, 2.0 * std::atan(1.0 / xs) * 57.29578);
      break;
    }
  }
  if (g_probe_left.load() == 0) {
    std::lock_guard lock(g_probe_mutex);
    for (auto [t, n] : g_probe_seen)
      RGPU_INFO("[v8] fov: vertical {:.1f} deg in {} draws", t / 10.0, n);
  }
}

void V8FovFrame() {
  g_frame.fetch_add(1, std::memory_order_relaxed);
  static const auto start = std::chrono::steady_clock::now();
  static bool done = false;
  const int at = REXCVAR_GET(v8_fov_scan);
  if (done || at <= 0)
    return;
  if (std::chrono::steady_clock::now() - start < std::chrono::seconds(at))
    return;
  done = true;
  Scan();
  g_probe_left = 3000;  // then the next 3000 draws' constants
}

// vigilante8-nx (2026-12-19): g_FovScale for the main view (render/draw.cpp ComputeViewport): the clip x and y of a
// perspective vertex times tan(90 / 2) / tan(fov / 2), given as that minus 1 (0: the game's own).
void V8FovNoteShadowPass() { g_shadow_frame.store(g_frame.load(std::memory_order_relaxed), std::memory_order_relaxed); }

float V8FovScale() {
  if (g_frame.load(std::memory_order_relaxed) - g_shadow_frame.load(std::memory_order_relaxed) > 3)
    return 0.0f;  // not gameplay (no shadow map in the last frames): the menus keep the game's view
  static int cached_fov = -1;
  static float cached = 0.0f;
  const int fov = std::clamp(int(REXCVAR_GET(v8_fov)), 60, 120);
  if (fov != cached_fov) {
    cached = fov == 90 ? 0.0f : float(1.0 / std::tan(fov * 3.14159265358979 / 360.0)) - 1.0f;
    cached_fov = fov;
  }
  return cached;
}

// vigilante8-nx (2026-12-19): g_HudRadar's scale (render/draw.cpp ComputeViewport): v8_radar / 100 in gameplay, 0 (none)
// at 100 or in the menus.
float V8RadarScale() {
  if (g_frame.load(std::memory_order_relaxed) - g_shadow_frame.load(std::memory_order_relaxed) > 3)
    return 0.0f;
  const int pct = std::clamp(int(REXCVAR_GET(v8_radar)), 40, 100);
  return pct == 100 ? 0.0f : pct / 100.0f;
}

}  // namespace renut::gpu
