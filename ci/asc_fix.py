#!/usr/bin/env python3
# Azelun ürünlerinin ülke erişimini düzeltir: uygulama içi ürün ve abonelikler tüm ülkelerde satın alınabilir olur
# (App Review cihazının mağaza ülkesinde ürünler boş dönüyordu). İsteğe bağlı: deneme teklifi tüm ülkelere.
# Anahtarlar ortam değişkenlerinden gelir, hiçbiri yazdırılmaz.
import os, sys, json, time
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr, BASE, token
import requests

BUNDLE = os.environ.get('BUNDLE', 'com.azelun.app')
DO_INTRO = os.environ.get('INTRO', '1') == '1'

def call(method, path, body=None):
    for i in range(4):
        r = requests.request(method, BASE + path, headers={'Authorization': 'Bearer ' + token(), 'Content-Type': 'application/json'},
                             data=json.dumps(body) if body is not None else None, timeout=90)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(3 + 4 * i); continue
        break
    try: j = r.json()
    except Exception: j = {}
    return r.status_code, j

def err(j):
    e = (j.get('errors') or [{}])[0]
    return f"{e.get('code')} | {str(e.get('title'))[:80]} | {str(e.get('detail'))[:220]}"

def main():
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); aid = j['data'][0]['id']
    terr, _ = allpages('/v1/territories', {'limit': 200})
    tids = sorted(t['id'] for t in terr)
    print('ülke sayısı:', len(tids))
    tdata = [{'type': 'territories', 'id': t} for t in tids]

    if os.environ.get('APP_ALL') == '1':
        hdr('UYGULAMA ERİŞİMİ: TÜM ÜLKELER')
        ta, _ = allpages(f'/v2/appAvailabilities/{aid}/territoryAvailabilities', {'limit': 200, 'include': 'territory'})
        okc = 0; skip = 0; bad = {}
        for x in ta:
            t = (((x.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id')
            if A(x).get('available'): skip += 1; continue
            st, r = call('PATCH', f"/v1/territoryAvailabilities/{x['id']}", {'data': {'type': 'territoryAvailabilities', 'id': x['id'], 'attributes': {'available': True}}})
            if st < 300: okc += 1
            else: bad.setdefault(err(r), []).append(t)
        print(f'  zaten açık={skip} açıldı={okc} hata={ {k: (len(v), v[:8]) for k, v in bad.items()} }')

    hdr('UYGULAMA İÇİ ÜRÜN ERİŞİMİ')
    iaps, _ = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'limit': 50})
    for p in iaps:
        body = {'data': {'type': 'inAppPurchaseAvailabilities', 'attributes': {'availableInNewTerritories': True},
                         'relationships': {'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': p['id']}},
                                           'availableTerritories': {'data': tdata}}}}
        st, r = call('POST', '/v1/inAppPurchaseAvailabilities', body)
        print(' ', A(p).get('productId'), '->', st, '' if st < 300 else err(r))

    hdr('ABONELİK ERİŞİMİ' + (' + DENEME TEKLİFİ' if DO_INTRO else ''))
    groups, ginc = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'include': 'subscriptions', 'limit': 50})
    for x in ginc:
        if x['type'] != 'subscriptions': continue
        sid = x['id']; pid = A(x).get('productId')
        body = {'data': {'type': 'subscriptionAvailabilities', 'attributes': {'availableInNewTerritories': True},
                         'relationships': {'subscription': {'data': {'type': 'subscriptions', 'id': sid}},
                                           'availableTerritories': {'data': tdata}}}}
        st, r = call('POST', '/v1/subscriptionAvailabilities', body)
        print(' ', pid, 'erişim ->', st, '' if st < 300 else err(r))
        if not DO_INTRO: continue
        io, _ = allpages(f'/v1/subscriptions/{sid}/introductoryOffers', {'include': 'territory', 'limit': 200})
        have = set((((y.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id') for y in io)
        tmpl = A(io[0]) if io else {'duration': 'THREE_DAYS', 'offerMode': 'FREE_TRIAL', 'numberOfPeriods': 1}
        okc = 0; bad = {}
        for t in tids:
            if t in have: continue
            b = {'data': {'type': 'subscriptionIntroductoryOffers',
                          'attributes': {'duration': tmpl.get('duration'), 'offerMode': tmpl.get('offerMode'), 'numberOfPeriods': tmpl.get('numberOfPeriods')},
                          'relationships': {'subscription': {'data': {'type': 'subscriptions', 'id': sid}},
                                            'territory': {'data': {'type': 'territories', 'id': t}}}}}
            st, r = call('POST', '/v1/subscriptionIntroductoryOffers', b)
            if st < 300: okc += 1
            else:
                k = err(r); bad.setdefault(k, []).append(t)
        print(f'    deneme teklifi: vardı={len(have)} eklendi={okc} hata={ {k: (len(v), v[:6]) for k, v in bad.items()} }')

if __name__ == '__main__':
    main()
