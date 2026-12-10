// Azelun uygulama kabuğu: arayüz uygulamaya gömülü web katmanında (WebView) çalışır, internet gerekmez.
// Kabuk yalnızca telefona özel işleri yapar:
//  - Abonelik (aylık / haftalık): satın alma App Store'da veya Google Play'de yapılır; Premium durumu
//    telefondaki geçerli abonelikten okunur ve web katmanına "ent" olarak verilir. Sunucu yoktur.
//  - "Satın alımları geri yükle"
//  - Dış bağlantılar (gizlilik, koşullar, abonelik yönetimi) Safari / tarayıcıda açılır.
import React, { useRef, useEffect } from 'react';
import { StyleSheet, Platform, Linking, View, Text, Pressable, AppState } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { WebView } from 'react-native-webview';
import * as Notifications from 'expo-notifications';
import Constants from 'expo-constants';
import { initConnection, fetchProducts, requestPurchase, finishTransaction, purchaseUpdatedListener, purchaseErrorListener, getAvailablePurchases, getTransactionJwsIOS } from 'expo-iap';

import html from './appHtml';
const HOST = 'azelun.app';
const SUBS = ['com.azelun.app.burcplus.aylik', 'com.azelun.app.burcplus.yillik'];
const ONCE = ['com.azelun.app.rapor2027'];
const SKUS = [...SUBS, ...ONCE];
// RevenueCat: satışlar RevenueCat panelinde görünsün diye her satın alma (ve geri yükleme) mağaza kanıtıyla birlikte
// RevenueCat'e bildirilir. Anahtar, uygulamaya gömülebilen herkese açık SDK anahtarıdır (appl_ / goog_).
// Yenilemeleri RevenueCat, App Store Server Notifications ve Google RTDN ile kendisi izler. Hata satın almayı etkilemez.
const RC_KEY = (Constants.expoConfig?.extra?.revenuecat || {})[Platform.OS] || '';
const RC_UUID = /^[0-9a-f-]{36}$/i;
async function toRevenueCat(p, userId) {
  if (!RC_KEY || !p) return;
  try {
    let token = '';
    if (Platform.OS === 'ios') { try { token = (await getTransactionJwsIOS(p.productId)) || '' } catch (e) { } if (!token) token = p.purchaseToken || '' }
    else token = p.purchaseToken || p.purchaseTokenAndroid || '';
    if (!token) return;
    const ctl = new AbortController(); const tm = setTimeout(() => ctl.abort(), 8000);
    await fetch('https://api.revenuecat.com/v1/receipts', { method: 'POST', signal: ctl.signal,
      headers: { Authorization: `Bearer ${RC_KEY}`, 'X-Platform': Platform.OS, 'Content-Type': 'application/json' },
      body: JSON.stringify({ app_user_id: RC_UUID.test(userId || '') ? 'azl_' + userId : 'azl_unknown', fetch_token: token, product_id: p.productId }) }).finally(() => clearTimeout(tm));
  } catch (e) { }
}

