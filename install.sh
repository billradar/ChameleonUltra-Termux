#!/data/data/com.termux/files/usr/bin/bash
set -eu
: "${PREFIX:?Run inside Termux}"
cd "$(dirname "$0")"
src="$(pwd -P)/chameleon"
dest="$PREFIX/bin/cu-termux"
ours() { [ -L "$dest" ] && [ "$(realpath "$dest")" = "$src" ]; }
case "${1:-install}" in
remove)
    if ours; then unlink "$dest"
    elif [ -e "$dest" ] || [ -L "$dest" ]; then echo "Unrelated command preserved" >&2; exit 1; fi
    exit 0 ;;
install) ;;
*) echo 'Usage: bash install.sh [install|remove]' >&2; exit 2 ;;
esac
root=${CU_SCRIPT_DIR:-"$HOME/ChameleonUltra/software/script"}
test -f "$root/chameleon_cli_main.py" && test -x "$root/venv/bin/python" || {
    echo "Missing CLI or venv under $root" >&2; exit 1; }
command -v termux-usb >/dev/null || { echo 'Install termux-api' >&2; exit 1; }
"$root/venv/bin/python" -c 'import serial, ctypes; ctypes.CDLL("libusb-1.0.so")'
chmod +x "$src"
if ! ours; then ln -sT "$src" "$dest"; fi
echo "Ready: cu-termux"
