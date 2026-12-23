#!/usr/bin/env bash
set -euo pipefail
mkdir -p output/yandex-classes output/yandex-dex
javac -source 8 -target 8 -classpath "$ANDROID_HOME/platforms/android-35/android.jar" -d output/yandex-classes tools/vlessforu-build/YandexCaptchaWebView.java
mapfile -t helper_classes < <(find output/yandex-classes -name '*.class' -print)
"$ANDROID_HOME/build-tools/35.0.0/d8" --min-api 26 --lib "$ANDROID_HOME/platforms/android-35/android.jar" --output output/yandex-dex "${helper_classes[@]}"
cp output/yandex-dex/classes.dex output/classes2.dex
(cd output && zip -q vlessforu-custom-unsigned.apk classes2.dex)
unzip -l output/vlessforu-custom-unsigned.apk | grep -q 'classes2.dex'
