# Azelun test ve yayın adımları

## Paketler
- iOS: `com.azelun.app` (Team 33N835G66U) · Android: `com.azelun.app`
- Uygulama adı (App Store): "Azelun: Regl Takvimi ve Burç"

## GitHub secret'ları (ehliyet-2027 ile aynı Apple anahtarı)
`ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` → main'e her push'ta iOS derlenip TestFlight'a yüklenir, Android test APK'sı Actions'ta indirilebilir.

## App Store Connect
- Yeni uygulama: paket `com.azelun.app`, SKU `azelun`, birincil dil Türkçe.
- Ürünler: otomatik yenilenen abonelik grubu "Burç+": `com.azelun.app.burcplus.aylik` (99,99 TL), `com.azelun.app.burcplus.yillik` (699,99 TL); tek seferlik (non-consumable) `com.azelun.app.rapor2027` (199,99 TL). Deneme yok.
- TestFlight iç test grubu "Ekip": cengizhangonul@gmail.com eklenir.

## RevenueCat (her uygulamada zorunlu)
- Yeni proje "Azelun": App Store uygulaması `com.azelun.app`, Play uygulaması `com.azelun.app`.
- Ürünler yukarıdaki üç kimlik; entitlement `burc_plus` (üçü de bağlı); offering `default`.
- App Store In-App Purchase Key (.p8) ve App Store Connect API anahtarı RevenueCat'e yüklenir; App Store Server Notifications (Production ve Sandbox) adresi RevenueCat'in verdiği adres olur.
- Google Play: servis hesabı JSON'u ve Real-time developer notifications RevenueCat'e bağlanır.
- Herkese açık SDK anahtarları `mobile/app.json > extra.revenuecat.ios` (appl_…) ve `.android` (goog_…) alanına yazılır.
- Uygulama her satın almada ve geri yüklemede mağaza kanıtını RevenueCat'e bildirir (müşteri kimliği `azl_<cihaz kimliği>`).

## Google Play
- Yeni uygulama `com.azelun.app`, aynı ürün kimlikleri; kapalı test kanalı. Test kullanıcıları yalnızca Reddit'ten.
