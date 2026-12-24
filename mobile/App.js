// Azelun uygulama kabuğu: arayüz uygulamaya gömülü web katmanında (WebView) çalışır, internet gerekmez.
// Kabuk yalnızca telefona özel işleri yapar:
//  - Abonelik (aylık / yıllık) ve tek seferlik rapor: satın alma App Store'da veya Google Play'de yapılır.
//    Ürün adı, süresi, fiyatı ve deneme bilgisi mağazadan okunur ve web katmanına "iap-products" olarak verilir;
//    Premium durumu telefondaki geçerli haklardan okunur ve "ent" olarak verilir.
//  - "Satın alımları geri yükle"
//  - Dış bağlantılar (kullanım koşulları, gizlilik, destek, abonelik yönetimi) Safari / tarayıcıda açılır.
//  - Cihaz dili ve ülkesi web katmanına verilir (WKWebView'da navigator.language uygulama paketinin diline bağlıdır).
import React, { useRef, useEffect, useState } from 'react';
import { StyleSheet, Platform, Linking, View, Text, Pressable, AppState, Settings, I18nManager, Share, Keyboard, useColorScheme } from 'react-native';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';
import { StatusBar } from 'expo-status-bar';
import { WebView } from 'react-native-webview';
import * as Notifications from 'expo-notifications';
import Constants from 'expo-constants';
import { initConnection, fetchProducts, requestPurchase, finishTransaction, purchaseUpdatedListener, purchaseErrorListener, getAvailablePurchases, getTransactionJwsIOS, getStorefront, isEligibleForIntroOfferIOS } from 'expo-iap';

import html from './appHtml';
const HOST = 'azelun.app';
const SUBS = ['com.azelun.app.burcplus.aylik', 'com.azelun.app.burcplus.yillik'];
const ONCE = ['com.azelun.app.rapor2027'];
const SKUS = [...SUBS, ...ONCE];

// Cihaz dili ve ülkesi (kullanıcının telefon ayarı). iOS: AppleLanguages / AppleLocale; Android: yerel ayar kimliği.
function deviceLocale() {
  let lang = '', loc = '', test = '';
  try {
    if (Platform.OS === 'ios') {
      const l = Settings.get('AppleLanguages'); lang = (Array.isArray(l) && l[0]) || '';
      loc = String(Settings.get('AppleLocale') || '');
      test = String(Settings.get('azelunTest') || '');   // yalnızca derleme sınamasında başlatma argümanıyla gelir
    } else {
      loc = String((I18nManager.getConstants() || {}).localeIdentifier || ''); lang = loc.replace('_', '-');
    }
  } catch (e) { }
  if (!lang) { try { lang = Intl.DateTimeFormat().resolvedOptions().locale || '' } catch (e) { } }
  const rg = /[-_]([A-Za-z]{2})(?=$|[-_@.])/.exec(loc) || /[-_]([A-Za-z]{2})(?=$|[-_@.])/.exec(lang);
  return { lang: String(lang || ''), region: rg ? rg[1].toUpperCase() : '', test: /^[a-z-]{2,12}$/.test(test) ? test : '' };
}
const DEV = deviceLocale();
const TZ_TR = (() => { try { return /^(Europe\/Istanbul|Asia\/Istanbul|Turkey)$/.test(Intl.DateTimeFormat().resolvedOptions().timeZone || '') } catch (e) { return false } })();
const EN = !(/^tr\b/i.test(DEV.lang) || DEV.region === 'TR' || TZ_TR);

