#!/usr/bin/env python3
# Azelun: yalnızca OKUR. Ürün durumları, sürüm, yerelleştirmeler, ekran görüntüleri, teklif kodları.
import sys, json
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr

def main():
    app = get('/v1/apps', {'filter[bundleId]': 'com.azelun.app'})['data'][0]; aid = app['id']
    hdr('SÜRÜMLER')
    vers, vinc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'include': 'appStoreVersionLocalizations,build', 'limit': 5})
    for v in vers:
        print(' ', A(v).get('versionString'), A(v).get('appStoreState'), A(v).get('appVersionState'), A(v).get('releaseType'))
    for x in vinc:
        if x['type'] == 'appStoreVersionLocalizations':
            a = A(x); print(f"  loc {a.get('locale')} {x['id']}")
            d = a.get('description') or ''
            print('    linkler:', [w for w in d.split() if 'http' in w])
            sets, sinc = allpages(f"/v1/appStoreVersionLocalizations/{x['id']}/appScreenshotSets", {'include': 'appScreenshots', 'limit': 20})
            for s in sets:
                ids = [r['id'] for r in (((s.get('relationships') or {}).get('appScreenshots') or {}).get('data') or [])]
                names = [A(y).get('fileName') for y in sinc if y['type'] == 'appScreenshots' and y['id'] in ids]
                print('    set', A(s).get('screenshotDisplayType'), len(ids), names)
        elif x['type'] == 'builds':
            print('  build', A(x).get('version'))
    hdr('ABONELİKLER')
    groups, _ = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'limit': 10})
    for g in groups:
        print(' grup', A(g).get('referenceName'), g['id'])
        subs, _ = allpages(f"/v1/subscriptionGroups/{g['id']}/subscriptions", {'limit': 20})
        for s in subs:
            a = A(s); print('  ', a.get('productId'), a.get('state'), a.get('subscriptionPeriod'), s['id'])
            locs, _ = allpages(f"/v1/subscriptions/{s['id']}/subscriptionLocalizations")
            print('     loc:', [(A(l).get('locale'), A(l).get('name'), A(l).get('state')) for l in locs])
            oc, _ = allpages(f"/v1/subscriptions/{s['id']}/offerCodes")
            print('     teklif kodları:', [(A(o).get('name'), A(o).get('active'), A(o).get('offerEligibility'), A(o).get('duration'), A(o).get('offerMode')) for o in oc])
    hdr('TEK SEFERLİK ÜRÜNLER')
    iaps, _ = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'limit': 20})
    for p in iaps:
        a = A(p); print('  ', a.get('productId'), a.get('state'), a.get('inAppPurchaseType'), p['id'])
        locs, _ = allpages(f"/v2/inAppPurchases/{p['id']}/inAppPurchaseLocalizations")
        print('     loc:', [(A(l).get('locale'), A(l).get('name'), A(l).get('state')) for l in locs])

if __name__ == '__main__':
    main()
