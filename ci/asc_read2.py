#!/usr/bin/env python3
# Azelun: yalnızca OKUR. Yaş sınırı beyanı, kategoriler, satış bölgelerinin durumu. Hiçbir şeyi değiştirmez.
import sys
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr

BUNDLE = 'com.azelun.app'

def main():
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); app = j['data'][0]; aid = app['id']
    print('uygulama:', A(app).get('name'), '| ana dil:', A(app).get('primaryLocale'), '| içerik hakları:', A(app).get('contentRightsDeclaration'))
    hdr('SATIŞ BÖLGELERİ (okuma)')
    ta, _ = allpages(f'/v2/appAvailabilities/{aid}/territoryAvailabilities', {'limit': 200, 'include': 'territory'})
    def tid(x): return (((x.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id')
    print('  toplam:', len(ta), '| açık:', sum(1 for x in ta if A(x).get('available')))
    for x in ta:
        if tid(x) in ('CHN', 'KOR', 'TUR', 'USA', 'DEU', 'VNM'):
            print('  ', tid(x), 'açık:', A(x).get('available'), '| durum:', A(x).get('contentStatuses'), '| çıkış:', A(x).get('releaseDate'), '| ön sipariş:', A(x).get('preOrderEnabled'))
    from collections import Counter
    c = Counter(str(A(x).get('contentStatuses')) for x in ta)
    print('  durum dağılımı:', dict(c))
    odd = [(tid(x), A(x).get('contentStatuses')) for x in ta if A(x).get('contentStatuses') not in (None, [], ['AVAILABLE'])]
    print('  özel durumu olan bölgeler:', odd[:60])

    hdr('YAŞ SINIRI BEYANI (okuma)')
    infos, inc = allpages(f'/v1/apps/{aid}/appInfos', {'include': 'ageRatingDeclaration,primaryCategory,secondaryCategory'})
    for i in infos:
        print('  appInfo:', A(i).get('state'), '| yaş:', A(i).get('appStoreAgeRating'), '| kategori:', ((i.get('relationships') or {}).get('primaryCategory') or {}).get('data'), ((i.get('relationships') or {}).get('secondaryCategory') or {}).get('data'))
    for x in inc:
        if x['type'] == 'ageRatingDeclarations':
            a = A(x); print('  beyan (dolu olanlar):', {k: v for k, v in a.items() if v not in (None, 'NONE', False)})
            print('  NONE/False olanlar:', sorted(k for k, v in a.items() if v in ('NONE', False)))
            print('  boş (None) olanlar:', sorted(k for k, v in a.items() if v is None))

if __name__ == '__main__':
    main()
