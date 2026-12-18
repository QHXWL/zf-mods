#!/bin/sh
set -eu

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
out=${1:?usage: build.sh <new output directory> <NLoader checkout> [clang]}
root=${2:?usage: build.sh <new output directory> <NLoader checkout> [clang]}
cc=${3:-clang}

if [ -n "${NLOADER_BIN:-}" ]; then
    nloader=$NLOADER_BIN
elif [ -x "$root/tool/nloader/target/release/nloader" ]; then
    nloader=$root/tool/nloader/target/release/nloader
else
    nloader=$root/tool/nloader/target/debug/nloader
fi

mkdir "$out"
mkdir "$out/APPS"
"$nloader" program --decl "$here/battery.json" --cc "$cc" \
    --include "$root/sdk" --include "$here/../src" \
    --source "$root/sdk/crt0.s" --source "$here/battery.c" \
    --manifest "$out/MANIFEST" --out "$out/APPS/BATTERY.NLB"
