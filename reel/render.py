"""Render frames -> MP4 segments in parallel, plus subtitle chunks / SRT.
usage: python3 render.py [--frames a:b] [--still t1,t2,...] [--jobs N]"""
import json, os, sys, math, subprocess, argparse, re
from multiprocessing import Pool
import numpy as np
import cairo
import engine as E
from engine import W, H, FPS, text, text_w, clamp, seg, GOLD, WHITE, FONT, rrect
import scenes as SC
STYLE = os.environ.get('STYLE', 'flat')
if STYLE == 'flat':
    import flat_scenes as FS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
TIM = json.load(open(os.path.join(HERE, 'timing.json'), encoding='utf-8'))
TOTAL = TIM['total']
NFRAMES = int(round(TOTAL * FPS))

# ------------------------------------------------------------------ subtitles
MAXL = 30   # characters per line (two lines max)

def wrap(words, size_limit=MAXL):
    lines, cur = [], ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > size_limit:
            lines.append(cur); cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        lines.append(cur)
    return lines

def chunk_sentence(txt):
    """split into chunks of at most 2 lines, preferring comma breaks"""
    parts = re.split(r'(?<=,)\s+', txt)
    chunks = []
    for p in parts:
        words = p.split()
        lines = wrap(words)
        if chunks and len(wrap(chunks[-1].split() + words)) <= 2 and len(chunks[-1]) < 24:
            chunks[-1] = chunks[-1] + ' ' + p
            continue
        while lines:
            chunks.append(' '.join(lines[:2]))
            lines = lines[2:]
    return chunks

def build_subs():
    subs = []
    for s in TIM['scenes']:
        for a, e, txt in s['cues']:
            a += s['start']; e += s['start']
            ch = chunk_sentence(txt)
            tot = sum(len(x) for x in ch)
            t = a
            for x in ch:
                d = (e - a) * len(x) / tot
                subs.append((t, t + d, x))
                t += d
    # close tiny gaps
    out = []
    for i, (a, e, x) in enumerate(subs):
        if i + 1 < len(subs) and subs[i + 1][0] - e < 0.3:
            e = subs[i + 1][0]
        out.append((round(a, 3), round(e, 3), x))
    return out

SUBS = build_subs()

def srt_time(t):
    ms = int(round(t * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'

def write_srt(path):
    with open(path, 'w', encoding='utf-8') as f:
        for i, (a, e, x) in enumerate(SUBS, 1):
            f.write(f'{i}\n{srt_time(a)} --> {srt_time(e)}\n' + '\n'.join(wrap(x.split())) + '\n\n')

def draw_subs(ctx, t):
    for a, e, x in SUBS:
        if a <= t < e:
            break
    else:
        return
    lines = wrap(x.split())
    size = 50
    y0 = 1440 - (len(lines) - 1) * 66
    ap = seg(t, a, a + 0.12)
    for li, line in enumerate(lines):
        y = y0 + li * 66
        words = line.split()
        widths = [text_w(ctx, w + ' ', size, 'Inter ExtraBold') for w in words]
        tw = sum(widths) - text_w(ctx, ' ', size, 'Inter ExtraBold')
        # backing bar
        ctx.save()
        rrect(ctx, W / 2 - tw / 2 - 22, y - 36, tw + 44, 72, 14)
        ctx.set_source_rgba(0.03, 0.03, 0.06, 0.78 * ap); ctx.fill(); ctx.restore()
        x = W / 2 - tw / 2
        for w, ww in zip(words, widths):
            col = GOLD if re.search(r'\d', w) else WHITE
            text(ctx, w, x, y, size, col, 'l', font='Inter ExtraBold', alpha=ap, stroke=0, shadow=False)
            x += ww

# ------------------------------------------------------------------ frame
_scene_objs = None
def scenes():
    global _scene_objs
    if _scene_objs is None:
        _scene_objs = [cls(info) for cls, info in zip(FS.SCENES if STYLE == 'flat' else SC.SCENES, TIM['scenes'])]
    return _scene_objs

GRAIN = None
def grain():
    global GRAIN
    if GRAIN is None:
        rng = np.random.default_rng(1)
        GRAIN = []
        for k in range(4):
            n = (rng.normal(0, 1, (H // 2, W // 2)) * 9 + 128).clip(0, 255).astype(np.uint8)
            a = np.zeros((H // 2, W // 2, 4), np.uint8)
            a[..., 0] = a[..., 1] = a[..., 2] = n
            a[..., 3] = 255
            s = cairo.ImageSurface.create_for_data(memoryview(a), cairo.FORMAT_ARGB32, W // 2, H // 2)
            GRAIN.append((s, a))
    return GRAIN

def render_frame(fi):
    t = fi / FPS
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_GOOD)
    sc = scenes()
    for s, info in zip(sc, TIM['scenes']):
        if info['start'] <= t < info['start'] + info['dur'] or s is sc[-1]:
            lt = t - info['start']
            break
    ctx.save()
    s.render(ctx, lt)
    ctx.restore()
    # film grain (overlay)
    if STYLE != 'flat':
        g, _ = grain()[fi % 4]
        ctx.save(); ctx.scale(2, 2); ctx.set_source_surface(g); ctx.set_operator(cairo.OPERATOR_OVERLAY)
        ctx.paint_with_alpha(0.25); ctx.restore()
    draw_subs(ctx, t)
    surf.flush()
    return surf

def render_range(args):
    a, b, path = args
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17',
                          '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for fi in range(a, b):
        s = render_frame(fi)
        p.stdin.write(bytes(s.get_data()))
    p.stdin.close(); p.wait()
    return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--still', default='')
    ap.add_argument('--frames', default='')
    ap.add_argument('--jobs', type=int, default=os.cpu_count())
    ap.add_argument('--out', default=os.path.join(OUT, 'video_noaudio.mp4'))
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if args.still:
        for x in args.still.split(','):
            fi = int(round(float(x) * FPS))
            render_frame(fi).write_to_png(os.path.join(OUT, f'still_{float(x):07.2f}.png'))
        return
    a, b = 0, NFRAMES
    if args.frames:
        a, b = map(int, args.frames.split(':'))
    n = args.jobs * 3
    bounds = [a + (b - a) * i // n for i in range(n + 1)]
    jobs = [(bounds[i], bounds[i + 1], os.path.join(OUT, f'seg_{i:03d}.mp4')) for i in range(n) if bounds[i + 1] > bounds[i]]
    with Pool(args.jobs) as pool:
        for i, pth in enumerate(pool.imap(render_range, jobs)):
            print('done', pth, flush=True)
    lst = os.path.join(OUT, 'segs.txt')
    open(lst, 'w').write(''.join(f"file '{j[2]}'\n" for j in jobs))
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', args.out])
    for j in jobs:
        os.remove(j[2])
    write_srt(os.path.join(OUT, 'subtitles_ms.srt'))
    print('wrote', args.out)

if __name__ == '__main__':
    main()
