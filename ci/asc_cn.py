#!/usr/bin/env python3
# Azelun: Çin (anakara) mağazasını uygulamanın satış bölgelerinden çıkarır; diğer bölgelere dokunmaz.
# (Hesap sahibinin onayıyla.) Çin mağazası ICP kaydı ve üretken yapay zekâ izni ister; belgeler olursa sonradan geri açılır.
import sys
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_fix import call, err

BUNDLE = 'com.azelun.app'
KAPAT = {'CHN'}

def main():
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); app = j['data'][0]; aid = app['id']
    hdr('SATIŞ BÖLGELERİ')
    ta, _ = allpages(f'/v2/appAvailabilities/{aid}/territoryAvailabilities', {'limit': 200, 'include': 'territory'})
    def tid(x): return (((x.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id')
    print('  önce: toplam', len(ta), '| açık', sum(1 for x in ta if A(x).get('available')))
    for x in ta:
        if tid(x) in KAPAT:
            print('  ', tid(x), 'açık mı:', A(x).get('available'))
            if A(x).get('available'):
                st, r = call('PATCH', f"/v1/territoryAvailabilities/{x['id']}", {'data': {'type': 'territoryAvailabilities', 'id': x['id'], 'attributes': {'available': False}}})
                print('   kapatıldı ->', st, '' if st < 300 else err(r))
    ta, _ = allpages(f'/v2/appAvailabilities/{aid}/territoryAvailabilities', {'limit': 200, 'include': 'territory'})
    print('  sonra: açık', sum(1 for x in ta if A(x).get('available')), '| kapalı:', sorted(tid(x) for x in ta if not A(x).get('available')))

if __name__ == '__main__':
    main()
