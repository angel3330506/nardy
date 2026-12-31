# Игра для приложений (iPhone и Android): папка www, в которой есть всё, — сайт для запуска не нужен.
# Запуск из корня репозитория: python3 tools/app/build.py <папка_www> [папка_обновления]
# Со вторым аргументом кладёт туда nardy-<сборка>.zip и latest.json — то, что приложения докачивают сами (app-update.yml).
import hashlib, json, os, re, shutil, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from vendor import vendor
OUT = os.path.abspath(sys.argv[1])
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
for d in ('boards', 'sounds', 'icons'): shutil.copytree(os.path.join(ROOT, d), os.path.join(OUT, d))
shutil.copy(os.path.join(ROOT, 'privacy.html'), OUT)
html = vendor(open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(), OUT)
html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<script>window.APP_BUILD=true;</script>', 1)
assert 'APP_BUILD=true' in html
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(html)
build = re.search(r"const APP_VERSION='(\d+)'", html).group(1)
print('www', build)
if len(sys.argv) > 2:
    UPD = os.path.abspath(sys.argv[2]); os.makedirs(UPD, exist_ok=True)
    zp = os.path.join(UPD, f'nardy-{build}.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(OUT):
            for f in fs: p = os.path.join(dp, f); z.write(p, os.path.relpath(p, OUT))
    sha = hashlib.sha256(open(zp, 'rb').read()).hexdigest()
    json.dump({'build': int(build), 'checksum': sha}, open(os.path.join(UPD, 'latest.json'), 'w'))
    print(zp, round(os.path.getsize(zp) / 1e6, 1), 'MB', sha)
