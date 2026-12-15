#!/usr/bin/env python3
# Azelun mağaza metinleri: İngilizce (en-US) mağaza sayfası, ürünlerin İngilizce adları ve inceleme notları.
# Var olan kayıt güncellenir, yoksa oluşturulur. Anahtarlar ortam değişkenlerinden gelir, hiçbiri yazdırılmaz.
import os, sys, json
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_fix import call, err

BUNDLE = 'com.azelun.app'
KOS = 'https://cengizhangonul.github.io/azelun-veri/kosullar.html'
GIZ = 'https://cengizhangonul.github.io/azelun-veri/gizlilik.html'
DES = 'https://cengizhangonul.github.io/azelun-veri/destek.html'

EN_DESC = """Azelun is a period and cycle calendar that keeps your records on your phone. No account needed.

WHEN SHOULD YOU EXPECT YOUR PERIOD?
Log your period days, symptoms and mood; Azelun shows an estimated date range for your next period. The estimate is a range, not an exact date. If there aren't enough logs, it tells you it can't show a reliable estimate.

TODAY, CALENDAR, MY MOODS
• Today: log the start of your period and your day with one tap.
• Calendar: your logs and estimated ranges in one place.
• My Moods: a daily mood log and notes read alongside your cycle.
• Symptom and cycle summaries, plus a summary you can take to your doctor.

HOROSCOPE
Sky and horoscope readings are for entertainment; readings prepared with AI are labelled as such. Azelun does not give medical advice, does not diagnose and is not a method of birth control.

BURÇ+ (OPTIONAL)
Tracking, predictions and reports are always free. Burç+ unlocks your personal daily and monthly horoscope readings.
• Burç+ Monthly and Burç+ Yearly: auto-renewing subscriptions. New subscribers get a 3-day free trial.
• 2027 Report: a one-time purchase.
• Prices are shown in the App Store for your account's country or region. Payment is charged to your Apple Account after you confirm the purchase. The subscription renews automatically unless it is cancelled at least 24 hours before the end of the current period. You can manage and cancel your subscription in iPhone Settings > Apple Account > Subscriptions. If you cancel during the free trial you are not charged.

Available in English and Turkish.

Terms of Use (EULA): """ + KOS + """?lang=en
Privacy Policy: """ + GIZ + """?lang=en"""
EN_KEYS = "period tracker,cycle,ovulation,pms,menstrual,calendar,horoscope,zodiac,astrology,mood,symptoms"
EN_SUB = "Period calendar & horoscope"
assert len(EN_KEYS) <= 100 and len(EN_SUB) <= 30 and len(EN_DESC) <= 4000, (len(EN_KEYS), len(EN_SUB), len(EN_DESC))

def upsert(kind, existing, attrs, rel_name, rel_type, rel_id, label):
    """existing: aynı dildeki kayıt (varsa). Yoksa POST, varsa PATCH."""
    if existing:
        a = {k: v for k, v in attrs.items() if k != 'locale'}
        st, r = call('PATCH', f'/v1/{kind}/{existing["id"]}', {'data': {'type': kind, 'id': existing['id'], 'attributes': a}})
        print(f'  {label}: güncellendi -> {st}', '' if st < 300 else err(r))
    else:
        st, r = call('POST', f'/v1/{kind}', {'data': {'type': kind, 'attributes': attrs, 'relationships': {rel_name: {'data': {'type': rel_type, 'id': rel_id}}}}})
        print(f'  {label}: oluşturuldu -> {st}', '' if st < 300 else err(r))
    return st

