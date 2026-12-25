#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
root="$stage/data/data/com.termux/files/usr"
mkdir -p "$stage/DEBIAN" "$root/bin" "$root/lib/cu-termux"
chmod 755 "$stage" "$stage/DEBIAN"
install -m755 chameleon "$root/lib/cu-termux/"
install -m644 cu_direct.py cu_termux.py "$root/lib/cu-termux/"
ln -s ../lib/cu-termux/chameleon "$root/bin/cu-termux"
cat > "$stage/DEBIAN/control" <<'CONTROL'
Package: cu-termux
Version: 0.2.0
Architecture: all
Maintainer: ChameleonUltra-Termux contributors <billradar@users.noreply.github.com>
Depends: bash, coreutils, python, libusb, termux-api
Description: USB launcher for an existing Chameleon Ultra CLI virtual environment
CONTROL
dpkg-deb --root-owner-group -Zxz --build "$stage" cu-termux_0.2.0_all.deb
