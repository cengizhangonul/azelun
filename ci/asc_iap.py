#!/usr/bin/env python3
# Azelun: 3 satın alma ürününe İngilizce ad ekler ve ürünleri Apple incelemesine gönderir.
import sys
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_meta import call, err, upsert

SUBS = {'com.azelun.app.burcplus.aylik': ('Burç+ Monthly', 'Monthly access to personal horoscope readings'),
        'com.azelun.app.burcplus.yillik': ('Burç+ Yearly', 'Yearly access to personal horoscope readings')}

def main():
    aid = get('/v1/apps', {'filter[bundleId]': 'com.azelun.app'})['data'][0]['id']
    hdr('İNGİLİZCE ADLAR')
    groups, _ = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'limit': 10})
    subs = []
    for g in groups:
        gl, _ = allpages(f"/v1/subscriptionGroups/{g['id']}/subscriptionGroupLocalizations")
        en = next((y for y in gl if A(y).get('locale') == 'en-US'), None)
        upsert('subscriptionGroupLocalizations', en, {'locale': 'en-US', 'name': 'Burç+', 'customAppName': 'Azelun'}, 'subscriptionGroup', 'subscriptionGroups', g['id'], 'grup en-US')
        s, _ = allpages(f"/v1/subscriptionGroups/{g['id']}/subscriptions", {'limit': 20}); subs += s
    for x in subs:
        pid = A(x).get('productId'); nm = SUBS.get(pid)
        if not nm: continue
        sl, _ = allpages(f"/v1/subscriptions/{x['id']}/subscriptionLocalizations", {'limit': 50})
        en = next((y for y in sl if A(y).get('locale') == 'en-US'), None)
        upsert('subscriptionLocalizations', en, {'locale': 'en-US', 'name': nm[0], 'description': nm[1]}, 'subscription', 'subscriptions', x['id'], pid + ' en-US')
    iaps, _ = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'limit': 20})
    for p in iaps:
        il, _ = allpages(f"/v2/inAppPurchases/{p['id']}/inAppPurchaseLocalizations", {'limit': 50})
        en = next((y for y in il if A(y).get('locale') == 'en-US'), None)
        upsert('inAppPurchaseLocalizations', en, {'locale': 'en-US', 'name': '2027 Report', 'description': 'Your personal 2027 yearly horoscope report'}, 'inAppPurchaseV2', 'inAppPurchases', p['id'], 'rapor2027 en-US')

    hdr('İNCELEMEYE GÖNDERME')
    for x in subs:
        st, r = call('POST', '/v1/subscriptionSubmissions', {'data': {'type': 'subscriptionSubmissions',
                     'relationships': {'subscription': {'data': {'type': 'subscriptions', 'id': x['id']}}}}})
        print(' ', A(x).get('productId'), '->', st, '' if st < 300 else err(r))
    for p in iaps:
        st, r = call('POST', '/v1/inAppPurchaseSubmissions', {'data': {'type': 'inAppPurchaseSubmissions',
                     'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': p['id']}}}}})
        print(' ', A(p).get('productId'), '->', st, '' if st < 300 else err(r))

    hdr('SON DURUM')
    for x in subs:
        j = get(f"/v1/subscriptions/{x['id']}"); print(' ', A(j['data']).get('productId'), A(j['data']).get('state'))
    for p in iaps:
        j = get(f"/v2/inAppPurchases/{p['id']}"); print(' ', A(j['data']).get('productId'), A(j['data']).get('state'))

    hdr('TR EKRAN GÖRÜNTÜLERİ (adres)')
    vers, vinc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'include': 'appStoreVersionLocalizations', 'limit': 2})
    loc = next(x for x in vinc if x['type'] == 'appStoreVersionLocalizations' and A(x).get('locale') == 'tr')
    sets, sinc = allpages(f"/v1/appStoreVersionLocalizations/{loc['id']}/appScreenshotSets", {'include': 'appScreenshots'})
    for y in sinc:
        if y['type'] == 'appScreenshots':
            ia = A(y).get('imageAsset') or {}
            print(' ', A(y).get('fileName'), (ia.get('templateUrl') or '').replace('{w}', '400').replace('{h}', '868').replace('{f}', 'png'))

if __name__ == '__main__':
    main()
