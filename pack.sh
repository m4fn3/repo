#!/bin/sh

set -eu

packages_tmp=$(mktemp)
trap 'rm -f "$packages_tmp"' EXIT

apt-ftparchive packages ./debs > "$packages_tmp"

awk '
# Our own tweaks: the description page (SileoDepiction) and the icon in this index point at mafu.dev
# with "?src=repo&v=<version>", so the access log can tell a view that came from the index of this repo
# (and which version the index on the device has) from one that came from the control inside the .deb
# (installed packages, or other repos that rebuilt their index from the .deb).
# Only this index changes: the .deb control (and the dpkg record, which the tweaks check) keeps its values.
BEGIN {
    dep["com.m4fn3.myrtle"]     = "Myrtle"
    dep["com.m4fn3.k2geisland"] = "K2geIsland"
    dep["com.m4fn3.k2gecamen"]  = "K2gecamen"
    dep["com.m4fn3.k2ge3air"]   = "K2ge3Air"
    dep["com.m4fn3.mikkyy"]     = "Mikkyy"
    dep["com.m4fn3.mikkyy.pro"] = "MikkyyPro"
    icon["com.m4fn3.myrtle"]     = "Myrtle"
    icon["com.m4fn3.k2geisland"] = "K2geIsland"
    icon["com.m4fn3.k2gecamen"]  = "K2gecamen"
    icon["com.m4fn3.k2ge3air"]   = "K2ge3Air"
    icon["com.m4fn3.k2ge3"]      = "K2ge3"
    icon["com.m4fn3.mikkyy"]     = "Mikkyy"
    icon["com.m4fn3.mikkyy.pro"] = "Mikkyy"
}
function flush(    i, pkg, ver, q) {
    pkg = ""; ver = ""
    for (i = 1; i <= n; i++) {
        if (line[i] ~ /^Package: /) pkg = substr(line[i], 10)
        if (line[i] ~ /^Version: /) ver = substr(line[i], 10)
    }
    q = "?src=repo&v=" ver
    for (i = 1; i <= n; i++) {
        if ((pkg in dep) && line[i] ~ /^SileoDepiction:/) continue
        if ((pkg in icon) && line[i] ~ /^Icon:/) continue
        print line[i]
        if (line[i] ~ /^Package: /) {
            if (pkg in dep)  print "SileoDepiction: https://mafu.dev/web/depictions/" dep[pkg] ".json" q
            if (pkg in icon) print "Icon: https://mafu.dev/web/images/" icon[pkg] ".png" q
        }
    }
    n = 0
}
/^$/ { flush(); print; next }
{ line[++n] = $0 }
END { flush() }
' "$packages_tmp" > Packages

# Name / Description per device language (tools/l10n.json). Writes Packages (English) and
# l10n/<lang>/Packages; the mafu.dev Worker picks one by the request's Accept-Language.
python3 tools/l10n_packages.py Packages

for p in Packages l10n/*/Packages; do
    bzip2 -kf "$p"
    gzip -c "$p" > "$p.gz"
done
