# expo-modules-jsi 58.0.x, Xcode 26.2+ (Swift 6.2) altında derlenmiyor: "sending 'slot' risks causing data races"
# (https://github.com/expo/expo/issues/52754). Düzeltme: işaretçi, yalın tamsayı olarak izole kapanışa geçirilir.
import sys, pathlib
p = pathlib.Path('mobile/node_modules/expo-modules-jsi/apple/Sources/ExpoModulesJSI/Runtime/Values/JavaScriptObject.swift')
s = p.read_text()
old1 = "    nonisolated(unsafe) let slot = buffer.baseAddress!\n"
new1 = "    let slot = buffer.baseAddress!\n    let slotAddress = UInt(bitPattern: slot)\n"
old2 = "      try JavaScriptActor.assumeIsolated {\n        try encode(JavaScriptValue.Slot(slot), runtime)\n"
new2 = "      try JavaScriptActor.assumeIsolated {\n        let slot = UnsafeMutablePointer<facebook.jsi.Value>(bitPattern: slotAddress)!\n        try encode(JavaScriptValue.Slot(slot), runtime)\n"
if old1 in s and old2 in s:
    p.write_text(s.replace(old1, new1).replace(old2, new2)); print('expo-modules-jsi yamalandı')
elif 'slotAddress' in s: print('zaten yamalı')
else: sys.exit('beklenen kod bulunamadı; yama gerekmiyor olabilir')
