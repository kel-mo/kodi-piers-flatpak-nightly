#!/usr/bin/env python3
# Usage: kodi_head.py <kodi-branch> [manifest]   move Kodi's commit to the branch head, print "<old> <new>"
#        kodi_head.py --current [manifest]       print Kodi's commit
# A source pinned to a tag stays put.

import re
import subprocess
import sys
import time

URL = re.compile(r"^(\s*)url: https://github\.com/xbmc/xbmc\.git\s*$")
SHA = re.compile(r"[0-9a-f]{40}")


def indent(text):
    return len(text) - len(text.lstrip(" "))


def find_source(lines, manifest):
    """Line number of the xbmc.git source's commit: line, and its tag if it has one."""
    hits = [i for i, line in enumerate(lines) if URL.match(line.rstrip("\r\n"))]
    if len(hits) != 1:
        sys.exit(f"{manifest}: expected one xbmc/xbmc.git source, found {len(hits)}")
    at = hits[0]
    keys = indent(lines[at])
    # the source is the list item holding the url line: walk out to its "- " line and on to its end
    start = at
    while start > 0 and not (
        indent(lines[start]) == keys - 2 and lines[start].lstrip().startswith("- ")
    ):
        start -= 1
    end = at + 1
    while end < len(lines):
        text = lines[end].rstrip("\r\n")
        if text.strip() and indent(text) <= keys - 2:
            break
        end += 1
    found = {}
    for i in range(start, end):
        text = lines[i].rstrip("\r\n").lstrip(" ")
        if indent(lines[i]) in (keys, keys - 2):
            key = text.removeprefix("- ").split(":", 1)[0]
            if key in ("commit", "tag"):
                found[key] = i
    if "commit" not in found:
        sys.exit(f"{manifest}: Kodi's source has no commit: line")
    tag = lines[found["tag"]].split(":", 1)[1].strip() if "tag" in found else None
    return found["commit"], tag


def branch_head(branch):
    # no API, no token: the branch ref only, so a tag of the same name can't answer
    cmd = ["git", "ls-remote", "https://github.com/xbmc/xbmc.git", "refs/heads/" + branch]
    for attempt in range(3):
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        sha = r.stdout.split()[0] if r.returncode == 0 and r.stdout.strip() else ""
        if SHA.fullmatch(sha):
            return sha
        print(f"ls-remote {branch} failed: {r.stderr.strip() or 'no such branch'}", file=sys.stderr)
        if attempt < 2:
            time.sleep(30)
    sys.exit(f"no head for {branch}")


def main(branch, manifest="tv.kodi.Kodi.yml"):
    # newline="" keeps the other lines byte-identical
    with open(manifest, newline="") as f:
        lines = f.readlines()
    c, tag = find_source(lines, manifest)
    old = lines[c].split(":", 1)[1].strip()
    if branch == "--current":
        print(old)
        return
    if tag:
        print(f"Kodi is pinned to tag {tag}, not moving it", file=sys.stderr)
        print(old, old)
        return
    new = branch_head(branch)
    if new != old:
        eol = lines[c][len(lines[c].rstrip("\r\n")):]
        lines[c] = lines[c][: indent(lines[c])] + "commit: " + new + eol
        with open(manifest, "w", newline="") as f:
            f.writelines(lines)
    print(old, new)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(f"usage: {sys.argv[0]} <kodi-branch>|--current [manifest]")
    main(*sys.argv[1:])
