#!/usr/bin/env python3
# Usage: kodi_patches.py [manifest]
# Apply Kodi's patches to its pinned commit in order, as flatpak-builder will. Patches Kodi already has
# are taken out of the manifest and the tree (with any comment lines directly above them); the first
# one that neither applies nor is already in Kodi fails the check, by name. Writes result=ok, dropped,
# conflict or unchecked to $GITHUB_OUTPUT; only a conflict fails the check and stops the build.

import os
import re
import subprocess
import sys
import tempfile
import time

PATCH = re.compile(r"^(\s*)- type: patch\s*$")
KEY = re.compile(r"^\s*([a-z-]+):(?: (\S+))?\s*$")
UNCHECKABLE = ("paths", "options", "use-git-am", "only-arches", "skip-arches")
MODULE = re.compile(r"^  - name: (\S+)\s*$")
URL = re.compile(r"^\s*url: (https://github\.com/xbmc/xbmc\.git)\s*$")
COMMIT = re.compile(r"^\s*commit: ([0-9a-f]{40})\s*$")


def patch_entries(lines):
    """(module, start, end, keys) of each patch source in the kodi and kodi-addon-dev modules."""
    out, module = [], None
    for i, line in enumerate(lines):
        m = MODULE.match(line)
        if m:
            module = m.group(1)
        m = PATCH.match(line)
        if not m or module not in ("kodi", "kodi-addon-dev"):
            continue
        indent, end, keys = len(m.group(1)), i + 1, {}
        while end < len(lines) and len(lines[end]) - len(lines[end].lstrip()) > indent:
            k = KEY.match(lines[end])
            if k and len(lines[end]) - len(lines[end].lstrip()) == indent + 2:
                keys[k.group(1)] = k.group(2) or ""
            end += 1
        start = i
        while start > 0 and lines[start - 1].strip().startswith("#") and \
                len(lines[start - 1]) - len(lines[start - 1].lstrip()) == indent:
            start -= 1
        out.append((module, start, end, keys))
    return out


def kodi_source(lines):
    for i, line in enumerate(lines):
        if URL.match(line):
            for j in range(i + 1, min(i + 6, len(lines))):
                c = COMMIT.match(lines[j])
                if c:
                    return line.split("url: ")[1].strip(), c.group(1)
    sys.exit("no xbmc/xbmc.git source with a commit")


def run(cmd, cwd):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)


def result(value, exit_code, message):
    print(message)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"result={value}\n")
    return exit_code


def main(manifest="tv.kodi.Kodi.yml"):
    with open(manifest, newline="") as f:
        lines = f.readlines()
    entries = patch_entries(lines)
    url, commit = kodi_source(lines)
    kodi_patches = [keys for module, _, _, keys in entries if module == "kodi"]
    odd = [keys.get("path") or keys.get("paths") or "?" for keys in kodi_patches
           if "path" not in keys or any(k in keys for k in UNCHECKABLE)]
    if odd:
        return result("unchecked", 0, "::warning::can't check Kodi's patches, a form this check doesn't handle: " + ", ".join(odd))
    print(f"Kodi {commit[:10]}: checking {len(kodi_patches)} patches")
    merged = []
    with tempfile.TemporaryDirectory() as src:
        run(["git", "init", "-q"], src)
        for attempt in range(3):
            fetch = run(["git", "fetch", "-q", "--depth", "1", url, commit], src)
            if fetch.returncode == 0:
                break
            if attempt < 2:
                time.sleep(30)
        if fetch.returncode or run(["git", "checkout", "-q", "FETCH_HEAD"], src).returncode:
            reason = (fetch.stderr.strip().splitlines() or ["checkout failed"])[-1]
            return result("unchecked", 0, f"::warning::couldn't check Kodi's patches, no source for {commit[:10]}: {reason}")
        # really applied, not --dry-run: a patch file may change one file several times in turn
        reset = (["git", "reset", "-q", "--hard"], ["git", "clean", "-fdxq"])
        keep = ["git", "-c", "user.name=nightly", "-c", "user.email=nightly@localhost", "commit", "-qam", "patch"]
        for keys in kodi_patches:
            path, strip = keys["path"], "-p" + keys.get("strip-components", "1")
            patch = os.path.abspath(path)
            # forward as flatpak-builder applies it: git apply for use-git (binary diffs), else patch
            # with its fuzz. Back out with strict git apply, which also undoes a file's parts in the
            # right order: so a doubtful patch reads as "no longer applies", never as a wrong drop.
            if keys.get("use-git") == "true":
                forward = ["git", "apply", strip, patch]
            else:
                forward = ["patch", strip, "--batch", "--forward", "-s", "-i", patch]
            backward = ["git", "apply", "-R", strip, patch]
            if run(forward, src).returncode == 0:
                run(["git", "add", "-A"], src)
                run(keep, src)
                print(f"  applies: {path}")
                continue
            for cmd in reset:
                run(cmd, src)
            reverse = run(backward, src).returncode == 0
            for cmd in reset:
                run(cmd, src)
            if not reverse:
                return result("conflict", 1, f"{path} no longer applies to Kodi {commit[:10]}")
            merged.append(path)
            print(f"  already in Kodi: {path}")
    if merged:
        drop = sorted((i for _, s, e, keys in entries if keys["path"] in merged for i in range(s, e)), reverse=True)
        for i in drop:
            del lines[i]
        with open(manifest, "w", newline="") as f:
            f.writelines(lines)
        for path in merged:
            os.remove(path)
        return result("dropped", 0, "dropped, already in Kodi: " + ", ".join(os.path.basename(p) for p in merged))
    return result("ok", 0, f"all {len(kodi_patches)} apply")


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