// RevenueCat: satışlar ve yüklemeler RevenueCat panelinde görünsün diye uygulama açılışında rastgele uygulama kimliği
// kaydedilir, her satın alma (ve geri yükleme) mağaza kanıtıyla birlikte bildirilir. Anahtar, uygulamaya gömülebilen
// herkese açık SDK anahtarıdır (appl_ / goog_). Yenilemeleri RevenueCat, App Store Server Notifications ve Google RTDN
// ile kendisi izler. Buradaki hiçbir hata satın almayı ya da uygulamayı etkilemez.
const RC_KEY = (Constants.expoConfig?.extra?.revenuecat || {})[Platform.OS] || '';
const RC_UUID = /^[0-9a-f-]{36}$/i;
const rcUser = uid => (RC_UUID.test(uid || '') ? 'azl_' + uid : '');
async function rcFetch(path, init) {
  const ctl = new AbortController(); const tm = setTimeout(() => ctl.abort(), 8000);
  try {
    return await fetch('https://api.revenuecat.com/v1' + path, { ...init, signal: ctl.signal,
      headers: { Authorization: `Bearer ${RC_KEY}`, 'X-Platform': Platform.OS, 'Content-Type': 'application/json', ...(init && init.headers) } });
  } finally { clearTimeout(tm) }
}
async function rcHello(uid) {
  const u = rcUser(uid); if (!RC_KEY || !u) return false;
  try { const r = await rcFetch('/subscribers/' + encodeURIComponent(u), { method: 'GET' }); return !!(r && r.ok) } catch (e) { return false }
}
// true: RevenueCat makbuzu kabul etti
async function toRevenueCat(p, uid) {
  if (!RC_KEY || !p) return false;
  try {
    let token = '';
    if (Platform.OS === 'ios') { try { token = (await getTransactionJwsIOS(p.productId)) || '' } catch (e) { } if (!token) token = p.purchaseToken || '' }
    else token = p.purchaseToken || p.purchaseTokenAndroid || '';
    if (!token) return false;
    const r = await rcFetch('/receipts', { method: 'POST', body: JSON.stringify({ app_user_id: rcUser(uid) || 'azl_unknown', fetch_token: token, product_id: p.productId }) });
    return !!(r && r.ok);
  } catch (e) { return false }
}

const errCode = e => String((e && (e.code || e.message)) || e || 'error').slice(0, 120);
const sleep = ms => new Promise(r => setTimeout(r, ms));

// Mağaza ürününü web katmanının beklediği sade biçime çevirir.
function normProduct(x) {
  const id = x.id || x.productId;
  const o = { id, price: x.displayPrice || x.localizedPrice || '', amount: typeof x.price === 'number' ? x.price : null, cur: x.currency || '', per: '', pern: 1, intro: null };
  try {
    if (Platform.OS === 'ios') {
      const u = x.subscriptionPeriodUnitIOS;
      if (u && u !== 'empty') { o.per = u; o.pern = +x.subscriptionPeriodNumberIOS || 1 }
      const n = +x.introductoryPriceNumberOfPeriodsIOS || 0, iu = x.introductoryPriceSubscriptionPeriodIOS;
      if (x.introductoryPricePaymentModeIOS === 'free-trial' && n > 0 && iu && iu !== 'empty') o.intro = { n, unit: iu };
      o.group = x.subscriptionGroupIdIOS || '';
    } else {
      const U = { D: 'day', W: 'week', M: 'month', Y: 'year' };
      const iso = s => { const m = /^P(\d+)([DWMY])$/.exec(String(s || '')); return m ? { n: +m[1], unit: U[m[2]] } : null };
      for (const of of (x.subscriptionOffers || [])) {
        const ph = (of.pricingPhasesAndroid && of.pricingPhasesAndroid.pricingPhaseList) || [];
        if (!ph.length) continue;
        const last = iso(ph[ph.length - 1].billingPeriod);
        if (last && !o.per) { o.per = last.unit; o.pern = last.n; o.price = ph[ph.length - 1].formattedPrice || o.price }
        const free = ph.length > 1 && String(ph[0].priceAmountMicros) === '0' ? iso(ph[0].billingPeriod) : null;
        if (free && !o.intro) { o.intro = free; o.price = ph[ph.length - 1].formattedPrice || o.price }
      }
    }
  } catch (e) { }
  return o;
}

// Android: uygulama ekranın kenarına kadar uzanır; içerik durum çubuğunun, alttaki gezinme düğmelerinin ve klavyenin altında kalmasın.
// Klavye yüksekliği gezinme çubuğunu içermez, o yüzden ikisi toplanır. iPhone'da kenarları web katmanı kendisi ayarlar.
function Kenar({ style, children }) {
  const ins = useSafeAreaInsets(); const [klavye, setKlavye] = useState(0);
  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const a = Keyboard.addListener('keyboardDidShow', e => setKlavye(Math.max(0, e?.endCoordinates?.height || 0)));
    const k = Keyboard.addListener('keyboardDidHide', () => setKlavye(0));
    return () => { a.remove(); k.remove() };
  }, []);
  return <View style={[style, Platform.OS === 'android' && { paddingTop: ins.top, paddingLeft: ins.left, paddingRight: ins.right, paddingBottom: ins.bottom + klavye }]}>{children}</View>;
}
export default function App() { return <SafeAreaProvider><Uygulama /></SafeAreaProvider> }

