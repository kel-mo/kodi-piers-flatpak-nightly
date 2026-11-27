#!/bin/bash
# Usage: commit-step.sh <step outcome> <subject|fedc>
# Commit what an update step changed in the tree. A failed step's changes are dropped,
# except the checker's: one broken checker fails it after the other updates are written.
set -euo pipefail

outcome=$1 subject=$2
git status --porcelain
if [ "$outcome" != success ] && [ "$subject" = fedc ]; then
	echo "step $outcome, keeping the updates it made"
elif [ "$outcome" != success ]; then
	echo "step $outcome, dropping its changes"
	git reset -q --hard HEAD
	git clean -fdq
	exit 0
fi
git add -A
if git diff --cached --quiet; then
	echo "nothing changed"
	exit 0
fi
[ "$subject" != fedc ] || subject=$(python3 -I "$(dirname "$0")/fedc_subject.py")
git -c user.name='github-actions[bot]' \
	-c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
	commit -q -m "$subject"
git log -1 --format='%h %s'
git show --stat --format= HEAD | tail -1
