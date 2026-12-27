@echo off
rem Build the portable launcher with the MSYS2 mingw32 toolchain.
rem Usage: build.cmd [path-to-mingw32-bin]   (default: gcc/windres from PATH)
setlocal
if not "%~1"=="" set "PATH=%~1;%PATH%"
cd /d "%~dp0"
windres -c 65001 -O coff -F pe-i386 -i launcher.rc -o launcher.res || exit /b 1
gcc -O2 -municode -mwindows -static -Wall -Wextra -o "GNU Radio 中文便携版.exe" launcher.c launcher.res || exit /b 1
echo Built: %~dp0GNU Radio 中文便携版.exe
exit /b 0
