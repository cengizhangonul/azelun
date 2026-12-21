#!/usr/bin/env python3
# Azelun 1.0.1: yeni derleme (22+) hazır olunca incelemedeki gönderimi geri çeker, yeni derlemeyi bağlar,
# sürümü ve satın alma ürünlerini tek gönderimde yeniden incelemeye yollar.
import sys, time, json
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_meta import call, err

VER = '1.0.1'; MINB = 22
SUBS = ['6845751478', '6845751596']; IAP = '6845751938'

def items_of(sid):
    it, _ = allpages(f"/v1/reviewSubmissions/{sid}/items")
    return it

def rels(i):
    return {k: (r.get('data') or {}).get('id') for k, r in (i.get('relationships') or {}).items() if isinstance(r, dict) and r.get('data')}

def main():
    aid = get('/v1/apps', {'filter[bundleId]': 'com.azelun.app'})['data'][0]['id']
    hdr('YENİ DERLEME')
    b = None
    for _ in range(75):
        bs, _ = allpages('/v1/builds', {'filter[app]': aid, 'filter[preReleaseVersion.version]': VER, 'sort': '-uploadedDate', 'limit': 5})
        ok = [x for x in bs if A(x).get('processingState') == 'VALID' and int(A(x).get('version') or 0) >= MINB]
        print(' ', [(A(x).get('version'), A(x).get('processingState')) for x in bs])
        if ok: b = ok[0]; break
        time.sleep(60)
    if not b: print('  yeni derleme yok, hiçbir şey değişmedi'); sys.exit(1)
    print('  derleme', A(b).get('version'))

    vers, _ = allpages(f'/v1/apps/{aid}/appStoreVersions', {'limit': 10})
    v = next(x for x in vers if A(x).get('versionString') == VER)
    print('  sürüm durumu:', A(v).get('appStoreState'))

    hdr('GERİ ÇEKME')
    subs, _ = allpages('/v1/reviewSubmissions', {'filter[app]': aid, 'filter[platform]': 'IOS', 'limit': 20})
    for s in subs:
        if A(s).get('state') in ('WAITING_FOR_REVIEW', 'IN_REVIEW', 'UNRESOLVED_ISSUES'):
            st, r = call('PATCH', f"/v1/reviewSubmissions/{s['id']}", {'data': {'type': 'reviewSubmissions', 'id': s['id'], 'attributes': {'canceled': True}}})
            print('  iptal', s['id'], A(s).get('state'), '->', st, '' if st < 300 else err(r))
    for _ in range(30):
        j = get(f"/v1/appStoreVersions/{v['id']}"); stt = A(j['data']).get('appStoreState')
        print('  sürüm:', stt)
        if stt in ('DEVELOPER_REJECTED', 'PREPARE_FOR_SUBMISSION', 'REJECTED', 'METADATA_REJECTED'): break
        time.sleep(20)

    hdr('YENİ DERLEMEYİ BAĞLA')
    st, r = call('PATCH', f"/v1/appStoreVersions/{v['id']}/relationships/build", {'data': {'type': 'builds', 'id': b['id']}})
    print('  ->', st, '' if st < 300 else err(r))

    hdr('YENİDEN GÖNDER')
    subs, _ = allpages('/v1/reviewSubmissions', {'filter[app]': aid, 'filter[platform]': 'IOS', 'limit': 20})
    for s in subs: print(' ', s['id'], A(s).get('state'), [rels(i) for i in items_of(s['id'])] if A(s).get('state') != 'COMPLETE' else '')
    d = next((s for s in subs if A(s).get('state') == 'READY_FOR_REVIEW'), None)
    if not d:
        st, r = call('POST', '/v1/reviewSubmissions', {'data': {'type': 'reviewSubmissions', 'attributes': {'platform': 'IOS'},
                     'relationships': {'app': {'data': {'type': 'apps', 'id': aid}}}}})
        print('  yeni taslak ->', st, '' if st < 300 else err(r)); d = r['data']
    have = [rels(i) for i in items_of(d['id'])]
    if not any(x.get('appStoreVersion') for x in have):
        st, r = call('POST', '/v1/reviewSubmissionItems', {'data': {'type': 'reviewSubmissionItems', 'relationships': {
            'reviewSubmission': {'data': {'type': 'reviewSubmissions', 'id': d['id']}},
            'appStoreVersion': {'data': {'type': 'appStoreVersions', 'id': v['id']}}}}})
        print('  sürüm ekle ->', st, '' if st < 300 else err(r))
    have = [rels(i) for i in items_of(d['id'])]
    print('  taslak öğeleri:', have)
    # ürünler taslakta mı? (API ürün ekleyemiyorsa durur, Grok arayüzden ekler)
    ids = json.dumps(have)
    urun_var = all(x in ids for x in SUBS + [IAP])
    print('  ürünler taslakta:', urun_var)
    if urun_var:
        st, r = call('PATCH', f"/v1/reviewSubmissions/{d['id']}", {'data': {'type': 'reviewSubmissions', 'id': d['id'], 'attributes': {'submitted': True}}})
        print('  GÖNDER ->', st, '' if st < 300 else err(r))
    else:
        print('  ÜRÜNLER EKSİK: gönderilmedi; arayüzden 3 ürün + Burç+ grubu taslağa eklenmeli')

    hdr('SON DURUM')
    j = get(f"/v1/appStoreVersions/{v['id']}?include=build"); print('  sürüm', A(j['data']).get('appStoreState'), [A(x).get('version') for x in j.get('included', [])])
    for p in SUBS:
        j = get(f'/v1/subscriptions/{p}'); print(' ', A(j['data']).get('productId'), A(j['data']).get('state'))
    j = get(f'/v2/inAppPurchases/{IAP}'); print(' ', A(j['data']).get('productId'), A(j['data']).get('state'))

if __name__ == '__main__':
    main()
