#!/usr/bin/env python3
# Usage: fedc_subject.py   subject for the staged checker update, e.g. "fedc: update samba and libinput"

import os
import re
import subprocess

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
YAML_NAME = re.compile(r"^\s*- name:\s*['\"]?([^'\"\s#]+)")
JSON_NAME = re.compile(r'^\s*"name":\s*"([^"]+)"')
WORDS = "zero one two three four five six seven eight nine".split()


def changed_lines(diff):
    """{path: [first new-file line of each hunk]} from a -U0 diff."""
    files, path = {}, None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            p = line[4:]
            path = None if p == "/dev/null" else p.removeprefix("b/")
            if path:
                files.setdefault(path, [])
        elif path and (m := HUNK.match(line)):
            files[path].append(max(int(m.group(1)), 1))
    return files


def module_names(files):
    """Nearest enclosing module name above each hunk, in order of first appearance."""
    names = []
    for path, starts in files.items():
        pattern = JSON_NAME if path.endswith(".json") else YAML_NAME
        with open(path) as f:
            lines = f.readlines()
        for start in starts:
            name = None
            for i in range(min(start, len(lines)) - 1, -1, -1):
                if m := pattern.match(lines[i]):
                    name = m.group(1)
                    break
            name = name or os.path.splitext(os.path.basename(path))[0]
            if name not in names:
                names.append(name)
    return names


def subject(names):
    if not names:
        return "fedc: update sources"
    if len(names) > 4:
        more = len(names) - 4
        return "fedc: update {} and {} more".format(
            ", ".join(names[:4]), WORDS[more] if more < len(WORDS) else more
        )
    if len(names) == 1:
        return "fedc: update " + names[0]
    return "fedc: update {} and {}".format(", ".join(names[:-1]), names[-1])


if __name__ == "__main__":
    diff = subprocess.run(
        ["git", "diff", "--cached", "-U0", "--no-color", "--no-ext-diff"],
        check=True, capture_output=True, text=True,
    ).stdout
    print(subject(module_names(changed_lines(diff))))
