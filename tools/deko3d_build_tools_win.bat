@echo off
rem vigilante8-nx (2026-12-19): tools\deko3d_build_tools.sh for a PC without MSYS2 clang64 (MinGW): the deko3d host
rem tools in out\deko3d_tools, built with VS 18 Build Tools' clang for the MSVC ABI (tools\pc_env.bat).
rem   SPIRV-Cross: the Vulkan SDK's prebuilt spirv-cross.exe (VULKAN_SDK, or C:\VulkanSDK\<version>).
rem   uam: app\thirdparty\uam with tools\deko3d_win_compat (getopt.h) and three small MSVC-ABI fixes in its
rem   Mesa copy (c11/threads.h SRWLOCK, c99_math.h signbit, tgsi_ureg.c's enum parameter; marked vigilante8-nx).
set "D=%~dp0.."
call "%D%\tools\pc_env.bat" || exit /b 1
set "SPV=%VULKAN_SDK%\Bin\spirv-cross.exe"
if not exist "%SPV%" for /d %%v in (C:\VulkanSDK\*) do if exist "%%v\Bin\spirv-cross.exe" set "SPV=%%v\Bin\spirv-cross.exe"
if not exist "%D%\out\deko3d_tools\spirv-cross-build" mkdir "%D%\out\deko3d_tools\spirv-cross-build"
copy /y "%SPV%" "%D%\out\deko3d_tools\spirv-cross-build\spirv-cross.exe" >nul || exit /b 1
set "F=-march=x86-64-v2 -DNOMINMAX -DWIN32_LEAN_AND_MEAN -Dstrtok_r=strtok_s -D_CRT_SECURE_NO_WARNINGS"
set "INC=%D:\=/%/tools/deko3d_win_compat"
cmake -S "%D%\app\thirdparty\uam" -B "%D%\out\deko3d_tools\uam-build" -G Ninja -DCMAKE_BUILD_TYPE=Release %REX_CMAKE_COMPILERS% "-DCMAKE_C_FLAGS=%F%" "-DCMAKE_CXX_FLAGS=%F%" "-DCMAKE_C_STANDARD_INCLUDE_DIRECTORIES=%INC%" "-DCMAKE_CXX_STANDARD_INCLUDE_DIRECTORIES=%INC%" || exit /b 1
cmake --build "%D%\out\deko3d_tools\uam-build" --target uam_tool -j 8 || exit /b 1
"%D%\out\deko3d_tools\uam-build\uam.exe" --version
echo DEKO3D_TOOLS_OK
