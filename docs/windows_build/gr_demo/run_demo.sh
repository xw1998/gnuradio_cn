#!/usr/bin/env bash
# Run common_modules_check.py against the SOURCE-BUILT GNU Radio.
# Env: GR_PREFIX (Windows path to install prefix), GR_UCRT_ROOT (Windows path to MSYS2 UCRT64)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
GR_PREFIX_WIN="${GR_PREFIX:-C:\\gnuradio-install}"
GR_UCRT_WIN="${GR_UCRT_ROOT:-C:\\msys64\\ucrt64}"
GR_PREFIX_U="$(cygpath -u "$GR_PREFIX_WIN")"
export PYTHONPATH="$GR_PREFIX_U/lib/python3.14/site-packages"
export PYTHONHOME="$GR_UCRT_WIN"
"$GR_PREFIX_U/bin/python_gr_src.exe" -u "$SCRIPT_DIR/common_modules_check.py"
echo "DEMO_RC=$?"
