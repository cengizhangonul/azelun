#!/usr/bin/env python3
# Azelun: yalnızca OKUR. İki aboneliğin tanıtım tekliflerini (ücretsiz deneme) ülke ülke listeler.
import sys
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from collections import Counter
BUNDLE = 'com.azelun.app'
def main():
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); aid = j['data'][0]['id']
    groups, ginc = allpages(f'/v1/apps/{aid}/subscriptionGroups', {'include': 'subscriptions', 'limit': 50})
    for x in ginc:
        if x['type'] != 'subscriptions': continue
        pid = A(x).get('productId'); hdr(pid + ' | ' + str(A(x).get('state')) + ' | süre ' + str(A(x).get('subscriptionPeriod')))
        offers, oinc = allpages(f"/v1/subscriptions/{x['id']}/introductoryOffers", {'include': 'territory', 'limit': 200}, cap=5)
        def tid(o): return (((o.get('relationships') or {}).get('territory') or {}).get('data') or {}).get('id')
        print('  teklif sayısı:', len(offers))
        c = Counter((A(o).get('offerMode'), A(o).get('duration'), A(o).get('numberOfPeriods'), A(o).get('startDate'), A(o).get('endDate')) for o in offers)
        for k, v in c.most_common(8): print('   ', v, 'ülke ->', k)
        have = {tid(o) for o in offers}
        for t in ('USA', 'TUR', 'GBR', 'DEU', 'CHN'):
            o = next((o for o in offers if tid(o) == t), None)
            print('   ', t, '->', (A(o).get('offerMode'), A(o).get('duration'), A(o).get('numberOfPeriods'), A(o).get('startDate'), A(o).get('endDate')) if o else 'YOK')
        # fiyatlar: USA ve TUR
        for t in ('USA', 'TUR'):
            pr = get(f"/v1/subscriptions/{x['id']}/prices", {'filter[territory]': t, 'include': 'subscriptionPricePoint', 'limit': 10}, quiet=True) or {}
            pts = [A(i).get('customerPrice') for i in pr.get('included', []) if i['type'] == 'subscriptionPricePoints']
            print('    fiyat', t, pts, [(A(p).get('startDate'), A(p).get('preserved')) for p in pr.get('data', [])])
if __name__ == '__main__':
    main()
