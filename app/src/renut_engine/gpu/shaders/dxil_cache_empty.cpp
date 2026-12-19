// vigilante8-nx (2026-12-19): an empty DXIL shader cache, compiled only when XenosRecomp builds without DXIL
// (VIGILANTE8_XENOS_RECOMP_DXIL=OFF, app/cmake/banjo_renut_gpu.cmake: the Vulkan SDK's DXC has no dxil.dll).
// render/shader_library.cpp reads these only on the D3D12 back end; the PC build runs the Vulkan one (SPIR-V), so a
// D3D12 run finds no shader (size 0) instead of a link error.
#include <cstddef>
#include <cstdint>

extern const uint8_t g_compressedDxilCache[] = {0};
extern const size_t g_dxilCacheCompressedSize = 0;
extern const size_t g_dxilCacheDecompressedSize = 0;