def main():
    notes = open('ci/review_notes.txt', encoding='utf-8').read().strip() if os.path.exists('ci/review_notes.txt') else None
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); aid = j['data'][0]['id']

    hdr('UYGULAMA BİLGİSİ (ad, alt başlık, gizlilik URL) en-US')
    infos, inc = allpages(f'/v1/apps/{aid}/appInfos', {'include': 'appInfoLocalizations'})
    info = next((i for i in infos if A(i).get('state') not in ('READY_FOR_DISTRIBUTION', 'ACCEPTED')), infos[0])
    locs = [x for x in inc if x['type'] == 'appInfoLocalizations']
    print('  mevcut diller:', sorted(A(x).get('locale') for x in locs), '| appInfo durum:', A(info).get('state'))
    en = next((x for x in locs if A(x).get('locale') == 'en-US'), None)
    upsert('appInfoLocalizations', en, {'locale': 'en-US', 'name': 'Azelun', 'subtitle': EN_SUB, 'privacyPolicyUrl': GIZ + '?lang=en'}, 'appInfo', 'appInfos', info['id'], 'appInfo en-US')

    hdr('SÜRÜM METİNLERİ en-US')
    vers, vinc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'include': 'appStoreVersionLocalizations,appStoreReviewDetail', 'limit': 5})
    ver = vers[0]; print('  sürüm:', A(ver).get('versionString'), A(ver).get('appStoreState'))
    vlocs = [x for x in vinc if x['type'] == 'appStoreVersionLocalizations']
    en = next((x for x in vlocs if A(x).get('locale') == 'en-US'), None)
    upsert('appStoreVersionLocalizations', en, {'locale': 'en-US', 'description': EN_DESC, 'keywords': EN_KEYS, 'supportUrl': DES + '?lang=en'}, 'appStoreVersion', 'appStoreVersions', ver['id'], 'sürüm en-US')
    for x in vlocs:
        ss, _ = allpages(f"/v1/appStoreVersionLocalizations/{x['id']}/appScreenshotSets", {'include': 'appScreenshots', 'limit': 20})
        print(f"  ekran görüntüleri [{A(x).get('locale')}]:", [(A(s).get('screenshotDisplayType'), len(((s.get('relationships') or {}).get('appScreenshots') or {}).get('data') or [])) for s in ss])

    hdr('ÜRÜN ADLARI en-US')
    groups, ginc = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'include': 'subscriptions,subscriptionGroupLocalizations', 'limit': 50})
    for g in groups:
        gl = [x for x in ginc if x['type'] == 'subscriptionGroupLocalizations']
        en = next((x for x in gl if A(x).get('locale') == 'en-US'), None)
        upsert('subscriptionGroupLocalizations', en, {'locale': 'en-US', 'name': 'Burç+', 'customAppName': 'Azelun'}, 'subscriptionGroup', 'subscriptionGroups', g['id'], 'abonelik grubu en-US')
    SUBS = {'com.azelun.app.burcplus.aylik': ('Burç+ Monthly', 'Monthly access to personal horoscope readings'),
            'com.azelun.app.burcplus.yillik': ('Burç+ Yearly', 'Yearly access to personal horoscope readings')}
    for x in ginc:
        if x['type'] != 'subscriptions': continue
        pid = A(x).get('productId'); nm = SUBS.get(pid)
        if not nm: continue
        sl, _ = allpages(f"/v1/subscriptions/{x['id']}/subscriptionLocalizations", {'limit': 50})
        en = next((y for y in sl if A(y).get('locale') == 'en-US'), None)
        upsert('subscriptionLocalizations', en, {'locale': 'en-US', 'name': nm[0], 'description': nm[1]}, 'subscription', 'subscriptions', x['id'], pid + ' en-US')
    iaps, _ = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'limit': 50})
    for p in iaps:
        if A(p).get('productId') != 'com.azelun.app.rapor2027': continue
        il, _ = allpages(f"/v2/inAppPurchases/{p['id']}/inAppPurchaseLocalizations", {'limit': 50})
        en = next((y for y in il if A(y).get('locale') == 'en-US'), None)
        upsert('inAppPurchaseLocalizations', en, {'locale': 'en-US', 'name': '2027 Report', 'description': 'Your personal 2027 yearly horoscope report'}, 'inAppPurchaseV2', 'inAppPurchases', p['id'], 'rapor2027 en-US')

    if notes:
        hdr('İNCELEME NOTLARI')
        rd = next((x for x in vinc if x['type'] == 'appStoreReviewDetails'), None)
        if rd:
            st, r = call('PATCH', f"/v1/appStoreReviewDetails/{rd['id']}", {'data': {'type': 'appStoreReviewDetails', 'id': rd['id'], 'attributes': {'notes': notes}}})
            print('  notlar ->', st, '' if st < 300 else err(r), '| uzunluk', len(notes))

    hdr('DOĞRULAMA: ürün durumları')
    groups, ginc = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'include': 'subscriptions', 'limit': 50})
    for x in ginc:
        if x['type'] == 'subscriptions': print('  ', A(x).get('productId'), A(x).get('state'))
    iaps, _ = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'limit': 50})
    for p in iaps: print('  ', A(p).get('productId'), A(p).get('state'))

if __name__ == '__main__':
    main()
