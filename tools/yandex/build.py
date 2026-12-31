# Сборка для Яндекс Игр: архив nardy-yandex.zip (index.html в корне).
#  - подключает SDK (/sdk.js) и включает режим YA в игре (нет игры по ссылке, установки, ссылок наружу, пачки сигарет,
#    полноэкранного режима и service worker; Game Ready после заставки; разметка геймплея; пауза звука)
#  - всё внешнее кладёт внутрь архива: шрифты Google, модули Firebase, html2canvas
# Запуск из корня репозитория: python3 tools/yandex/build.py [папка_вывода]
import os, sys, shutil, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'dist', 'yandex'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from vendor import vendor

shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
for d in ('boards', 'sounds'): shutil.copytree(os.path.join(ROOT, d), os.path.join(OUT, d))
os.makedirs(os.path.join(OUT, 'icons')); shutil.copy(os.path.join(ROOT, 'icons', 'icon-192.png'), os.path.join(OUT, 'icons'))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
html = vendor(html, OUT)
# SDK Яндекса и режим YA — первым делом в <head>
html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<script src="/sdk.js"></script>\n<script>window.YA_BUILD=true;</script>', 1)
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(html)

zp = os.path.join(os.path.dirname(OUT), 'nardy-yandex.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for dp, _, fs in os.walk(OUT):
        for f in fs: p = os.path.join(dp, f); z.write(p, os.path.relpath(p, OUT))
print('ok', zp, round(os.path.getsize(zp) / 1e6, 1), 'MB')
