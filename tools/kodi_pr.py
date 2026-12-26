#!/usr/bin/env python3
# Usage: kodi_pr.py <pr> <kodi-branch> [manifest]
# Merge an open xbmc PR into the manifest's Kodi commit and add the result to Kodi's patches. Prints
# "<PR head> <patch>". GitHub's refs/pull/N/merge isn't used, it can be well behind the branch.

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

API = "https://api.github.com/repos/xbmc/xbmc/"
URL = "https://github.com/xbmc/xbmc.git"
MODULE = re.compile(r"  - name: (\S+)\s*$")
SOURCE = "      - *kodi-source"


def api(path):
    req = urllib.request.Request(API + path)
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except OSError as e:
        sys.exit(f"{path}: {e}")


def kodi_commit(manifest):
    head = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kodi_head.py")
    return subprocess.run([sys.executable, "-I", head, "--current", manifest],
                          check=True, capture_output=True, text=True).stdout.strip()


def merged_diff(number, commit, head, base):
    with tempfile.TemporaryDirectory() as src:
        def git(*args):
            return subprocess.run(["git", *args], cwd=src, capture_output=True)

        # three trees without history; the merge fetches the few files it needs
        for args in (["init", "-q"], ["remote", "add", "origin", URL],
                     ["config", "remote.origin.promisor", "true"],
                     ["fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", commit, head, base]):
            r = git(*args)
            if r.returncode:
                sys.exit(f"git {args[0]}: {r.stderr.decode(errors='replace').strip()}")
        r = git("merge-tree", "--write-tree", "--name-only", "--no-messages", f"--merge-base={base}", commit, head)
        out = r.stdout.decode(errors="replace").split("\n")
        if r.returncode == 1:
            sys.exit(f"xbmc#{number} conflicts with {commit[:10]}: " + ", ".join(sorted(filter(None, out[1:]))))
        if r.returncode:
            sys.exit(f"git merge-tree: {r.stderr.decode(errors='replace').strip()}")
        r = git("diff", "--binary", "--full-index", commit, out[0])
        if r.returncode:
            sys.exit(f"git diff: {r.stderr.decode(errors='replace').strip()}")
        return r.stdout


def add_patch(manifest, module, path):
    with open(manifest, newline="") as f:
        lines = f.readlines()
    name = None
    for i, line in enumerate(lines):
        m = MODULE.match(line)
        if m:
            name = m.group(1)
        if name == module and line.rstrip() == SOURCE:
            lines[i + 1:i + 1] = ["      - type: patch\n", f"        path: {path}\n", "        use-git: true\n"]
            break
    else:
        sys.exit(f"{manifest}: no '{SOURCE.strip()}' in {module}")
    with open(manifest, "w", newline="") as f:
        f.writelines(lines)


def main(number, branch, manifest="tv.kodi.Kodi.yml"):
    if not re.fullmatch(r"[0-9]+", number):
        sys.exit(f"not a PR number: {number}")
    pr = api(f"pulls/{number}")
    if pr["state"] != "open":
        sys.exit(f"xbmc#{number} is {'merged' if pr['merged'] else 'closed'}")
    if pr["base"]["ref"] != branch:
        sys.exit(f"xbmc#{number} is for {pr['base']['ref']}, not {branch}")
    commit, head = kodi_commit(manifest), pr["head"]["sha"]
    base = api(f"compare/{commit}...{head}?per_page=1")["merge_base_commit"]["sha"]
    diff = merged_diff(number, commit, head, base)
    if not diff:
        sys.exit(f"xbmc#{number} changes nothing on {commit[:10]}")
    path = f"patches/kodi-pr{number}.patch"
    with open(path, "wb") as f:
        f.write(diff)
    # first, so that kodi-addon-dev needs this one alone when the PR touches the dev kit or cmake
    add_patch(manifest, "kodi", path)
    check = [sys.executable, "tools/check_kodi_addon_dev.py", manifest]
    if subprocess.run(check, capture_output=True).returncode:
        add_patch(manifest, "kodi-addon-dev", path)
        subprocess.run(check, check=True)
    print(head, path)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(f"usage: {sys.argv[0]} <pr> <kodi-branch> [manifest]")
    main(*sys.argv[1:])
