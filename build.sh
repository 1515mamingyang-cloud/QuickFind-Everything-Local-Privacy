#!/bin/bash
set -euo pipefail
arch=${1:-$(uname -m)}
case $arch in arm64) cpu=aarch64;; x86_64) cpu=x86_64;; *) exit 2;; esac
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export UV_PYTHON_INSTALL_DIR="$tmp/python"
uv python install "cpython-3.12-macos-$cpu-none"
app="$tmp/stage/QuickFind.app"
res="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$res"
cp -R "$tmp"/python/cpython-3.12.*-macos-"$cpu"-none/ "$res/Runtime"
exe="$res/Runtime/bin/python3.12"
file "$exe" | grep "$arch"
cp main.py marks.py events.py indexer.py engine.py cocoa.py LICENSE "$res/"
ln -s /Applications "$tmp/stage/Applications"
mkdir "$tmp/Q.iconset"
for n in 16 32 128 256 512; do
 sips -z "$n" "$n" icon.png --out "$tmp/Q.iconset/icon_${n}x${n}.png"
 sips -z "$((2*n))" "$((2*n))" icon.png --out "$tmp/Q.iconset/icon_${n}x${n}@2x.png"
done
iconutil -c icns "$tmp/Q.iconset" -o "$res/QuickFind.icns"
C="$app/Contents"
cat > "$C/MacOS/QuickFind" <<'EOF'
#!/bin/sh
umask 077
cd "$(dirname "$0")/../Resources" || exit 1
exec "$PWD/Runtime/bin/python3.12" -I -S -B "$PWD/main.py" "$@"
EOF
chmod +x "$C/MacOS/QuickFind"
cp Info.plist "$C/"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
if [[ "$arch" == "$(uname -m)" ]]; then
 "$exe" -I -B -S tests.py
 "$C/MacOS/QuickFind" --smoke
fi
out="QuickFind-0.4.0-$arch.dmg"
hdiutil create -srcfolder "$tmp/stage" -volname QuickFind -format UDZO "$out"
hdiutil verify "$out"
