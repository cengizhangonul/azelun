#!/usr/bin/env python3
# App Store Connect durum raporu (yalnızca okuma). Anahtarlar ortam değişkenlerinden gelir, hiçbiri yazdırılmaz.
import os, sys, json, time
import jwt, requests

KID = os.environ['ASC_KEY_ID']; ISS = os.environ['ASC_ISSUER_ID']; P8 = os.environ['ASC_KEY_P8']
BUNDLE = os.environ.get('BUNDLE', 'com.azelun.app')
BASE = 'https://api.appstoreconnect.apple.com'
_tok = {'t': None, 'exp': 0}

def token():
    now = int(time.time())
    if _tok['t'] and _tok['exp'] - now > 120:
        return _tok['t']
    _tok['t'] = jwt.encode({'iss': ISS, 'iat': now, 'exp': now + 900, 'aud': 'appstoreconnect-v1'}, P8,
                           algorithm='ES256', headers={'kid': KID, 'typ': 'JWT'})
    _tok['exp'] = now + 900
    return _tok['t']

def get(path, params=None, quiet=False):
    url = path if path.startswith('http') else BASE + path
    r = requests.get(url, headers={'Authorization': 'Bearer ' + token()}, params=params, timeout=60)
    if r.status_code >= 400:
        if not quiet:
            print(f'  !! GET {path} -> {r.status_code}: {r.text[:600]}')
        return None
    return r.json()

def allpages(path, params=None, cap=10):
    out = []; inc = []; j = get(path, params)
    n = 0
    while j:
        out += j.get('data', []) if isinstance(j.get('data'), list) else [j.get('data')]
        inc += j.get('included', [])
        nxt = (j.get('links') or {}).get('next'); n += 1
        if not nxt or n >= cap: break
        j = get(nxt)
    return out, inc

def A(x): return (x or {}).get('attributes', {}) or {}
def hdr(t): print('\n' + '=' * 8 + ' ' + t + ' ' + '=' * 8)
def show(label, d, keys=None):
    a = A(d) if 'attributes' in (d or {}) else (d or {})
    if keys: a = {k: a.get(k) for k in keys}
    print(f'  {label}: ' + json.dumps(a, ensure_ascii=False))

