# kodi-piers-flatpak-nightly

A nightly rehearsal of a tv.kodi.Kodi flatpak update for the Kodi Piers
release stream. Each night it takes the flatpak tree, runs the same update
steps a maintainer runs before opening a Flathub PR, builds the result and
checks it. When something in the recipe breaks, whether that is a dependency
update, an add-on update, a carried patch or Kodi itself, the night goes red.

## What a night does

Following the Maintenance section of the tree's README, it runs
`make update-sources`, then `make update-addons`, then moves Kodi to the head
of its branch, and commits each step on its own: `fedc: update ...`,
`addons: update to latest upstream` and `kodi: update to githash ...`. A step
that fails is recorded and the rest still run.

Next it applies Kodi's patches to the new commit, as the build will. A patch
Kodi already has (it applies cleanly in reverse) is dropped in its own commit,
`kodi: drop patches merged upstream`, with any comment lines directly above
its entry. One that no longer applies turns the night red, named in the
summary, and the build stops just before Kodi: everything else is still built
and tested against the new Kodi headers, where Kodi builds after the add-ons;
on a tree that builds Kodi first, only the dependencies are. If the check
can't run (no source for the commit, or a patch entry form it doesn't handle),
the night says so and builds anyway. A patch that upstream took in a reworked
form can still apply on top and isn't caught, and a patch file holding several
commits of which upstream took only some shows up as one that no longer
applies.

It then lints the checker data, fetches every source (retried, so a slow
mirror reads as a fetch failure rather than a build failure) and runs the
tree's `make build`, which includes kodi-test and the metainfo validation.
Last it installs the built repo with every add-on extension, as users get
it, and loads every add-on library on the Platform runtime (`ldd` and
`dlopen` with `RTLD_NOW`).

## Settings

Scheduled runs take their target from repository variables, so the same
workflow file can serve more than one repo:

- `NIGHTLY_REPOSITORY`: the flatpak tree, default `flathub/tv.kodi.Kodi`
- `NIGHTLY_BRANCH`: its branch, default `beta`
- `NIGHTLY_KODI_BRANCH`: the Kodi branch whose head is built, default `Piers`

While 22.0 is in beta the tree is flathub's `beta` branch. Once 22.0 is final
and Piers moves to Flathub's stable branch, set `NIGHTLY_BRANCH` to `master`.

A manual run takes the same three settings as inputs, which is handy for
testing a branch before it goes up as a PR, plus `stop_at`, which stops the
build before a module. A first run with an empty cache can take longer than
the job allows, so it can be primed in two runs, the first with `stop_at`.

Another repo can run the same night with `workflow_call`, for example on an
arm64 runner, with its own cache and artifacts. It passes the settings as
inputs, plus `runner` (default `ubuntu-26.04`), and `tools_repository` and
`tools_ref` naming this repo and the ref its `uses:` line calls.
kel-mo/kodi-piers-flatpak-nightly-arm64 does this on `ubuntu-26.04-arm`. A
change to this workflow on main reaches its nights too.

## What you get

- `patches`: the night's commits as a `git format-patch` series, based on the
  tree commit it started from
- `tv.kodi.Kodi-<branch>-<kodi>-<arch>-repo`: the built flatpak repo, kept for
  seven days
- `build-logs`: the builder's output, plus the configure logs of a module that
  failed, kept for seven days
- the run summary: the starting commit, what each step changed and how it
  went, and whether the night was green

To turn a green night into a PR, apply the series on the commit named in the
summary, reset the author and push to your branch:

```
git switch -c beta-updates <commit>
git am patches/*.patch
git rebase --exec 'git commit --amend --no-edit --reset-author' <commit>
```

A red night's series is untested. It shows what changed, which is usually
where the breakage came from, but it is not a working update.

## Good to know

Updating every add-on fits the workflow's own token only with the add-on
updater that uses GraphQL (flathub/tv.kodi.Kodi#836). The older one makes
about 1,100 REST requests, more than the 1,000 an hour a workflow token gets.

The cache keeps the builder's stages, ccache and downloads; the Cache sizes
step prints each one's compressed size. Old downloads are
never removed, so the cache grows slowly; if it nears the 10 GB a repo gets,
delete it from the Actions tab and the next night starts cold. Only runs of
main save it: a run of another branch restores main's cache but doesn't save,
so it can't push main's out.

GitHub turns off scheduled workflows in a public repo after 60 days without
activity. If the nightly stops, enable it again from the Actions tab.

## What it doesn't do

It doesn't run Kodi on real hardware. That part of preparing an update stays
with a person.
