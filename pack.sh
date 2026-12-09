#!/bin/sh

set -eu

packages_tmp=$(mktemp)
trap 'rm -f "$packages_tmp"' EXIT

apt-ftparchive packages ./debs > "$packages_tmp"

awk '
# Sileo depictions for tweaks whose older .deb files have no SileoDepiction in their control.
# Added only when the package stanza does not already carry one, so a .deb that has the field
# in its control (Mikkyy, and the other tweaks from their next releases) keeps its own value.
BEGIN {
    dep["com.m4fn3.myrtle"]     = "https://mafu.dev/web/depictions/Myrtle.json"
    dep["com.m4fn3.k2geisland"] = "https://mafu.dev/web/depictions/K2geIsland.json"
    dep["com.m4fn3.k2gecamen"]  = "https://mafu.dev/web/depictions/K2gecamen.json"
    dep["com.m4fn3.k2ge3air"]   = "https://mafu.dev/web/depictions/K2ge3Air.json"
}
function flush(    i, pkg, has) {
    pkg = ""; has = 0
    for (i = 1; i <= n; i++) {
        if (line[i] ~ /^Package: /) pkg = substr(line[i], 10)
        if (line[i] ~ /^SileoDepiction:/) has = 1
    }
    for (i = 1; i <= n; i++) {
        print line[i]
        if (!has && (pkg in dep) && line[i] ~ /^Package: /) print "SileoDepiction: " dep[pkg]
    }
    n = 0
}
/^$/ { flush(); print; next }
{ line[++n] = $0 }
END { flush() }
' "$packages_tmp" > Packages

bzip2 -kf Packages
gzip -c Packages > Packages.gz
