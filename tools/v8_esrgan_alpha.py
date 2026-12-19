"""Re-upscale the textures that have an alpha channel with the colour and the alpha done apart: Real-ESRGAN given RGBA
blackens the colour wherever alpha is 0, which a texture whose alpha is a mask (normal maps' height, snow blends) shows.
  python -I tools/v8_esrgan_alpha.py ESRGAN_EXE SRC_PNG_DIR OUT_4X_DIR WORK_DIR
Each RGBA image of SRC whose alpha is not all 255: its RGB and its alpha (as grey) upscaled 4x each, then joined into OUT."""
import os
import subprocess
import sys
from PIL import Image


def run(exe, src, dst):
    subprocess.run([exe, '-i', src, '-o', dst, '-n', 'realesrgan-x4plus', '-t', '128', '-j', '1:1:1'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    exe, src, out, work = sys.argv[1:5]
    os.makedirs(work, exist_ok=True)
    done = fail = 0
    for f in sorted(os.listdir(src)):
        im = Image.open(os.path.join(src, f))
        if im.mode != 'RGBA' or im.getchannel('A').getextrema()[0] == 255:
            continue
        rgb, alp = os.path.join(work, 'c_' + f), os.path.join(work, 'a_' + f)
        im.convert('RGB').save(rgb)
        im.getchannel('A').convert('RGB').save(alp)
        try:
            run(exe, rgb, rgb + '.4x.png')
            run(exe, alp, alp + '.4x.png')
            c = Image.open(rgb + '.4x.png').convert('RGB')
            a = Image.open(alp + '.4x.png').convert('L').resize(c.size)
            c.putalpha(a)
            c.save(os.path.join(out, f))
            done += 1
        except Exception as e:
            print('falhou', f, e)
            fail += 1
    print('ok', done, 'falhas', fail)


if __name__ == '__main__':
    main()
