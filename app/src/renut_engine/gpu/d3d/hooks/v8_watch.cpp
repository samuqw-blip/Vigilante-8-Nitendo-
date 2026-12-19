/**
 * @file    gpu/d3d/hooks/v8_watch.cpp
 * @brief   vigilante8-nx (2026-12-19): a diagnostic data watch (Windows only). Starting a mission crashed: a vertex
 *          shader record's entry pointer (ShaderRecord::entry) was overwritten with a small number while the record
 *          was live, by code that took the record for the game's own D3DVertexShader (0x368 bytes; ours keeps only
 *          its first 24). V8WatchWrite puts a hardware write watch (the debug registers, on every thread) on such a
 *          field; each hit writes the writing instruction's address (an offset in renut.exe, for llvm-symbolizer) to
 *          v8_watch.txt in the working folder. Uncalled since the fix (the five-argument Bind hook, shader.cpp); kept for the next such hunt.
 */
#include <cstdint>

#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <tlhelp32.h>

#include <atomic>
#include <cstdio>

namespace renut::gpu {
namespace {

std::atomic<int> g_hits{0};
uintptr_t g_watched[4] = {};

LONG CALLBACK WatchHandler(EXCEPTION_POINTERS *info) {
  if (info->ExceptionRecord->ExceptionCode != EXCEPTION_SINGLE_STEP)
    return EXCEPTION_CONTINUE_SEARCH;
  CONTEXT *c = info->ContextRecord;
  const DWORD64 dr6 = c->Dr6;
  if (!(dr6 & 0xF))
    return EXCEPTION_CONTINUE_SEARCH;
  c->Dr6 = 0;
  const int n = g_hits.fetch_add(1);
  if (n < 64) {
    const uintptr_t base = reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    const uintptr_t rip = reinterpret_cast<uintptr_t>(info->ExceptionRecord->ExceptionAddress);
    if (FILE *f = std::fopen("v8_watch.txt", "a")) {
      for (int slot = 0; slot < 4; ++slot)
        if (dr6 & (1u << slot))
          std::fprintf(f, "hit %d: slot %d (%p now %016llX) by rip %p = renut.exe+0x%llX, thread %lu\n", n + 1, slot,
                       reinterpret_cast<void *>(g_watched[slot]),
                       static_cast<unsigned long long>(*reinterpret_cast<volatile uint64_t *>(g_watched[slot])),
                       reinterpret_cast<void *>(rip), static_cast<unsigned long long>(rip - base),
                       GetCurrentThreadId());
      std::fclose(f);
    }
  }
  return EXCEPTION_CONTINUE_EXECUTION;
}

struct Job {
  uintptr_t address;
  int slot;
};

DWORD WINAPI ArmAllThreads(void *param) {
  const Job job = *static_cast<Job *>(param);
  const DWORD self = GetCurrentThreadId(), pid = GetCurrentProcessId();
  HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
  if (snap == INVALID_HANDLE_VALUE)
    return 1;
  THREADENTRY32 te{};
  te.dwSize = sizeof(te);
  int armed = 0;
  for (BOOL ok = Thread32First(snap, &te); ok; ok = Thread32Next(snap, &te)) {
    if (te.th32OwnerProcessID != pid || te.th32ThreadID == self)
      continue;
    HANDLE t = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_SET_CONTEXT, FALSE, te.th32ThreadID);
    if (!t)
      continue;
    if (SuspendThread(t) != DWORD(-1)) {
      CONTEXT c{};
      c.ContextFlags = CONTEXT_DEBUG_REGISTERS;
      if (GetThreadContext(t, &c)) {
        (&c.Dr0)[job.slot] = job.address;
        DWORD64 dr7 = c.Dr7;
        dr7 |= DWORD64(1) << (2 * job.slot);                      // local enable
        dr7 &= ~(DWORD64(0xF) << (16 + 4 * job.slot));
        dr7 |= DWORD64(0x1 | (0x2 << 2)) << (16 + 4 * job.slot);  // break on writes, 8 bytes
        c.Dr7 = dr7;
        if (SetThreadContext(t, &c))
          ++armed;
      }
      ResumeThread(t);
    }
    CloseHandle(t);
  }
  CloseHandle(snap);
  if (FILE *f = std::fopen("v8_watch.txt", "a")) {
    std::fprintf(f, "watch slot %d on %p: %d threads\n", job.slot, reinterpret_cast<void *>(job.address), armed);
    std::fclose(f);
  }
  return 0;
}

}  // namespace

// Watches 8 bytes at an 8-aligned host address for writes, in slot 0-3. Returns false when it cannot.
bool V8WatchWrite(void *address, int slot) {
  if (slot < 0 || slot > 3 || (reinterpret_cast<uintptr_t>(address) & 7))
    return false;
  static PVOID handler = AddVectoredExceptionHandler(1, WatchHandler);
  (void)handler;
  g_watched[slot] = reinterpret_cast<uintptr_t>(address);
  Job job{reinterpret_cast<uintptr_t>(address), slot};
  HANDLE t = CreateThread(nullptr, 0, ArmAllThreads, &job, 0, nullptr);
  if (!t)
    return false;
  WaitForSingleObject(t, INFINITE);  // this thread waits in the kernel, so the helper can set its registers too
  CloseHandle(t);
  return true;
}

}  // namespace renut::gpu

#else

namespace renut::gpu {
bool V8WatchWrite(void *, int) { return false; }
}  // namespace renut::gpu

#endif
