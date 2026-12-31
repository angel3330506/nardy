# .preview/blender-<имя>.png → boards/<имя>.webp и миниатюра:  python3 tools/save_board.py <имя>…
import os, sys
from PIL import Image
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for n in sys.argv[1:]:
    im = Image.open(os.path.join(R, '.preview', f'blender-{n}.png')).convert('RGBA')
    im.save(os.path.join(R, 'boards', n + '.webp'), 'WEBP', quality=88, method=6)
    im.resize((550, 350), Image.LANCZOS).save(os.path.join(R, 'boards', n + '-thumb.webp'), 'WEBP', quality=82)
    print('saved', n, os.path.getsize(os.path.join(R, 'boards', n + '.webp')) // 1024, 'KB')
    if n == 'goldrev':                                        # свечение медальонов вырезается из самой доски: круг R=142 вокруг центра поля
        import numpy as np
        for k, cx in zip('lr', (310, 790)):
            m = np.asarray(im.crop(((cx - 142) * 2, 208 * 2, (cx + 142) * 2, 492 * 2)).convert('RGB'))
            yy, xx = np.mgrid[0:568, 0:568] - 283.5
            a = (np.clip((283 - np.hypot(xx, yy)) / 16, 0, 1) * 255).astype(np.uint8)
            Image.fromarray(np.dstack([m, a]), 'RGBA').save(os.path.join(R, 'boards', f'goldrev-med-{k}.webp'), 'WEBP', quality=88, method=6)
