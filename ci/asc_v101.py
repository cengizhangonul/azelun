#!/usr/bin/env python3
# Azelun 1.0.1: sürümü oluşturur, "Yenilikler" metnini yazar, 1.0.1 derlemesini bağlar,
# satın alma ürünlerinin bulunduğu taslak gönderime sürümü ekler ve incelemeye gönderir.
import os, sys, time, json
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_meta import call, err

VER = '1.0.1'
NEW = {'tr': 'Satın alma ve abonelik iyileştirmeleri, küçük düzeltmeler.',
       'en-US': 'Improvements to purchases and subscriptions, plus small fixes.'}
SUBMIT = os.environ.get('SUBMIT') == '1'

def main():
    aid = get('/v1/apps', {'filter[bundleId]': 'com.azelun.app'})['data'][0]['id']
    hdr('DERLEME')
    b = None
    for i in range(60):
        bs, _ = allpages('/v1/builds', {'filter[app]': aid, 'filter[preReleaseVersion.version]': VER, 'sort': '-uploadedDate', 'limit': 5})
        ok = [x for x in bs if A(x).get('processingState') == 'VALID']
        print(' ', [(A(x).get('version'), A(x).get('processingState')) for x in bs])
        if ok: b = ok[0]; break
        time.sleep(60)
    if not b: print('  1.0.1 derlemesi hazır değil'); sys.exit(1)
    print('  derleme:', A(b).get('version'), b['id'])

    hdr('SÜRÜM')
    vers, _ = allpages(f'/v1/apps/{aid}/appStoreVersions', {'limit': 10})
    v = next((x for x in vers if A(x).get('versionString') == VER), None)
    if not v:
        st, r = call('POST', '/v1/appStoreVersions', {'data': {'type': 'appStoreVersions',
                     'attributes': {'platform': 'IOS', 'versionString': VER, 'releaseType': 'AFTER_APPROVAL'},
                     'relationships': {'app': {'data': {'type': 'apps', 'id': aid}}}}})
        print('  oluşturma ->', st, '' if st < 300 else err(r))
        v = r['data'] if st < 300 else None
        if not v: sys.exit(1)
    print('  sürüm:', A(v).get('versionString'), A(v).get('appStoreState'), v['id'])
    st, r = call('PATCH', f"/v1/appStoreVersions/{v['id']}/relationships/build", {'data': {'type': 'builds', 'id': b['id']}})
    print('  derleme bağla ->', st, '' if st < 300 else err(r))
    locs, _ = allpages(f"/v1/appStoreVersions/{v['id']}/appStoreVersionLocalizations")
    for l in locs:
        lc = A(l).get('locale'); txt = NEW.get(lc, NEW['en-US'])
        st, r = call('PATCH', f"/v1/appStoreVersionLocalizations/{l['id']}", {'data': {'type': 'appStoreVersionLocalizations', 'id': l['id'], 'attributes': {'whatsNew': txt}}})
        print('  yenilikler', lc, '->', st, '' if st < 300 else err(r))
    # inceleme notu: önceki sürümden kopyalanmadıysa ekle
    rd = get(f"/v1/appStoreVersions/{v['id']}/appStoreReviewDetail", quiet=True)
    notes = open('ci/review_notes.txt', encoding='utf-8').read().strip()
    notes = 'VERSION 1.0.1 — submitted together with the app\'s first in-app purchases (Burç+ Monthly, Burç+ Yearly, 2027 Report). The app is otherwise the same as the approved 1.0.\n' + notes.split('\n', 1)[1]
    if rd and rd.get('data'):
        st, r = call('PATCH', f"/v1/appStoreReviewDetails/{rd['data']['id']}", {'data': {'type': 'appStoreReviewDetails', 'id': rd['data']['id'], 'attributes': {'notes': notes[:3900]}}})
    else:
        st, r = call('POST', '/v1/appStoreReviewDetails', {'data': {'type': 'appStoreReviewDetails', 'attributes': {
            'contactFirstName': 'Cengizhan', 'contactLastName': 'Gönül', 'contactPhone': '+905335937216', 'contactEmail': 'cengizhangonul@gmail.com',
            'demoAccountRequired': False, 'notes': notes[:3900]}, 'relationships': {'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': v['id']}}}}})
    print('  inceleme notu ->', st, '' if st < 300 else err(r))

    hdr('TASLAK GÖNDERİM')
    subs, sinc = allpages('/v1/reviewSubmissions', {'filter[app]': aid, 'filter[platform]': 'IOS', 'include': 'items', 'limit': 20})
    for s in subs: print(' ', s['id'], A(s).get('state'))
    d = next((s for s in subs if A(s).get('state') == 'READY_FOR_REVIEW'), None)
    if not d:
        st, r = call('POST', '/v1/reviewSubmissions', {'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'},
                     'relationships': {'app': {'data': {'type': 'apps', 'id': aid}}}}})
        print('  yeni taslak ->', st, '' if st < 300 else err(r)); d = r['data']
    items, _ = allpages(f"/v1/reviewSubmissions/{d['id']}/items")
    has_v = any(((i.get('relationships') or {}).get('appStoreVersion') or {}).get('data') for i in items)
    print('  taslaktaki öğeler:', len(items), '| sürüm var mı:', has_v)
    if not has_v:
        st, r = call('POST', '/v1/reviewSubmissionItems', {'data': {'type': 'reviewSubmissionItems',
                     'relationships': {'reviewSubmission': {'data': {'type': 'reviewSubmissions', 'id': d['id']}},
                                       'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': v['id']}}}}})
        print('  sürümü taslağa ekle ->', st, '' if st < 300 else err(r))
    items, _ = allpages(f"/v1/reviewSubmissions/{d['id']}/items")
    for i in items:
        print('   öğe', A(i).get('state'), json.dumps({k: (r.get('data') or {}).get('id') for k, r in (i.get('relationships') or {}).items() if isinstance(r, dict) and r.get('data')}))
    if SUBMIT:
        st, r = call('PATCH', f"/v1/reviewSubmissions/{d['id']}", {'data': {'type': 'reviewSubmissions', 'id': d['id'], 'attributes': {'submitted': True}}})
        print('  GÖNDER ->', st, '' if st < 300 else err(r))
    hdr('SON DURUM')
    j = get(f"/v1/appStoreVersions/{v['id']}"); print('  sürüm', A(j['data']).get('appStoreState'))
    for p in ('6845751478', '6845751596'):
        j = get(f'/v1/subscriptions/{p}'); print(' ', A(j['data']).get('productId'), A(j['data']).get('state'))
    j = get('/v2/inAppPurchases/6845751938'); print(' ', A(j['data']).get('productId'), A(j['data']).get('state'))

if __name__ == '__main__':
    main()
