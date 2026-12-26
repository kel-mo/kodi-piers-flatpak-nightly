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

Each repo that runs a night has a short caller workflow, `night.yml` in this
repo, that calls this repo's `nightly.yml` with its target written out:

- `repository`: the flatpak tree, such as `kel-mo/tv.kodi.Kodi`
- `branch`: its branch
- `kodi_branch`: the Kodi branch whose head is built, such as `Piers`
- `runner`: `ubuntu-26.04` or `ubuntu-26.04-arm`
- `tools_repository` and `tools_ref`: this repo and the ref its `uses:` line
  calls
- `make_target`: `build`, or `build-dev` to build only the add-ons in the
  tree's `addons-dev.txt`
- `pr`: an open xbmc PR to merge into the head of `kodi_branch`. It is added as
  a patch, the build installs as the `pr<number>` flatpak branch, and its cache
  is never saved. A PR that conflicts, is closed or is for another branch ends
  the run before the build

Each repo has its own cache and artifacts. This repo builds
kel-mo/tv.kodi.Kodi `beta-own-boxes` on x86_64, and
kel-mo/kodi-piers-flatpak-nightly-arm64 builds it on `ubuntu-26.04-arm`.
kel-mo/kodi-master-flatpak-nightly builds Kodi master, and PRs for it, on both. A
change to `nightly.yml` on main reaches every repo's next night.

A manual run of `night.yml` from a branch of this repo uses that branch's
workflow and tools, so a Dependabot PR can be tried before it is merged. It can
also name another tree and branch, which is handy for testing a branch before
it goes up as a PR, plus `stop_at`, which stops the build before a module. A
first run with an empty cache can take longer than the job allows, so it can be
primed in two runs, the first with `stop_at`. Once the cache is warm, don't run
main with `stop_at`: a stopped build prunes every cached stage after the stop,
and main saves that cache.

## What you get

- `patches-<arch>`: the night's commits as a `git format-patch` series, based on the
  tree commit it started from
- `tv.kodi.Kodi-<branch>[-pr<number>]-<kodi>-<arch>-repo`: the built flatpak repo, kept for
  seven days
- `build-logs-<arch>`: the builder's output, plus the configure logs of a module that
  failed, kept for seven days
- the run summary: the starting commit, what each step changed and how it
  went, and whether the night was green

To turn a green night into a PR, apply the series on the commit named in the
summary, reset the author and push to your branch:

```
git switch -c beta-updates <commit>
git am patches-X64/*.patch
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
