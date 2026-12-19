@echo off
rem Sets up the Windows host toolchain for building ReXGlue projects:
rem   - MSVC 14.5x headers/libs + Windows SDK (VS 18 Build Tools, vcvars64)
rem   - VS-bundled CMake 4.x and Ninja 1.13 (never the MSYS2 cmake: it mangles Windows paths)
rem   - MSYS2 clang 22 driving the MSVC ABI (-target x86_64-pc-windows-msvc), linked with lld-link
rem Usage: call tools\pc_env.bat, then run cmake with %REX_CMAKE_COMPILERS%.
set "VSROOT=C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools"
call "%VSROOT%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "PATH=%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;%VSROOT%\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
set "PATH=C:\Python314;%PATH%"
rem vigilante8-nx: every Python the build starts (post_codegen.py and its passes) retries writes another program
rem (VS Code's C++ extension, the search indexer) holds for a moment: tools\win_retry\sitecustomize.py.
set "PYTHONPATH=%~dp0win_retry;%PYTHONPATH%"
rem vigilante8-nx: clang 22 bundled with VS 18 Build Tools (this PC has no MSYS2 clang64; same version, same ABI flags)
set "LLVM_BIN=%VSROOT%/VC/Tools/Llvm/x64/bin"
rem The VS path has spaces and "(x86)": forward slashes, and the compilers quoted below.
set "LLVM_BIN=%LLVM_BIN:\=/%"
set REX_CMAKE_COMPILERS=-DCMAKE_C_COMPILER="%LLVM_BIN%/clang.exe" -DCMAKE_CXX_COMPILER="%LLVM_BIN%/clang++.exe" -DCMAKE_C_COMPILER_TARGET=x86_64-pc-windows-msvc -DCMAKE_CXX_COMPILER_TARGET=x86_64-pc-windows-msvc -DCMAKE_LINKER_TYPE=LLD -DCMAKE_RC_COMPILER="%LLVM_BIN%/llvm-rc.exe" -DCMAKE_AR="%LLVM_BIN%/llvm-ar.exe" "-DCMAKE_C_FLAGS=-march=x86-64-v2" "-DCMAKE_CXX_FLAGS=-march=x86-64-v2" -DPYTHON_EXECUTABLE=C:/Python314/python.exe -DPython3_EXECUTABLE=C:/Python314/python.exe
rem The code generator writes the loaded game image here (tools\post_codegen.py: ro_constants.py and the entry modes
rem of flush_mode_flow.py read it). Game data: never committed or distributed.
set "REXGLUE_DUMP_IMAGE=%~dp0..\out\renut_image.bin"
