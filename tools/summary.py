#!/usr/bin/env python3
# Write the night's summary for whoever prepares the Flathub PR, then fail the job on a red night.
# Reads the step outcomes and pins from the environment the workflow sets; run in the tree.

import os
import subprocess
import sys

env = os.environ.get
PR = env("PR", "")
STEPS = [
    ("sources", "Sources (make update-sources)"),
    ("addons", "Add-ons (make update-addons)"),
    ("kodi", f"Kodi (head of {env('KODI_BRANCH', '?')})"),
    *([("pr", f"xbmc#{PR} merged into that commit")] if PR else []),
    ("carries", "Kodi's patches on that commit"),
    ("lint", "Checker lint"),
    ("fetch", "Fetch the sources"),
    ("build", f"Build (make {env('MAKE_TARGET', 'build')}, kodi-test, metainfo)"),
    ("install", "Install the built repo"),
    ("health", "Add-on libraries (ldd + dlopen)"),
]


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


base = env("BASE", "")
stop_at = env("STOP_AT", "")
outcome = {key: env("OUT_" + key.upper()) or "not run" for key, _ in STEPS}
failed = [label for key, label in STEPS if outcome[key] in ("failure", "cancelled")]
if outcome["build"] == "not run" and outcome["fetch"] == "success":
    failed.append("Build did not run")
if env("JOB_STATUS") == "failure":
    failed.append("another workflow step failed (see the log)")
green = not failed and not stop_at and outcome["build"] == "success"

commits = git("log", "--reverse", "--format=%h %s", f"{base}..HEAD") if base else ""
change = {}
for line in commits.splitlines():
    sha, subject = line.split(" ", 1)
    if subject.startswith("fedc:"):
        change["sources"] = subject
    elif subject.startswith("addons:"):
        ids = sorted({p.split("/")[1] for p in git("show", "--name-only", "--format=", sha).splitlines()
                      if p.startswith("addons/") and p.count("/") >= 2})
        change["addons"] = f"{len(ids)} add-ons: " + ", ".join(ids)
    elif subject.startswith("kodi: drop"):
        names = sorted(os.path.basename(p) for p in git("show", "--name-only", "--format=", sha).splitlines()
                       if p.endswith(".patch"))
        change["carries"] = "dropped, already in Kodi: " + ", ".join(names)
    elif PR and subject.startswith(f"kodi: add xbmc#{PR} "):
        change["pr"] = subject.removeprefix("kodi: ")
    elif subject.startswith("kodi:"):
        old, new = env("KODI_OLD", ""), env("KODI_NEW", "")
        change["kodi"] = (f"[{old[:10]} → {new[:10]}](https://github.com/xbmc/xbmc/compare/{old}...{new})"
                          if old and new else subject)
carries = env("CARRIES_FILE", "")
if carries and os.path.exists(carries):
    with open(carries) as f:
        lines = f.read().strip().splitlines()
    # a conflict, or a check that couldn't run (a warning, the build decides)
    if lines and (outcome["carries"] == "failure" or lines[-1].startswith("::warning::")):
        change["carries"] = lines[-1].removeprefix("::warning::")
if env("BUILD_STOP") and not stop_at and outcome["build"] == "success":
    change["build"] = (f"stopped before `{env('BUILD_STOP')}`, as Kodi's patches don't apply: "
                       "everything before it was built, Kodi and the install and add-on checks weren't")
health = env("HEALTH_FILE", "")
if health and os.path.exists(health):
    with open(health) as f:
        lines = f.read().strip().splitlines()
    change["health"] = lines[-1] if lines else ""

if green:
    verdict = "**Green**: every step passed."
elif stop_at:
    verdict = f"**Partial**: stopped before `{stop_at}` to prime the cache, so nothing was fully built or checked."
else:
    verdict = "**Red**: " + "; ".join(failed or ["the build did not run"]) + "."

out = [
    f"## {env('TARGET_REPOSITORY', '?')} {env('TARGET_BRANCH', '?')} at {base[:10]} on {env('RUNNER_ARCH', '?')}",
    "",
    *([f"With [xbmc#{PR}](https://github.com/xbmc/xbmc/pull/{PR})", ""] if PR else []),
    verdict,
    "",
    "| Step | Outcome | Change |",
    "|---|---|---|",
]
for key, label in STEPS:
    out.append(f"| {label} | {outcome[key]} | {change.get(key, '').replace('|', '/')} |")
out += ["", "### Commits", "", "```", commits or "(none)", "```", ""]
if commits:
    out += [
        f"The `patches-{env('RUNNER_ARCH', '?')}` artifact holds these commits as a series on {base} (see `base-commit:`).",
        "Apply them on that commit of the branch with `git am`, then reset the author:",
        f"`git rebase --exec 'git commit --amend --no-edit --reset-author' {base[:10]}`.",
    ]
    if not green:
        out.append("This night was not green, so the series is untested: it shows what changed, not a working update.")
text = "\n".join(out) + "\n"
print(text)
if env("GITHUB_STEP_SUMMARY"):
    with open(env("GITHUB_STEP_SUMMARY"), "a") as f:
        f.write(text)
sys.exit(0 if green else 1)