function Uygulama() {
  const koyu = useColorScheme() === 'dark';
  const web = useRef(null);
  // Android: bellek dolunca sistem web görünümünü kapatır; ekran boş kalmasın diye yeniden kurulur (dakikada en çok 3 kez)
  const [webNo, setWebNo] = useState(0); const dustu = useRef([]);
  function webYenile() { const t = Date.now(); dustu.current = dustu.current.filter(x => t - x < 60000); if (dustu.current.length < 3) { dustu.current.push(t); setWebNo(n => n + 1) } }
  const send = (name, payload) => web.current?.injectJavaScript(`window.__native && window.__native(${JSON.stringify(name)}, ${JSON.stringify(payload)}); true;`);
  const iap = useRef({ ready: false, conn: false, products: [], raw: {}, err: '', sf: '', buying: null, uid: '', sent: {}, done: {}, hello: 0, loading: null });

  async function connect() {
    if (iap.current.conn) return true;
    try { await initConnection(); iap.current.conn = true } catch (e) { iap.current.err = errCode(e) }
    return iap.current.conn;
  }

  // Ürünler mağazadan okunur; boş dönerse kısa aralıkla yeniden denenir (ağ / mağaza gecikmesi).
  async function loadProductsOnce() {
    const st = iap.current; let err = '';
    await connect();
    const one = async (skus, type) => { try { return (await fetchProducts({ skus, type })) || [] } catch (e) { err = err || errCode(e); return [] } };
    const list = [...(await one(SUBS, 'subs')), ...(await one(ONCE, 'in-app'))];
    const raw = {}; const products = [];
    for (const x of list) { const id = x && (x.id || x.productId); if (!id || raw[id]) continue; raw[id] = x; products.push(normProduct(x)) }
    if (products.length) {
      st.raw = raw; st.products = products; st.ready = true; st.err = '';
      if (Platform.OS === 'ios') {
        const g = (products.find(p => p.group) || {}).group;
        if (g) { try { const ok = await isEligibleForIntroOfferIOS(g); if (typeof ok === 'boolean') products.forEach(p => { if (p.intro) p.elig = ok }) } catch (e) { } }
      }
    } else { st.ready = false; st.err = err || 'no-products' }
    try { const sf = await getStorefront(); if (sf) st.sf = String(sf) } catch (e) { }
    return st.ready;
  }
  function loadProducts(force) {
    const st = iap.current;
    if (st.ready && !force) return Promise.resolve(true);
    if (!st.loading) {
      st.loading = (async () => {
        for (let i = 0; i < 3; i++) { if (await loadProductsOnce()) break; if (i < 2) await sleep(900 * (i + 1)) }
        return st.ready;
      })().finally(() => { st.loading = null });
    }
    return st.loading;
  }
  const pushProducts = () => send('iap-products', { ok: iap.current.ready, products: iap.current.products, error: iap.current.ready ? '' : iap.current.err, sf: iap.current.sf });

  // Geçerli hak var mı? (iOS: StoreKit'in güncel hakları, Android: Play'deki etkin satın alımlar)
  async function entitlement() {
    try {
      const list = await getAvailablePurchases({ onlyIncludeActiveItemsIOS: true });
      const now = Date.now();
      const act = (list || []).filter(p => p && SKUS.includes(p.productId) && p.purchaseState !== 'pending' && !p.isSuspendedAndroid && (!p.expirationDateIOS || +p.expirationDateIOS > now));
      iap.current.active = act;
      const sub = act.find(p => SUBS.includes(p.productId));
      if (act.length) return { ok: true, active: true, sku: (sub || act[0]).productId };
      // Yeni satın alma StoreKit listesine birkaç saniye geç düşebilir: bu oturumda az önce tamamlanan satın alma
      // 30 dakika boyunca etkin sayılır, böylece uygulama mağaza penceresinden dönünce kilit geri kapanmaz.
      const r = iap.current.recent;
      if (r && now - r.at < 30 * 60 * 1000) return { ok: true, active: true, sku: r.sku };
      return { ok: true, active: false, sku: null };
    } catch (e) { return { ok: false, active: null, error: errCode(e) } }
  }
  const pushEnt = async () => send('ent', await entitlement());

  // Tamamlanan satın alma: işlem kapatılır, RevenueCat'e bildirilir, hak web katmanına verilir. Aynı işlem bir kez işlenir.
  async function onPurchased(p) {
    if (!p || !SKUS.includes(p.productId)) return;
    const st = iap.current;
    if (p.purchaseState === 'pending') { if (st.buying) { st.buying = null; send('iap-buy', { ok: false, pending: true }) } return }
    const k = String(p.transactionId || p.id || p.purchaseToken || p.productId);
    if (st.done[k]) return; st.done[k] = 1;
    st.recent = { sku: p.productId, at: Date.now() };
    try { await finishTransaction({ purchase: p, isConsumable: false }) } catch (e) { }
    const mine = !!st.buying; st.buying = null;
    await toRevenueCat(p, st.uid);   // en çok 8 sn; hata satın almayı etkilemez
    const ent = await entitlement();
    send('ent', ent.ok && ent.active ? ent : { ok: true, active: true, sku: p.productId });
    if (mine) send('iap-buy', { ok: true, sku: p.productId });
  }

  useEffect(() => {
    let up, er, sub;
    (async () => {
      try {
        await connect();
        up = purchaseUpdatedListener(p => { onPurchased(p) });
        er = purchaseErrorListener(e => {
          if (!iap.current.buying) return;
          const msg = errCode(e); iap.current.buying = null;
          send('iap-buy', { ok: false, cancelled: /cancel/i.test(msg), error: msg });
        });
        await loadProducts();
        pushProducts();
        await pushEnt();
      } catch (e) { send('ent', { ok: false, active: null }) }
    })();
    sub = AppState.addEventListener('change', s => { if (s === 'active') pushEnt() });
    return () => { up?.remove?.(); er?.remove?.(); sub?.remove?.() };
  }, []);

  async function buy(sku) {
    const st = iap.current;
    if (st.buying && Date.now() - (st.buyAt || 0) < 120000) return;   // süren bir satın alma var
    st.buying = null;
    if (!st.ready || !st.raw[sku]) { await loadProducts(true); pushProducts(); if (!st.ready || !st.raw[sku]) return send('iap-buy', { ok: false, error: 'not-ready', detail: st.err || 'no-product' }) }
    st.buying = sku; st.buyAt = Date.now();
    try {
      const raw = st.raw[sku] || {};
      const offers = (raw.subscriptionOffers || raw.subscriptionOfferDetailsAndroid || []).map(o => ({ sku, offerToken: o.offerTokenAndroid || o.offerToken })).filter(o => o.offerToken);
      const sub = SUBS.includes(sku);
      const res = await requestPurchase({ request: { apple: { sku, andDangerouslyFinishTransactionAutomatically: false }, google: sub ? { skus: [sku], subscriptionOffers: offers.slice(0, 1) } : { skus: [sku] } }, type: sub ? 'subs' : 'in-app' });
      // Sonuç hem dinleyiciyle hem dönüş değeriyle gelebilir; ikisi de aynı yerde, bir kez işlenir.
      for (const p of (Array.isArray(res) ? res : res ? [res] : [])) await onPurchased(p);
      // iOS'ta satın alma çağrısı işlem bitince döner. Ne sonuç ne hata geldiyse (ör. onay bekleyen ödeme):
      // hak denetlenir, arayüz serbest bırakılır. Android'de sonuç dinleyicilerden gelir.
      if (Platform.OS === 'ios') await sleep(2500);
      if (Platform.OS === 'ios' && st.buying === sku) {
        const ent = await entitlement(); st.buying = null;
        if (ent.ok && ent.active && (ent.sku === sku || (st.active || []).some(p => p.productId === sku))) { send('ent', ent); send('iap-buy', { ok: true, sku }) }
        else send('iap-buy', { ok: false, cancelled: true });
      }
    } catch (err) {
      if (st.buying) { st.buying = null; const msg = errCode(err); send('iap-buy', { ok: false, cancelled: /cancel/i.test(msg), error: msg }) }
    }
  }

  async function onMessage(e) {
    let m; try { m = JSON.parse(e.nativeEvent.data) } catch (err) { return }
    const st = iap.current;
    if (typeof m.uid === 'string' && RC_UUID.test(m.uid)) {
      st.uid = m.uid;
      // açılışta (oturum başına bir kez) RevenueCat'e kayıt: her yeni yükleme panelde görünür
      if (!st.hello) { st.hello = 1; rcHello(m.uid).then(ok => { if (!ok) st.hello = 0 }) }
    }
    if (m.type === 'caps') return send('caps', { iap: true, platform: Platform.OS, version: Constants.expoConfig?.version, lang: DEV.lang, region: DEV.region });
    if (m.type === 'iap-products') { await loadProducts(!st.ready); return pushProducts() }
    if (m.type === 'iap-buy') { if (!SKUS.includes(m.sku)) return send('iap-buy', { ok: false, error: 'unknown-sku' }); return buy(m.sku) }
    if (m.type === 'iap-restore' || m.type === 'ent') {
      const r = await entitlement(); send('ent', r); if (m.type === 'iap-restore') send('iap-restore', r);
      // etkin hak RevenueCat'e (oturum başına bir kez) bildirilir: başka cihazdan geri yükleme de panelde görünür
      for (const p of st.active || []) { const k = String(p.transactionId || p.id || p.productId); if (!st.sent[k]) { st.sent[k] = 1; toRevenueCat(p, st.uid).then(ok => { if (!ok) delete st.sent[k] }) } }
      return;
    }
    if (m.type === 'notif') {
      try {
        // Android 13+: kanal kurulmadan izin penceresi açılmaz
        if (Platform.OS === 'android') await Notifications.setNotificationChannelAsync('default', { name: 'Azelun', importance: Notifications.AndroidImportance.DEFAULT });
        let ps = await Notifications.getPermissionsAsync();
        if (!ps.granted) ps = await Notifications.requestPermissionsAsync();
        if (!ps.granted) return send('notif', { ok: false });
        await Notifications.cancelAllScheduledNotificationsAsync();
        const en = m.lang === 'en';
        await Notifications.scheduleNotificationAsync({
          content: { title: 'Azelun', body: en ? 'Your horoscope for today is ready.' : 'Bugünkü burç yorumun hazır.' },
          trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour: 9, minute: 0 },
        });
        return send('notif', { ok: true });
      } catch (err) { return send('notif', { ok: false, error: String(err && err.message || err) }) }
    }
    if (m.type === 'manage-subs') {
      const url = Platform.OS === 'ios' ? 'https://apps.apple.com/account/subscriptions' : 'https://play.google.com/store/account/subscriptions?package=com.azelun.app';
      Linking.openURL(url).catch(() => {}); return;
    }
    if (m.type === 'open-url' && typeof m.url === 'string' && /^(https|mailto):/.test(m.url)) { Linking.openURL(m.url).catch(() => {}); return }
    if (m.type === 'share' && typeof m.text === 'string' && m.text.length < 2000000) { Share.share({ message: m.text }).catch(() => {}); return }
  }

  // uygulamanın kendi sitesi dışındaki her bağlantı tarayıcıda açılır
  function onNav(req) {
    const u = req.url || '';
    if (u.startsWith('about:') || u.startsWith('blob:') || u.startsWith('data:') || u === 'https://azelun.app/') return true;
    try { if (new global.URL(u).host === HOST) return true } catch (e) { }
    Linking.openURL(u).catch(() => {});
    return false;
  }

  return (
    <Kenar style={[styles.root, koyu && { backgroundColor: '#1B0F1A' }]}>
      <StatusBar style="auto" />
      <WebView key={webNo} ref={web} onRenderProcessGone={webYenile} source={{ html, baseUrl: 'https://azelun.app/' }} style={styles.root} originWhitelist={['*']}
        javaScriptEnabled domStorageEnabled allowsInlineMediaPlayback mediaPlaybackRequiresUserAction={false}
        allowsBackForwardNavigationGestures={false} setSupportMultipleWindows={false}
        scalesPageToFit={false} bounces={false} textZoom={100} overScrollMode="never"
        contentInsetAdjustmentBehavior="never" automaticallyAdjustContentInsets={false}
        onShouldStartLoadWithRequest={onNav} onMessage={onMessage}
        onContentProcessDidTerminate={() => web.current?.reload()}
        renderError={() => (
          <View style={styles.err}>
            <Text style={styles.errT}>{EN ? 'Something went wrong' : 'Bir sorun oluştu'}</Text>
            <Text style={styles.errP}>{EN ? 'Please try again.' : 'Lütfen tekrar dene.'}</Text>
            <Pressable style={styles.errB} onPress={() => web.current?.reload()} accessibilityRole="button"><Text style={styles.errBT}>{EN ? 'Try again' : 'Tekrar dene'}</Text></Pressable>
          </View>
        )}
        injectedJavaScriptBeforeContentLoaded={`window.__APP__=${JSON.stringify({ platform: Platform.OS, lang: DEV.lang, region: DEV.region, ...(DEV.test ? { test: DEV.test } : {}) })};true;`}
        applicationNameForUserAgent={'AzelunApp/' + Platform.OS} />
    </Kenar>
  );
}
const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#FFF4EE' },
  err: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: '#FFF4EE', alignItems: 'center', justifyContent: 'center', padding: 32 },
  errT: { color: '#5B2E56', fontSize: 20, fontWeight: '700', marginBottom: 8, textAlign: 'center' },
  errP: { color: '#845F7C', fontSize: 15, textAlign: 'center', marginBottom: 20 },
  errB: { backgroundColor: '#5B2E56', paddingHorizontal: 22, paddingVertical: 12, borderRadius: 14 },
  errBT: { color: '#FFF4EE', fontSize: 16, fontWeight: '700' }
});
