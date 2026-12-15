#!/usr/bin/env python3
# Azelun: yalnızca inceleme notlarını günceller.
import sys
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr
from asc_fix import call, err
BUNDLE = 'com.azelun.app'
def main():
    notes = open('ci/review_notes.txt', encoding='utf-8').read().strip()
    j = get('/v1/apps', {'filter[bundleId]': BUNDLE}); aid = j['data'][0]['id']
    vers, vinc = allpages(f'/v1/apps/{aid}/appStoreVersions', {'include': 'appStoreReviewDetail', 'limit': 5})
    print('sürüm:', A(vers[0]).get('versionString'), A(vers[0]).get('appStoreState'))
    rd = next((x for x in vinc if x['type'] == 'appStoreReviewDetails'), None)
    st, r = call('PATCH', f"/v1/appStoreReviewDetails/{rd['id']}", {'data': {'type': 'appStoreReviewDetails', 'id': rd['id'], 'attributes': {'notes': notes}}})
    print('notlar ->', st, '' if st < 300 else err(r), '| uzunluk', len(notes))
    g = get(f"/v1/appStoreReviewDetails/{rd['id']}", quiet=True) or {}
    n2 = A(g.get('data')).get('notes') or ''
    print('okunan ilk satır:', n2.split('\n')[0][:90]); print('demo hesabı gerekli mi:', A(g.get('data')).get('demoAccountRequired'))
if __name__ == '__main__':
    main()
