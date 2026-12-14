#!/usr/bin/env bash
set -euo pipefail

. "$(cd "$(dirname "$0")" && pwd)/restart-scope.sh"

fail() {
    echo "not ok - $*" >&2
    exit 1
}

expect() {
    local got
    got=$(restart_scope <<<"$2")
    [ "$got" = "$1" ] || fail "$3, got: $got"
    echo "ok - $3"
}

expect none "client/scripts/table/AreaSet.bin
client/texture/sea.bmp" "only the original client changed: nothing restarts"

expect signup "openpko-version" "only the pin changed: only the signup page rebuilds"

expect signup "web/signup/signup.py
web/signup/Dockerfile" "only the signup page changed: only the signup page rebuilds"

expect signup "client/scripts/table/AreaSet.bin
openpko-version" "the original client and the pin changed: only the signup page rebuilds"

expect all "client/scripts/table/AreaSet.bin
openpko-version
web/signup/signup.py
compose.yaml" "a mix with other paths restarts everything"

expect all "content/GameServer/cmd.cfg" "a content change restarts everything"

expect all "openpko-version-old" "a path that only starts like the pin restarts everything"

expect all "" "the first deploy, with no earlier deploy, restarts everything"

echo "restart-scope tests passed"
