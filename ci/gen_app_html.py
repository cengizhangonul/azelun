# Web önizlemesinden (nar/index.html) uygulama HTML'ini üretir: python3 ci/gen_app_html.py <kaynak.html>
# Uygulamaya yalnızca telefon çerçevesi (#app), stiller ve betikler girer; önizleme sayfasının tanıtım ve not
# bölümleri uygulama paketine alınmaz.
import sys,json,re
src=open(sys.argv[1],encoding='utf-8').read()
old=open('mobile/app.html',encoding='utf-8').read()
i=old.index('<style id="appmode">');j=old.index('</head>',i)
block=old[i:j]
src=re.sub(r'<meta name="viewport"[^>]*>','<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">',src,count=1)
src=re.sub(r'<title>.*?</title>','<title>Azelun</title>',src,count=1,flags=re.S)
assert '<style id="appmode">' not in src
h=src.index('</head>');b0=src.index('<body',h);b1=src.index('>',b0)+1;be=src.rindex('</body>')
head=src[:h]+block+src[h:b1]
body=src[b1:be]
a0=body.index('<div class="phone" id="app"');a1=body.index('<div class="scn" id="scn">',a0)
app=body[a0:a1].rstrip()
assert app.endswith('</div>') and app.count('<div')==app.count('</div>'),(app.count('<div'),app.count('</div>'))
svg=re.search(r'<svg width="0" height="0"[^>]*>.*?</svg>',body[:a0],re.S)
styles=re.findall(r'<style[^>]*>.*?</style>',body,re.S)
scripts=re.findall(r'<script[^>]*>.*?</script>',body,re.S)
assert svg and len(styles)>=5 and len(scripts)>=2,(bool(svg),len(styles),len(scripts))
out=head+'\n'+svg.group(0)+'\n'+'\n'.join(styles)+'\n<main class="band"><div class="wrap stage">\n<div class="pcol">\n'+app+'\n</div>\n</div></main>\n'+'\n'.join(scripts)+'\n'+src[be:]
open('mobile/app.html','w',encoding='utf-8').write(out)
open('mobile/appHtml.js','w',encoding='utf-8').write('// Otomatik üretilir: web önizlemesinden (app modu).\nexport default '+json.dumps(out,ensure_ascii=False)+';\n')
print(len(src),'->',len(out))
