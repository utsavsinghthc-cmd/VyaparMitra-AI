set -eu
mkdir -p classes
java com.sun.tools.javac.Main -source 8 -target 8 -classpath "$JAR" -d classes Main.java
"$BT/d8" --lib "$JAR" --min-api 26 --output . $(find classes -name '*.class')
"$BT/aapt" package -f -M AndroidManifest.xml -S res -I "$JAR" -F raw.apk
zip -q raw.apk classes.dex
"$BT/zipalign" -f 4 raw.apk aligned.apk
"$BT/apksigner" sign --ks "$KEY" --ks-pass env:PASS --out VyaparMitra-AI.apk aligned.apk
"$BT/apksigner" verify --verbose VyaparMitra-AI.apk
