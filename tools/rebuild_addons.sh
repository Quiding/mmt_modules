#!/bin/sh
# After a pull in a clone (D:/Games/MMT-src, D:/Games/HUF-src): AddOns gets the
# new version WITH our unmerged work on top, so the game shows what we are
# working on.
#   $1  the clone (D:/Games/HUF-src)
#   $2  its local build worktree: branch addons-build = the clone's main + our
#       commits (D:/Games/HUF-ellesmere-import, D:/Games/MMT-addons-build)
#   $3  the AddOns folders to copy (HUF*, MMT*)
# The build branch is moved onto the new main (commits the author merged as
# they were drop out by themselves), then copied into AddOns with
# sync_core.ps1. When that can't be done safely (unsaved changes in the build,
# or our commits clash with the new version) the plain version is copied, as
# before, and a warning says why.
# By hand:  sh D:/Games/MMT-modules/tools/rebuild_addons.sh D:/Games/HUF-src D:/Games/HUF-ellesmere-import "HUF*"

# a hook runs with the clone's git settings in the environment: not for the worktree
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX

SRC="$1"; BUILD="$2"; FILTER="$3"
SYNC="D:/Games/MMT-modules/tools/sync_core.ps1"

copy() { powershell -NoProfile -ExecutionPolicy Bypass -File "$SYNC" -Src "$1" -Filter "$FILTER"; }
plain() {
    echo ""
    echo "!!! $1"
    echo "!!! The plain version goes into AddOns. Ask Claude to put the local work back."
    echo ""
    copy "$SRC"
}

if [ ! -d "$BUILD" ]; then
    echo "No local build at $BUILD: the plain version goes into AddOns."
    copy "$SRC"
    exit 0
fi
if [ -n "$(git -C "$BUILD" status --porcelain)" ]; then
    plain "LOCAL BUILD NOT UPDATED: $BUILD has unsaved changes."
    exit 0
fi

main=$(git -C "$SRC" rev-parse HEAD)
if git -C "$BUILD" rebase "$main" >/dev/null 2>&1; then
    n=$(git -C "$BUILD" rev-list --count "$main"..HEAD)
    echo "Local build on $(git -C "$SRC" log --oneline -1 "$main"), with $n of our commits on top:"
    git -C "$BUILD" log --oneline "$main"..HEAD
    copy "$BUILD"
else
    git -C "$BUILD" rebase --abort >/dev/null 2>&1
    plain "LOCAL BUILD NOT UPDATED: our commits clash with the new version."
fi
exit 0
