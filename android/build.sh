#!/usr/bin/env bash
# ORION LINK 安卓 App 构建脚本（无 Gradle）：aapt2 + javac + d8 + zipalign + apksigner
# 需要：JDK 17、Android SDK platform 34、build-tools 34.0.0
# 用法：JAVA_HOME=... ANDROID_SDK_ROOT=... ./build.sh
set -euo pipefail
cd "$(dirname "$0")"

JAVA_HOME="${JAVA_HOME:?请设置 JAVA_HOME（JDK 17）}"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:?请设置 ANDROID_SDK_ROOT}}"
BT="$SDK/build-tools/34.0.0"
ANDROID_JAR="$SDK/platforms/android-34/android.jar"
export PATH="$JAVA_HOME/bin:$PATH"

rm -rf build && mkdir -p build/compiled build/gen build/classes build/dex

echo "[1/6] 编译资源"
"$BT/aapt2" compile --dir res -o build/compiled/res.zip

echo "[2/6] 链接资源 + 清单"
"$BT/aapt2" link -o build/unsigned.apk \
  -I "$ANDROID_JAR" \
  --manifest AndroidManifest.xml \
  --java build/gen \
  build/compiled/res.zip

echo "[3/6] 编译 Java"
find src build/gen -name "*.java" > build/sources.txt
javac -encoding UTF-8 -source 17 -target 17 \
  -cp "$ANDROID_JAR" -d build/classes @build/sources.txt

echo "[4/6] 转 dex"
"$BT/d8" --lib "$ANDROID_JAR" --min-api 26 --output build/dex \
  $(find build/classes -name "*.class")
cd build/dex && zip -q ../unsigned.apk classes.dex && cd ../..

echo "[5/6] 对齐"
"$BT/zipalign" -f -p 4 build/unsigned.apk build/aligned.apk

echo "[6/6] 签名（自签名，仅供侧载）"
if [ ! -f orion-link.keystore ]; then
  keytool -genkeypair -keystore orion-link.keystore -alias orion \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass orionlink -keypass orionlink \
    -dname "CN=ORION LINK, O=Open Source, C=CN"
fi
"$BT/apksigner" sign --ks orion-link.keystore \
  --ks-pass pass:orionlink --key-pass pass:orionlink \
  --out orion-link.apk build/aligned.apk
"$BT/apksigner" verify --verbose orion-link.apk | head -5
ls -lh orion-link.apk
echo "完成：$(pwd)/orion-link.apk"
