#!/bin/sh

set -eu

packages_tmp=$(mktemp)
trap 'rm -f "$packages_tmp"' EXIT

apt-ftparchive packages ./debs > "$packages_tmp"

awk '
{
    print

    if ($0 == "Package: com.m4fn3.myrtle") {
        print "SileoDepiction: https://mafu.dev/web/depictions/Myrtle.json"
    } else if ($0 == "Package: com.m4fn3.k2geisland") {
        print "SileoDepiction: https://mafu.dev/web/depictions/K2geIsland.json"
    } else if ($0 == "Package: com.m4fn3.k2gecamen") {
        print "SileoDepiction: https://mafu.dev/web/depictions/K2gecamen.json"
    } else if ($0 == "Package: com.m4fn3.k2ge3air") {
        print "SileoDepiction: https://mafu.dev/web/depictions/K2ge3Air.json"
    }
}
' "$packages_tmp" |
# The repo moved to https://mafu.dev on 2026-12-09. Older .deb files still carry
# https://m4fn3.github.io/repo/... in their control (Icon, SileoDepiction); point them at
# the new home here so every package, old or new, lists the mafu.dev URLs.
sed 's#https://m4fn3\.github\.io/repo/#https://mafu.dev/#g' > Packages

bzip2 -kf Packages
gzip -c Packages > Packages.gz
