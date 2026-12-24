#!/usr/bin/env python3
# Azelun: Burç+ Yıllık için 1 yıllık ücretsiz teklif kodu + 1 adet tek kullanımlık kod.
# Kod herkese açık loglarda görünmesin diye yalnız şifrelenmiş olarak yazılır.
import sys, time, subprocess, base64, requests
sys.path.insert(0, 'ci')
from asc import get, allpages, A, hdr, token, BASE
from asc_meta import call, err

SUB = '6845751596'
NAME = 'Hediye Burc+ 1 Yil'

def sifrele(txt):
    out = subprocess.run(['openssl', 'pkeyutl', '-encrypt', '-pubin', '-inkey', 'ci/kod_pub.pem',
                          '-pkeyopt', 'rsa_padding_mode:oaep'], input=txt.encode(), capture_output=True, check=True).stdout
    return base64.b64encode(out).decode()

def main():
    hdr('TEKLİF KODU')
    ocs, _ = allpages(f'/v1/subscriptions/{SUB}/offerCodes')
    oc = next((o for o in ocs if A(o).get('name') == NAME), None)
    if not oc:
        base = {'name': NAME, 'customerEligibilities': ['NEW', 'EXISTING', 'EXPIRED'],
                'offerEligibility': 'STACK_WITH_INTRO_OFFERS', 'duration': 'ONE_YEAR',
                'offerMode': 'FREE_TRIAL', 'numberOfPeriods': 1}
        body = {'data': {'type': 'subscriptionOfferCodes', 'attributes': base,
                         'relationships': {'subscription': {'data': {'type': 'subscriptions', 'id': SUB}}}}}
        st, r = call('POST', '/v1/subscriptionOfferCodes', body)
        print('  deneme 1 ->', st, '' if st < 300 else err(r))
        if st >= 300:
            # fiyat listesi isteniyorsa: aboneliğin satıldığı her ülke için ücretsiz fiyat kaydı
            av = get(f'/v1/subscriptions/{SUB}/subscriptionAvailability')
            tl, _ = allpages(f"/v1/subscriptionAvailabilities/{av['data']['id']}/availableTerritories", {'limit': 200}, cap=10)
            terr = [x['id'] for x in tl]
            print('  ülke sayısı:', len(terr))
            inc, rel = [], []
            for i, t in enumerate(terr):
                lid = f'${{p{i}}}'
                inc.append({'type': 'subscriptionOfferCodePrices', 'id': lid,
                            'relationships': {'territory': {'data': {'type': 'territories', 'id': t}}}})
                rel.append({'type': 'subscriptionOfferCodePrices', 'id': lid})
            body['data']['relationships']['prices'] = {'data': rel}
            body['included'] = inc
            st, r = call('POST', '/v1/subscriptionOfferCodes', body)
            print('  deneme 2 ->', st, '' if st < 300 else err(r))
        if st >= 300: sys.exit(1)
        oc = r['data']
    print('  teklif:', A(oc).get('name'), A(oc).get('duration'), A(oc).get('offerMode'), oc['id'])

    hdr('TEK KULLANIMLIK KODLAR (500)')
    import re
    codes, _ = allpages(f"/v1/subscriptionOfferCodes/{oc['id']}/oneTimeUseCodes")
    c = codes[0] if codes else None
    if not c:
        st, r = call('POST', '/v1/subscriptionOfferCodeOneTimeUseCodes', {'data': {'type': 'subscriptionOfferCodeOneTimeUseCodes',
                     'attributes': {'numberOfCodes': 500, 'expirationDate': '2027-06-20'},
                     'relationships': {'offerCode': {'data': {'type': 'subscriptionOfferCodes', 'id': oc['id']}}}}})
        print('  oluştur ->', st, '' if st < 300 else err(r))
        if st >= 300: sys.exit(1)
        c = r['data']
    print('  küme:', c['id'], A(c).get('numberOfCodes'), A(c).get('expirationDate'))
    for _ in range(40):
        rr = requests.get(f"{BASE}/v1/subscriptionOfferCodeOneTimeUseCodes/{c['id']}/values",
                          headers={'Authorization': 'Bearer ' + token()}, timeout=60)
        if rr.status_code == 200 and rr.text.strip():
            ls = [l for l in rr.text.splitlines() if l.strip()]
            print('  satır:', len(ls), '| biçim:', [re.sub(r'[A-Za-z0-9]', 'X', l)[:40] for l in ls[:3]])
            kods = []
            for l in ls:
                for tok in re.split(r'[,;\s"]+', l):
                    if re.fullmatch(r'[A-Za-z0-9]{6,24}', tok) and not tok.lower().startswith(('code', 'offer')):
                        kods.append(tok); break
            print('  kod sayısı:', len(kods))
            if kods:
                print('  SIFRELI:', sifrele(kods[0]))
                return
        print('  bekleniyor', rr.status_code); time.sleep(30)
    print('  kodlar henüz hazır değil')

if __name__ == '__main__':
    main()
