#!/bin/sh
# Builds Second Wind's xNVSE plugin (SecondWind.dll) on Linux with MinGW and packs it as a mod.
#   secondwind/plugin/build.sh         -> secondwind/dist/Second Wind (plugin) layer 1.zip
#   secondwind/plugin/build.sh test    -> also runs the fake-xNVSE session test in Wine
# Needs: i686-w64-mingw32-gcc, zip; wine for the test.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/../dist"
NAME="Second Wind (plugin) layer 1"
STAGE="$OUT/stage-plugin/$NAME"
CFLAGS="-O2 -Wall -Wextra -Wno-unused-parameter -std=c11 -static-libgcc"
rm -rf "$OUT/stage-plugin"
mkdir -p "$STAGE/NVSE/plugins"
# shellcheck disable=SC2086
i686-w64-mingw32-gcc $CFLAGS -shared -s -o "$STAGE/NVSE/plugins/SecondWind.dll" "$HERE/secondwind.c" -lpsapi
# no C runtime beyond Windows' own DLLs: check what it imports
i686-w64-mingw32-objdump -p "$STAGE/NVSE/plugins/SecondWind.dll" | grep -E "DLL Name|NVSEPlugin_" | sed 's/^\s*/  /'
printf '%s\r\n' "; Second Wind (plugin). Read when the game starts." \
    "[Log]" "; How often a line with FPS, hitches and memory room is written to secondwind.log." \
    "IntervalSeconds=60" > "$STAGE/NVSE/plugins/SecondWind.ini"
cp "$HERE/README.txt" "$STAGE/README - Second Wind (plugin).txt"
if [ "$1" = "test" ]; then
    T="$OUT/test-plugin"
    rm -rf "$T" && mkdir -p "$T"
    i686-w64-mingw32-gcc -O1 -Wall -o "$T/test_host.exe" "$HERE/test_host.c" -static-libgcc
    cp "$STAGE/NVSE/plugins/SecondWind.dll" "$T/"
    WINEDEBUG=-all wine "$T/test_host.exe" "$(winepath -w "$T")"
fi
rm -f "$OUT/$NAME.zip"
(cd "$STAGE" && zip -qr "$OUT/$NAME.zip" .)
echo "built $OUT/$NAME.zip"
