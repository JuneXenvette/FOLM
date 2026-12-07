#!/bin/bash
# Build FOLM's Flatpak on this PC without flatpak-builder, from the same manifest Flathub builds
# (io.github.JuneXenvette.FOLM.json: the same pinned, checksum-checked sources and the same permissions).
# FOLM compiles nothing, so the installed org.freedesktop.Platform runtime is enough; wheels are unpacked
# instead of going through pip (the Platform has no pip; Flathub's build uses pip from the Sdk).
#
#   packaging/flatpak/build-local.sh            build dist/FOLM-<version>.flatpak
#   packaging/flatpak/build-local.sh --install  ... and install it for this user (flatpak install --user)
set -Eeuo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/packaging/flatpak"
MANIFEST="$HERE/io.github.JuneXenvette.FOLM.json"
BUILD="${BUILD_DIR:-$ROOT/build}/flatpak"
CACHE="${BUILD_DIR:-$ROOT/build}/cache"
OUT="${OUT_DIR:-$ROOT/dist}"
VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$ROOT/folm_core/version.py")"
field() { python3 -I -c 'import json,sys; m=json.load(open(sys.argv[1])); print(eval(sys.argv[2], {"m": m}))' "$MANIFEST" "$1"; }
APP="$(field 'm["id"]')"
RUNTIME="$(field 'm["runtime"]')"
RVER="$(field 'm["runtime-version"]')"
say() { printf '\n== %s\n' "$*"; }
mod() { echo "next(x for x in m[\"modules\"] if x[\"name\"] == \"$1\")"; }   # a module, by name

flatpak info "$RUNTIME//$RVER" >/dev/null 2>&1 || {
  echo "$RUNTIME $RVER isn't installed. Install it with:  flatpak install --user flathub $RUNTIME//$RVER" >&2; exit 1; }

fetch() {          # fetch URL SHA256 -> path in the cache, downloaded once and always checksum-checked
  local url="$1" sum="$2" file="$CACHE/${1##*/}"
  if [ ! -f "$file" ]; then
    curl -fL --retry 3 --silent --show-error -o "$file.part" "$url"
    mv "$file.part" "$file"
  fi
  echo "$sum  $file" | sha256sum -c --quiet - >/dev/null 2>&1 || { rm -f "$file"; echo "checksum mismatch: ${url##*/}" >&2; exit 1; }
  echo "$file"
}

mkdir -p "$CACHE" "$OUT"
rm -rf "$BUILD"
mkdir -p "$BUILD"
flatpak build-init "$BUILD/app" "$APP" "$RUNTIME" "$RUNTIME" "$RVER" >/dev/null
FILES="$BUILD/app/files"
PYVER="$(flatpak run --command=python3 "$RUNTIME//$RVER" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
SITE="$FILES/lib/python$PYVER/site-packages"

say "32-bit support (mount points for the runtime's i386 extensions, for 32-bit Windows tools)"
mkdir -p "$FILES/lib/i386-linux-gnu/GL"
install -Dm644 /dev/stdin "$FILES/etc/ld.so.conf" < <(field "$(mod i386-support)"'["sources"][0]["contents"]')

say "Python packages (wheels, as pinned in the manifest)"
mkdir -p "$SITE"
while IFS='|' read -r url sum; do
  python3 -I -m zipfile -e "$(fetch "$url" "$sum")" "$SITE"
done < <(field '"\n".join(s["url"] + "|" + s["sha256"] for s in '"$(mod python-deps)"'["sources"])')

say "7-Zip"
while IFS='|' read -r url sum; do
  mkdir -p "$BUILD/7z" && tar -xJf "$(fetch "$url" "$sum")" -C "$BUILD/7z" 7zzs License.txt
done < <(field '"\n".join(s["url"] + "|" + s["sha256"] for s in '"$(mod 7zip)"'["sources"])')
install -Dm755 "$BUILD/7z/7zzs" "$FILES/bin/7zz"
install -Dm644 "$BUILD/7z/License.txt" "$FILES/share/doc/7-Zip/License.txt"

say "FOLM $VERSION"
# The manifest's own build commands for FOLM, with /app pointed at the build folder.
cd "$ROOT"
while IFS= read -r cmd; do
  bash -c "${cmd// \/app\// $FILES/}"   # only the /app/ path itself, not the "/app" in share/applications
done < <(field '"\n".join(c for c in '"$(mod folm)"'["build-commands"] if not c.startswith("python3 -m compileall"))')
while IFS= read -r pat; do              # the manifest's cleanup list, as flatpak-builder applies it
  for f in $FILES$pat; do rm -rf "$f"; done
done < <(field '"\n".join(m["cleanup"])')
flatpak build "$BUILD/app" python3 -m compileall -q /app/share/folm "/app/lib/python$PYVER/site-packages" >/dev/null

say "Permissions (from the manifest)"
mapfile -t ARGS < <(field '"\n".join(m["finish-args"])')
mapfile -t EXT < <(field '"\n".join("--extension=%s=%s=%s" % (n, k, str(v).lower() if isinstance(v, bool) else v)
                                     for n, e in m.get("add-extensions", {}).items() for k, v in e.items())')
flatpak build-finish "$BUILD/app" --command="$(field 'm["command"]')" "${ARGS[@]}" "${EXT[@]}" >/dev/null
printf '  %s\n' "${ARGS[@]}"

say "Self-test inside the sandbox"
flatpak build "$BUILD/app" sh -c 'QT_QPA_PLATFORM=offscreen FOLM_7Z=/app/bin/7zz python3 -s -B /app/share/folm/folm_gui.py --self-test'

say "Bundle"
flatpak build-export "$BUILD/repo" "$BUILD/app" >/dev/null
NAME="FOLM-$VERSION.flatpak"
flatpak build-bundle "$BUILD/repo" "$OUT/$NAME" "$APP"
(cd "$OUT" && sha256sum "$NAME" > "$NAME.sha256")
say "Done: $OUT/$NAME ($(du -h "$OUT/$NAME" | cut -f1))"
if [ "${1:-}" = "--install" ]; then
  flatpak install --user --reinstall -y --noninteractive "$OUT/$NAME"
  echo "Installed. Start it from the app menu, or:  flatpak run $APP"
fi