def main():
    hdr('APP')
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE})
    if not j or not j['data']:
        print('uygulama bulunamadı'); sys.exit(1)
    app = j['data'][0]; aid = app['id']
    print('  id:', aid); show('app', app)

    hdr('APP INFO + LOCALIZATIONS (gizlilik URL)')
    infos, inc = allpages(f'/v1/apps/{aid}/appInfos', {'include': 'appInfoLocalizations,primaryCategory,ageRatingDeclaration'})
    for i in infos:
        show('appInfo ' + i['id'], i)
    for x in inc:
        if x['type'] == 'appInfoLocalizations': show('  loc', x)

    hdr('VERSIONS')
    vers, inc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'include': 'appStoreVersionLocalizations,build,appStoreReviewDetail', 'limit': 5})
    for v in vers:
        show('version ' + v['id'], v)
        print('    rel:', json.dumps({k: (r.get('data')) for k, r in v.get('relationships', {}).items() if 'data' in r}, ensure_ascii=False)[:600])
    for x in inc:
        if x['type'] == 'appStoreVersionLocalizations':
            a = A(x); print(f"  -- loc {a.get('locale')} ({x['id']})")
            for k in ['description', 'keywords', 'promotionalText', 'supportUrl', 'marketingUrl', 'whatsNew']:
                print(f'     {k}: {json.dumps(a.get(k), ensure_ascii=False)}')
        elif x['type'] == 'builds': show('build ' + x['id'], x, ['version', 'uploadedDate', 'processingState', 'expired', 'minOsVersion'])
        elif x['type'] == 'appStoreReviewDetails':
            a = A(x)
            print('  reviewDetail ' + x['id'] + ':', json.dumps({
                'contact_dolu': all(bool(a.get(k)) for k in ('contactFirstName', 'contactLastName', 'contactPhone', 'contactEmail')),
                'demoAccountRequired': a.get('demoAccountRequired'),
                'demo_hesap_dolu': bool(a.get('demoAccountName')),
                'notes': a.get('notes')}, ensure_ascii=False))

    hdr('EULA (özel)')
    e = get(f'/v1/apps/{aid}/endUserLicenseAgreement', quiet=True)
    print('  ', 'yok (Apple standart EULA geçerli)' if not e or not e.get('data') else json.dumps(A(e['data']), ensure_ascii=False)[:800])

    hdr('BUILDS')
    b, _ = allpages('/v1/builds', {'filter[app]': aid, 'sort': '-uploadedDate', 'limit': 10})
    for x in b: show('build ' + x['id'], x, ['version', 'uploadedDate', 'processingState', 'expired', 'buildAudienceType'])

    hdr('APP AVAILABILITY')
    av = get(f'/v1/apps/{aid}/appAvailabilityV2', {'include': 'territoryAvailabilities', 'limit[territoryAvailabilities]': 50})
    if av:
        show('availability', av['data'])
        tid = av['data']['id']
        ta, _ = allpages(f'/v2/appAvailabilities/{tid}/territoryAvailabilities', {'limit': 200, 'include': 'territory'})
        ok = [x for x in ta if A(x).get('available')]
        print(f'  territories total={len(ta)} available={len(ok)}')
        import base64
        names = []
        for x in ta:
            t = ((x.get('relationships') or {}).get('territory') or {}).get('data') or {}
            names.append((t.get('id'), A(x).get('available'), A(x).get('contentStatuses')))
        print('  available ids:', ','.join(sorted(str(n[0]) for n in names if n[1]))[:1500])
        bad = [n for n in names if n[0] in ('USA', 'TUR', 'GBR', 'DEU') ]
        print('  USA/TUR/GBR/DEU:', bad)
    ps = get(f'/v1/apps/{aid}/appPriceSchedule', {'include': 'baseTerritory,manualPrices'}, quiet=True)
    if ps: print('  appPriceSchedule base:', json.dumps((ps['data'].get('relationships') or {}).get('baseTerritory', {}).get('data')), 'manual:', len([x for x in ps.get('included', []) if x['type'] == 'appPrices']))

    hdr('IN-APP PURCHASES (v2)')
    iaps, inc = allpages(f'/v1/apps/{aid}/inAppPurchasesV2', {'include': 'inAppPurchaseLocalizations,appStoreReviewScreenshot', 'limit': 50})
    for p in iaps:
        show('IAP ' + p['id'], p)
        pid = p['id']
        for x in inc:
            if x['type'] == 'inAppPurchaseLocalizations' and any(d['id'] == x['id'] for d in ((p.get('relationships') or {}).get('inAppPurchaseLocalizations') or {}).get('data') or []):
                show('    loc', x)
            if x['type'] == 'inAppPurchaseAppStoreReviewScreenshots' and (((p.get('relationships') or {}).get('appStoreReviewScreenshot') or {}).get('data') or {}).get('id') == x['id']:
                show('    reviewScreenshot', x, ['fileName', 'fileSize', 'assetDeliveryState'])
        if not (((p.get('relationships') or {}).get('appStoreReviewScreenshot') or {}).get('data')):
            print('    reviewScreenshot: YOK')
        s = get(f'/v2/inAppPurchases/{pid}/iapPriceSchedule', {'include': 'baseTerritory,manualPrices', 'limit[manualPrices]': 50}, quiet=True)
        if s:
            print('    price base:', json.dumps(((s['data'].get('relationships') or {}).get('baseTerritory') or {}).get('data')), 'manualPrices:', [(x['id'][:40]) for x in s.get('included', []) if x['type'] == 'inAppPurchasePrices'][:5])
        else: print('    price schedule: YOK')
        a = get(f'/v2/inAppPurchases/{pid}/inAppPurchaseAvailability', {'include': 'availableTerritories', 'limit[availableTerritories]': 200}, quiet=True)
        if a:
            terr = [x['id'] for x in a.get('included', []) if x['type'] == 'territories']
            print('    availability:', json.dumps(A(a['data'])), 'territories:', len(terr), 'USA' in terr, 'TUR' in terr)
        else: print('    availability: YOK/okunamadı')

    hdr('SUBSCRIPTION GROUPS')
    groups, inc = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'include': 'subscriptions,subscriptionGroupLocalizations', 'limit': 50})
    for g in groups:
        show('group ' + g['id'], g)
        for x in inc:
            if x['type'] == 'subscriptionGroupLocalizations': show('  groupLoc', x)
        for x in inc:
            if x['type'] != 'subscriptions': continue
            sid = x['id']; show('  SUB ' + sid, x)
            d = get(f'/v1/subscriptions/{sid}', {'include': 'subscriptionLocalizations,appStoreReviewScreenshot,introductoryOffers,promotionalOffers', 'limit[introductoryOffers]': 50})
            if d:
                for y in d.get('included', []):
                    if y['type'] == 'subscriptionLocalizations': show('      loc', y)
                    elif y['type'] == 'subscriptionAppStoreReviewScreenshots': show('      reviewScreenshot', y, ['fileName', 'fileSize', 'assetDeliveryState'])
                if not (((d['data'].get('relationships') or {}).get('appStoreReviewScreenshot') or {}).get('data')): print('      reviewScreenshot: YOK')
            io, ioinc = allpages(f'/v1/subscriptions/{sid}/introductoryOffers', {'include': 'territory', 'limit': 200})
            kinds = {}
            for y in io:
                a = A(y); k = (a.get('offerMode'), a.get('duration'), a.get('numberOfPeriods'), a.get('startDate'), a.get('endDate')); kinds[k] = kinds.get(k, 0) + 1
            print('      introOffers:', len(io), {str(k): v for k, v in kinds.items()})
            terrs = [((y.get('relationships') or {}).get('territory') or {}).get('data', {}).get('id') for y in io]
            print('      intro USA/TUR:', 'USA' in terrs, 'TUR' in terrs)
            pr = get(f'/v1/subscriptions/{sid}/prices', {'include': 'territory,subscriptionPricePoint', 'filter[territory]': 'TUR,USA,GBR,DEU', 'limit': 20})
            if pr:
                pp = {y['id']: A(y) for y in pr.get('included', []) if y['type'] == 'subscriptionPricePoints'}
                for y in pr['data']:
                    rel = y.get('relationships') or {}
                    t = (rel.get('territory') or {}).get('data', {}).get('id'); ppid = (rel.get('subscriptionPricePoint') or {}).get('data', {}).get('id')
                    print('      price', t, json.dumps(A(y)), json.dumps(pp.get(ppid)))
                if not pr['data']: print('      price: YOK (TUR/USA/GBR/DEU)')
            a = get(f'/v1/subscriptions/{sid}/subscriptionAvailability', {'include': 'availableTerritories', 'limit[availableTerritories]': 200}, quiet=True)
            if a:
                terr = [y['id'] for y in a.get('included', []) if y['type'] == 'territories']
                print('      availability:', json.dumps(A(a['data'])), 'territories:', len(terr), 'USA:', 'USA' in terr, 'TUR:', 'TUR' in terr)
            else: print('      availability: YOK/okunamadı')

    hdr('REVIEW SUBMISSIONS')
    rs, inc = allpages('/v1/reviewSubmissions', {'filter[app]': aid, 'include': 'items,appStoreVersionForReview', 'limit': 20})
    for r in rs:
        show('submission ' + r['id'], r)
        for it in ((r.get('relationships') or {}).get('items') or {}).get('data') or []:
            x = next((y for y in inc if y['id'] == it['id']), None)
            if x:
                rel = {k: v.get('data') for k, v in (x.get('relationships') or {}).items() if v.get('data')}
                print('    item', it['id'], json.dumps(A(x)), json.dumps(rel))

    hdr('HESAPTAKI UYGULAMALAR (ürün durumları; ücretli sözleşme göstergesi)')
    apps, _ = allpages('/v1/apps', {'limit': 50, 'fields[apps]': 'name,bundleId'})
    for ap in apps:
        if not ap: continue
        st = {}
        i2, _ = allpages(f"/v1/apps/{ap['id']}/inAppPurchasesV2", {'limit': 50, 'fields[inAppPurchases]': 'state,productId'})
        for p in i2: st['iap:' + str(A(p).get('state'))] = st.get('iap:' + str(A(p).get('state')), 0) + 1
        g2, ginc = allpages(f"/v1/apps/{ap['id']}/subscriptionGroups", {'include': 'subscriptions', 'limit': 50})
        for x in ginc:
            if x['type'] == 'subscriptions': st['sub:' + str(A(x).get('state'))] = st.get('sub:' + str(A(x).get('state')), 0) + 1
        v2, _ = allpages(f"/v1/apps/{ap['id']}/appStoreVersions", {'limit': 3, 'fields[appStoreVersions]': 'versionString,appStoreState,platform'})
        print('  ', A(ap).get('bundleId'), '|', A(ap).get('name'), '| sürümler:', [(A(v).get('versionString'), A(v).get('appStoreState')) for v in v2], '| ürünler:', st)

    hdr('TESTFLIGHT GRUPLARI')
    bg, _ = allpages(f'/v1/apps/{aid}/betaGroups', {'limit': 20})
    for g in bg:
        show('betaGroup ' + g['id'], g, ['name', 'isInternalGroup', 'hasAccessToAllBuilds', 'publicLinkEnabled', 'feedbackEnabled'])
    bl, _ = allpages(f'/v1/apps/{aid}/betaAppLocalizations', {'limit': 20})
    for x in bl: show('betaAppLoc', x, ['locale', 'description', 'feedbackEmail' if False else 'locale'])
    br = get(f'/v1/apps/{aid}/betaAppReviewDetail', quiet=True)
    if br and br.get('data'):
        a = A(br['data']); print('  betaReviewDetail:', json.dumps({'demoAccountRequired': a.get('demoAccountRequired'), 'notes': a.get('notes')}, ensure_ascii=False))

    hdr('SUBSCRIPTION STATUS URL / diğer')
    show('app urls', app, ['subscriptionStatusUrl', 'subscriptionStatusUrlVersion', 'subscriptionStatusUrlForSandbox', 'subscriptionStatusUrlVersionForSandbox', 'contentRightsDeclaration', 'streamlinedPurchasingEnabled'])

if __name__ == '__main__':
    main()
