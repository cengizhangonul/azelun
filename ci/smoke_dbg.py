#!/usr/bin/env python3
# YALNIZCA simülatör sınaması içindir (mağaza derlemesine girmez): uygulama sayfasına, sınama argümanıyla
# açıldığında ekranın üstünde ölçüleri gösteren küçük bir tanı satırı ekler ve 50. saniyede ödeme ekranını
# kullanıcının yolundan (Ayarlar > Burç+) yeniden açar. Böylece iPad'de sayfanın (sheet) konumu görülebilir.
import json, re
p = 'mobile/appHtml.js'
s = open(p, encoding='utf-8').read()
m = re.match(r'^(// [^\n]*\n)export default (".*");\s*$', s, re.S)
assert m, 'appHtml.js biçimi beklenenden farklı'
html = json.loads(m.group(2))
DBG = r"""<script>
(function(){var A=window.__APP__||{};if(!A.test)return;
var d=document.createElement('div');d.style.cssText='position:fixed;left:2px;top:2px;z-index:99999;font:9px/1.15 monospace;background:#ff0;color:#000;padding:1px 3px;max-width:98%;white-space:pre-wrap;pointer-events:none';
document.documentElement.appendChild(d);var t0=Date.now(),note='';
function r(e){var x=e&&e.getBoundingClientRect();return x?[Math.round(x.left),Math.round(x.top),Math.round(x.width),Math.round(x.height)].join(','):'-'}
function q(s){return document.querySelector(s)}
setInterval(function(){var sh=q('#sh'),bd=q('#bd'),app=q('#app'),cs=sh?getComputedStyle(sh):{};
d.textContent='t='+Math.round((Date.now()-t0)/1000)+' in='+innerWidth+'x'+innerHeight+' vv='+(window.visualViewport?Math.round(visualViewport.width)+'x'+Math.round(visualViewport.height)+'@'+Math.round(visualViewport.offsetTop):'-')+' de='+document.documentElement.clientWidth+'x'+document.documentElement.clientHeight+' dpr='+devicePixelRatio+'\napp='+r(app)+' sh='+r(sh)+' ['+(sh?sh.className:'')+'] '+cs.visibility+' '+String(cs.transform).slice(0,34)+'\nbd=['+(bd?bd.className:'')+'] kids='+(sh?sh.children.length:0)+' sH='+(sh?sh.scrollHeight:0)+' buy='+(q('#sh [data-a=buy]')?1:0)+' '+note},400);
setTimeout(function(){try{var c=q('#sh [data-a=close]')||q('#bd');if(c)c.click();note='kapandi';
 setTimeout(function(){var g=q('#app [data-t=gizlilik]');if(g)g.click();note='ayarlar';
  setTimeout(function(){var b=q('#scr [data-a=pay]');if(b){b.scrollIntoView({block:'center'});b.click();note='kullanici-yolu-ile-acildi'}else note='pay-dugmesi-yok'},1500)},1500)}catch(e){note='hata '+e.message}},50000);
})();
</script>
"""
assert html.count('</body>') == 1
html = html.replace('</body>', DBG + '</body>')
open(p, 'w', encoding='utf-8').write(m.group(1) + 'export default ' + json.dumps(html, ensure_ascii=False) + ';\n')
print('tanı satırı eklendi:', len(html))
