# Web önizlemesinden (nar/index.html) uygulama HTML'ini üretir: python3 ci/gen_app_html.py <kaynak.html>
import sys,json,re
src=open(sys.argv[1],encoding='utf-8').read()
old=open('mobile/app.html',encoding='utf-8').read()
i=old.index('<style id="appmode">');j=old.index('</head>',i)
block=old[i:j]
src=re.sub(r'<meta name="viewport"[^>]*>','<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">',src,1)
assert '<style id="appmode">' not in src
k=src.index('</head>');out=src[:k]+block+src[k:]
open('mobile/app.html','w',encoding='utf-8').write(out)
open('mobile/appHtml.js','w',encoding='utf-8').write('// Otomatik üretilir: web önizlemesinden (app modu).\nexport default '+json.dumps(out,ensure_ascii=False)+';\n')
print(len(out))
