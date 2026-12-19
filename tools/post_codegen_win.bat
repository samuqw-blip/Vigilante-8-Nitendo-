@echo off
rem vigilante8-nx: tools\post_codegen.py with tools\win_retry on PYTHONPATH (its sitecustomize retries writes that
rem another program blocks for a moment; every pass post_codegen.py starts inherits it).
set "PYTHONPATH=%~dp0win_retry;%PYTHONPATH%"
C:\Python314\python.exe "%~dp0post_codegen.py" %*
