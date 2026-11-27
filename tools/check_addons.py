#!/usr/bin/env python3
# ldd + dlopen(RTLD_NOW) of every add-on library in /app, each load in its own process.
# Run it in the build's sandbox: flatpak build build-dir python3 -I check_addons.py

import glob
import os
import subprocess
import sys

# kodi.bin links libEGL, so some screensavers only resolve with it loaded first
LOAD = (
    "import ctypes,os,sys; "
    "ctypes.CDLL('libEGL.so.1', mode=os.RTLD_NOW|os.RTLD_GLOBAL); "
    "ctypes.CDLL(sys.argv[1], mode=os.RTLD_NOW)"
)

libs = [p for p in sorted(glob.glob("/app/lib/kodi/addons/*/*.so*")) if not os.path.islink(p)]
bad = 0
for so in libs:
    ldd = subprocess.run(["ldd", so], capture_output=True, text=True).stdout
    missing = [line.strip() for line in ldd.splitlines() if "not found" in line]
    load = subprocess.run([sys.executable, "-I", "-c", LOAD, so], capture_output=True, text=True)
    if missing or load.returncode:
        bad += 1
        print(so, missing, load.returncode, load.stderr.strip().splitlines()[-1:])
print(f"{len(libs)} libraries, {bad} with problems")
sys.exit(1 if bad or not libs else 0)