export default function App() {
  const web = useRef(null);
  const send = (name, payload) => web.current?.injectJavaScript(`window.__native && window.__native(${JSON.stringify(name)}, ${JSON.stringify(payload)}); true;`);
  const iap = useRef({ ready: false, products: [], raw: {}, buying: null, uid: '', sent: {} });

  async function loadProducts() {
    try {
      const a = await fetchProducts({ skus: SUBS, type: 'subs' }).catch(() => []);
      const b = await fetchProducts({ skus: ONCE, type: 'in-app' }).catch(() => []);
      const list = [...(a || []), ...(b || [])];
      iap.current.raw = {};
      iap.current.products = (list || []).map(x => {
        const id = x.id || x.productId; iap.current.raw[id] = x;
        return { id, price: x.displayPrice || x.localizedPrice || '', title: x.title || x.displayName || '' };
      }).filter(x => x.id);
      iap.current.ready = iap.current.products.length > 0;
    } catch (e) { }
  }

  // Geçerli abonelik var mı? (iOS: StoreKit'in güncel hakları, Android: Play'deki etkin abonelikler)
  async function entitlement() {
    try {
      const list = await getAvailablePurchases({ onlyIncludeActiveItemsIOS: true });
      const now = Date.now();
      const act = (list || []).filter(p => p && SKUS.includes(p.productId) && (!p.expirationDateIOS || +p.expirationDateIOS > now));
      iap.current.active = act;
      return { ok: true, active: act.length > 0, sku: act[0]?.productId || null };
    } catch (e) { return { ok: false, active: null, error: String(e?.message || e) } }
  }
  const pushEnt = async () => send('ent', await entitlement());

  useEffect(() => {
    let up, er, sub;
    (async () => {
      try {
        await initConnection();
        up = purchaseUpdatedListener(async p => {
          if (!p || !SKUS.includes(p.productId)) return;
          if (p.purchaseState === 'pending') { if (iap.current.buying) { iap.current.buying = null; send('iap-buy', { ok: false, pending: true }) } return }
          try { await finishTransaction({ purchase: p, isConsumable: false }) } catch (e) { }
          const mine = !!iap.current.buying; iap.current.buying = null;
          toRevenueCat(p, iap.current.uid);
          const ent = await entitlement();
          send('ent', ent.ok ? ent : { ok: true, active: true, sku: p.productId });
          if (mine) send('iap-buy', { ok: true, sku: p.productId });
        });
        er = purchaseErrorListener(e => {
          if (!iap.current.buying) return;
          const msg = String((e && (e.code || e.message)) || 'error'); iap.current.buying = null;
          send('iap-buy', { ok: false, cancelled: /cancel/i.test(msg), error: msg });
        });
        await loadProducts();
        await pushEnt();
      } catch (e) { send('ent', { ok: false, active: null }) }
    })();
    sub = AppState.addEventListener('change', s => { if (s === 'active') pushEnt() });
    return () => { up?.remove?.(); er?.remove?.(); sub?.remove?.() };
  }, []);

  async function buy(sku) {
    if (!iap.current.ready) { await loadProducts(); if (!iap.current.ready) return send('iap-buy', { ok: false, error: 'not-ready' }) }
    iap.current.buying = sku;
    try {
      const raw = iap.current.raw[sku] || {};
      const offers = (raw.subscriptionOfferDetailsAndroid || raw.subscriptionOffers || []).map(o => ({ sku, offerToken: o.offerToken })).filter(o => o.offerToken);
      const sub = SUBS.includes(sku);
      await requestPurchase({ request: { apple: { sku, andDangerouslyFinishTransactionAutomatically: false }, google: sub ? { skus: [sku], subscriptionOffers: offers.slice(0, 1) } : { skus: [sku] } }, type: sub ? 'subs' : 'in-app' });
    } catch (err) {
      if (iap.current.buying) { iap.current.buying = null; const msg = String((err && (err.code || err.message)) || 'error'); send('iap-buy', { ok: false, cancelled: /cancel/i.test(msg), error: msg }) }
    }
  }

  async function onMessage(e) {
    let m; try { m = JSON.parse(e.nativeEvent.data) } catch (err) { return }
    if (typeof m.uid === 'string' && RC_UUID.test(m.uid)) iap.current.uid = m.uid;
    if (m.type === 'caps') return send('caps', { iap: true, platform: Platform.OS, version: Constants.expoConfig?.version });
    if (m.type === 'iap-products') { if (!iap.current.ready) await loadProducts(); return send('iap-products', { ok: iap.current.ready, products: iap.current.products }) }
    if (m.type === 'iap-buy') { if (!SKUS.includes(m.sku)) return send('iap-buy', { ok: false, error: 'unknown-sku' }); return buy(m.sku) }
    if (m.type === 'iap-restore' || m.type === 'ent') {
      const r = await entitlement(); send('ent', r); if (m.type === 'iap-restore') send('iap-restore', r);
      // etkin abonelik RevenueCat'e (oturum başına bir kez) bildirilir: başka cihazdan geri yükleme de panelde görünür
      for (const p of iap.current.active || []) { const k = String(p.transactionId || p.id || p.productId); if (!iap.current.sent[k]) { iap.current.sent[k] = 1; toRevenueCat(p, iap.current.uid) } }
      return;
    }
    if (m.type === 'notif') {
      try {
        let st = await Notifications.getPermissionsAsync();
        if (!st.granted) st = await Notifications.requestPermissionsAsync();
        if (!st.granted) return send('notif', { ok: false });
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
    <View style={styles.root}>
      <StatusBar style="auto" />
      <WebView ref={web} source={{ html, baseUrl: 'https://azelun.app/' }} style={styles.root} originWhitelist={['*']}
        javaScriptEnabled domStorageEnabled allowsInlineMediaPlayback mediaPlaybackRequiresUserAction={false}
        allowsBackForwardNavigationGestures={false} setSupportMultipleWindows={false}
        scalesPageToFit={false} bounces={false} textZoom={100} overScrollMode="never"
        contentInsetAdjustmentBehavior="never" automaticallyAdjustContentInsets={false}
        onShouldStartLoadWithRequest={onNav} onMessage={onMessage}
        onContentProcessDidTerminate={() => web.current?.reload()}
        renderError={() => (
          <View style={styles.err}>
            <Text style={styles.errT}>Bağlantı kurulamadı</Text>
            <Text style={styles.errP}>İnternet bağlantını kontrol edip tekrar dene.</Text>
            <Pressable style={styles.errB} onPress={() => web.current?.reload()} accessibilityRole="button"><Text style={styles.errBT}>Tekrar dene</Text></Pressable>
          </View>
        )}
        injectedJavaScriptBeforeContentLoaded={`window.__APP__={platform:${JSON.stringify(Platform.OS)}};true;`}
        applicationNameForUserAgent={'AzelunApp/' + Platform.OS} />
    </View>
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
