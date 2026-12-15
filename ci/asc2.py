#!/usr/bin/env python3
# İkinci rapor (yalnız okuma): hesaptaki uygulamaların ülke erişimi ve ürün erişimleri, karşılaştırma için.
import json, sys
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr, BASE, token
import requests

def raw(path, params=None):
    r = requests.get(BASE + path, headers={'Authorization': 'Bearer ' + token()}, params=params, timeout=60)
    try: j = r.json()
    except Exception: j = {'text': r.text[:300]}
    return r.status_code, j

def terr_of(path, params):
    st, j = raw(path, params)
    if st >= 400:
        e = (j.get('errors') or [{}])[0]
        return f"HATA {st} {e.get('code')} {str(e.get('detail'))[:160]}"
    d = j.get('data') or {}
    terr = [x['id'] for x in j.get('included', []) if x['type'] == 'territories']
    more = ((j.get('data') or {}).get('relationships') or {}).get('availableTerritories', {}).get('meta', {}).get('paging', {}).get('total')
    return f"attrs={json.dumps(A(d))} sayfa_ülke={len(terr)} toplam={more} USA={'USA' in terr} TUR={'TUR' in terr}"

apps, _ = allpages('/v1/apps', {'limit': 50, 'fields[apps]': 'name,bundleId,primaryLocale'})
import os
for ap in apps:
    aid = ap['id']; a = A(ap)
    if os.environ.get('BUNDLE_ONLY') and a.get('bundleId') != 'com.azelun.app': continue
    hdr(f"{a.get('bundleId')} | {a.get('name')} | primaryLocale={a.get('primaryLocale')}")
    st, av = raw(f'/v1/apps/{aid}/appAvailabilityV2')
    if st < 400:
        ta, _ = allpages(f"/v2/appAvailabilities/{av['data']['id']}/territoryAvailabilities", {'limit': 200, 'include': 'territory'})
        ok = [(((x.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id') for x in ta if A(x).get('available')]
        print(f"  uygulama erişimi: {len(ok)}/{len(ta)} ülke; USA={'USA' in ok} TUR={'TUR' in ok}; yeni ülkeler={A(av['data']).get('availableInNewTerritories')}")
    else:
        print('  uygulama erişimi okunamadı', st)
    vl, vinc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'limit': 1, 'include': 'appStoreVersionLocalizations', 'fields[appStoreVersionLocalizations]': 'locale'})
    print('  mağaza dilleri (son sürüm):', sorted(A(x).get('locale') for x in vinc if x['type'] == 'appStoreVersionLocalizations'))
    iaps, _ = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'limit': 50})
    for p in iaps:
        pa = A(p)
        print(f"  IAP {pa.get('productId')} [{pa.get('state')}] {pa.get('inAppPurchaseType')}")
        print('     erişim:', terr_of(f"/v2/inAppPurchases/{p['id']}/inAppPurchaseAvailability", {'include': 'availableTerritories', 'limit[availableTerritories]': 50}))
    groups, ginc = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'include': 'subscriptions', 'limit': 50})
    for x in ginc:
        if x['type'] != 'subscriptions': continue
        sa = A(x)
        print(f"  SUB {sa.get('productId')} [{sa.get('state')}] {sa.get('subscriptionPeriod')} level={sa.get('groupLevel')}")
        print('     erişim:', terr_of(f"/v1/subscriptions/{x['id']}/subscriptionAvailability", {'include': 'availableTerritories', 'limit[availableTerritories]': 50}))
        io, _ = allpages(f"/v1/subscriptions/{x['id']}/introductoryOffers", {'include': 'territory', 'limit': 200})
        tt = [(((y.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id') for y in io]
        print(f"     deneme teklifi: {len(io)} ülke; USA={'USA' in tt} TUR={'TUR' in tt}; tür={sorted(set((A(y).get('offerMode'), A(y).get('duration')) for y in io))}")
        st, pr = raw(f"/v1/subscriptions/{x['id']}/prices", {'limit': 1})
        tot = ((pr.get('meta') or {}).get('paging') or {}).get('total') if st < 400 else None
        print(f"     fiyat tanımlı ülke sayısı: {tot}")
