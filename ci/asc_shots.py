#!/usr/bin/env python3
# Azelun: İngilizce (en-US) mağaza sayfasına ekran görüntülerini yükler (iPhone 6.7/6.9 inç seti).
# Aynı sette eski görüntü varsa önce onları kaldırır. Türkçe sayfaya dokunmaz.
import os, sys, time, hashlib, requests
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_fix import call, err

BUNDLE = 'com.azelun.app'
LOCALE = 'en-US'
TYPE = 'APP_IPHONE_67'
FILES = ['store/en/en1-today.png', 'store/en/en2-calendar.png', 'store/en/en3-horoscope.png', 'store/en/en4-feelings.png']

def main():
    for f in FILES:
        assert os.path.exists(f), f
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); aid = j['data'][0]['id']
    vers, vinc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'include': 'appStoreVersionLocalizations', 'limit': 5})
    ver = vers[0]; print('sürüm:', A(ver).get('versionString'), A(ver).get('appStoreState'))
    loc = next((x for x in vinc if x['type'] == 'appStoreVersionLocalizations' and A(x).get('locale') == LOCALE), None)
    assert loc, 'en-US sayfası yok'
    sets, sinc = allpages(f"/v1/appStoreVersionLocalizations/{loc['id']}/appScreenshotSets", {'include': 'appScreenshots', 'limit': 20})
    st = next((x for x in sets if A(x).get('screenshotDisplayType') == TYPE), None)
    if not st:
        code, r = call('POST', '/v1/appScreenshotSets', {'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': TYPE},
                       'relationships': {'appStoreVersionLocalization': {'data': {'type': 'appStoreVersionLocalizations', 'id': loc['id']}}}}})
        print('set oluşturuldu ->', code, '' if code < 300 else err(r)); assert code < 300
        st = r['data']
    else:
        old = [x for x in sinc if x['type'] == 'appScreenshots']
        for x in old:
            code, r = call('DELETE', f"/v1/appScreenshots/{x['id']}")
            print('  eski görüntü silindi ->', code)
    ids = []
    for f in FILES:
        data = open(f, 'rb').read(); name = os.path.basename(f)
        code, r = call('POST', '/v1/appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': name, 'fileSize': len(data)},
                       'relationships': {'appScreenshotSet': {'data': {'type': 'appScreenshotSets', 'id': st['id']}}}}})
        if code >= 300: print('  ayırma hatası', name, code, err(r)); sys.exit(1)
        sid = r['data']['id']; ops = A(r['data']).get('uploadOperations') or []
        for op in ops:
            h = {x['name']: x['value'] for x in (op.get('requestHeaders') or [])}
            rr = requests.request(op['method'], op['url'], headers=h, data=data[op['offset']:op['offset'] + op['length']], timeout=120)
            if rr.status_code >= 300: print('  parça yükleme hatası', name, rr.status_code); sys.exit(1)
        code, r = call('PATCH', f'/v1/appScreenshots/{sid}', {'data': {'type': 'appScreenshots', 'id': sid, 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(data).hexdigest()}}})
        print(f'  {name}: {len(data)} bayt, {len(ops)} parça ->', code, '' if code < 300 else err(r))
        ids.append(sid)
    # sıra
    code, r = call('PATCH', f"/v1/appScreenshotSets/{st['id']}/relationships/appScreenshots", {'data': [{'type': 'appScreenshots', 'id': i} for i in ids]})
    print('sıra ->', code, '' if code < 300 else err(r))
    # işlenmesini bekle
    for _ in range(30):
        time.sleep(4)
        states = []
        for i in ids:
            g = get(f'/v1/appScreenshots/{i}', quiet=True)
            states.append(((A((g or {}).get('data')).get('assetDeliveryState') or {}).get('state')))
        if all(s in ('COMPLETE', 'FAILED') for s in states): break
    print('durumlar:', states)
    for i in ids:
        g = get(f'/v1/appScreenshots/{i}', quiet=True); a = A((g or {}).get('data'))
        print('  ', a.get('fileName'), (a.get('assetDeliveryState') or {}).get('state'), (a.get('assetDeliveryState') or {}).get('errors'), (a.get('imageAsset') or {}).get('width'), (a.get('imageAsset') or {}).get('height'))
    if any(s != 'COMPLETE' for s in states): sys.exit(1)

if __name__ == '__main__':
    main()
