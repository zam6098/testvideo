"""The seven scenes. Each scene: render(ctx, t_local) and events() -> [(t_local, kind, gain)]."""
import math, random
import numpy as np
import cairo
from PIL import Image, ImageDraw, ImageFont
from engine import *

FONT_PATH = '/usr/share/fonts/opentype/inter/Inter-Black.otf'
NAME_A, NAME_B = 'ARIF', 'DANIAL'      # fictional athletes (A: red/gold, B: white/blue)

# ======================================================================== rallies
DUR = {'serve': 1.15, 'clear': 1.35, 'lift': 1.2, 'drop': 0.95, 'net': 0.8, 'drive': 0.55, 'smash': 0.42}

def build_rally(end_t, winner, n, seed, final='smash'):
    rng = random.Random(seed)
    loser = 'B' if winner == 'A' else 'A'
    hitters = [winner if (n - 1 - i) % 2 == 0 else loser for i in range(n)]
    sgn = {'A': 1, 'B': -1}
    shots, prev = [], None
    for i, who in enumerate(hitters):
        s = sgn[who]
        last = i == n - 1
        if prev is None:
            zone, kind = 'serve', 'serve'
            p = (rng.uniform(-0.8, 0.8) * 0 + (-0.6 if who == 'A' else 0.6), 1.05, s * 2.6)
        else:
            if prev in ('clear', 'lift', 'serve'):
                p = (rng.uniform(-2.0, 2.0), rng.uniform(2.5, 2.8), s * rng.uniform(4.6, 5.7))
                kind = final if last else rng.choice(['clear', 'drop', 'smash', 'clear', 'drop'])
            elif prev in ('drop', 'net'):
                p = (rng.uniform(-1.8, 1.8), rng.uniform(0.8, 1.1), s * rng.uniform(2.0, 2.6))
                kind = 'net' if last else rng.choice(['lift', 'net', 'lift'])
            elif prev == 'smash':
                p = (rng.uniform(-2.0, 2.0), rng.uniform(0.8, 1.1), s * rng.uniform(3.6, 4.4))
                kind = 'drive' if last else rng.choice(['lift', 'drive', 'lift'])
            else:   # drive
                p = (rng.uniform(-2.0, 2.0), rng.uniform(1.3, 1.6), s * rng.uniform(3.2, 4.0))
                kind = 'smash' if last and final == 'smash' else rng.choice(['drive', 'lift', 'clear'])
            if last and final == 'smash' and prev in ('clear', 'lift', 'serve', 'drive'):
                kind = 'smash'
        shots.append([who, p, kind])
        prev = kind
    t = 0.0
    hits = []
    for who, p, kind in shots:
        hits.append([t, who, p, kind])
        t += DUR[kind]
    lw = -sgn[winner]   # lands in loser's half
    if shots[-1][2] == 'net':
        land = (rng.uniform(-1.5, 1.5), 0.0, lw * rng.uniform(0.6, 1.5))
    else:
        land = (rng.uniform(-2.2, 2.2), 0.0, lw * rng.uniform(3.4, 5.2))
    shift = end_t - t
    hits = [(h[0] + shift, h[1], tuple(h[2]), h[3]) for h in hits]
    return Rally(hits, end=(end_t, land))

def rally_events(r, t_off=0.0, crowd=True, slow=1.0):
    ev = []
    rng = random.Random(int(r.hits[0][0] * 1000))
    for ht, who, p, k in r.hits:
        ev.append((t_off + ht * slow, 'smash' if k == 'smash' else 'hit', 1.0 if k == 'smash' else 0.8))
        ev.append((t_off + (ht - rng.uniform(0.25, 0.45)) * slow, 'squeak', 0.5))
    if r.end:
        ev.append((t_off + r.end[0] * slow, 'land', 0.6))
        if crowd:
            ev.append((t_off + r.end[0] * slow + 0.05, 'cheer', 0.8))
    return ev

class Multi:
    """sequence of rallies; picks the active one"""
    def __init__(self, rallies):
        self.rallies = rallies
    def at(self, t):
        cur = self.rallies[0]
        for r in self.rallies:
            if t >= r.hits[0][0] - 1.2:
                cur = r
        return cur

class ScoreTrack:
    def __init__(self, seq):
        self.seq = seq    # [(t, a, b)]
    def at(self, t):
        cur, tc, prev = self.seq[0][1:], -99, self.seq[0][1:]
        for i, (ts, a, b) in enumerate(self.seq):
            if t >= ts:
                prev = cur if i else (a, b)
                cur, tc = (a, b), ts
        return cur, prev, t - tc

# ======================================================================== HUD widgets
def scorebug(ctx, x, y, sa, sb, t_since=99, prev=None, games=(0, 0), win=None, alpha=1.0, label_txt=None, scale=1.0):
    if alpha <= 0:
        return
    ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale)
    w, rh = 560, 74
    panel(ctx, 0, 0, w, rh * 2 + 12, alpha, (0.06, 0.08, 0.2), BRAND, r=16)
    for i, (nm, kit, sc, g) in enumerate(((NAME_A, KIT_A, sa, games[0]), (NAME_B, KIT_B, sb, games[1]))):
        yy = 6 + i * (rh + 0)
        ctx.set_source_rgba(*kit.shirt, alpha); rrect(ctx, 14, yy + 14, 12, rh - 28, 4); ctx.fill()
        text(ctx, nm, 44, yy + rh / 2, 40, WHITE, 'l', alpha=alpha, shadow=False)
        text(ctx, str(g), 372, yy + rh / 2, 36, (0.7, 0.75, 0.9), 'c', alpha=alpha, shadow=False)
        changed = prev is not None and ((i == 0 and prev[0] != sa) or (i == 1 and prev[1] != sb))
        pulse = (1 - seg(t_since, 0, 0.6)) if changed else 0
        boxcol = GREEN if win == i else BRAND
        ctx.save(); rrect(ctx, 410, yy + 6, 136, rh - 8, 10)
        ctx.set_source_rgba(*vlerp(boxcol, GOLD, pulse), alpha); ctx.fill(); ctx.restore()
        sc_s = 1 + 0.25 * pulse
        text(ctx, str(sc), 478, yy + rh / 2 + 1, 52, WHITE, 'c', alpha=alpha, scale=sc_s, shadow=False)
    if label_txt:
        text(ctx, label_txt, w / 2, -26, 30, GOLD, 'c', alpha=alpha)
    ctx.restore()

def bigscore(ctx, cx, cy, sa, sb, t_since=99, prev=None, win=None, alpha=1.0, size=230, warn=None, scale=1.0):
    if alpha <= 0:
        return
    ctx.save(); ctx.translate(cx, cy); ctx.scale(scale, scale)
    w, h = 900, size * 1.5
    col = (0.03, 0.25, 0.12) if win is not None else (0.05, 0.07, 0.2)
    panel(ctx, -w / 2, -h / 2, w, h, alpha, col, GREEN if win is not None else GOLD, r=36)
    if win is not None:
        ctx.save(); ctx.set_operator(cairo.OPERATOR_ADD)
        rg = cairo.RadialGradient(0, 0, 0, 0, 0, w * 0.7)
        rg.add_color_stop_rgba(0, *GREEN, 0.35 * alpha); rg.add_color_stop_rgba(1, *GREEN, 0)
        ctx.set_source(rg); ctx.paint(); ctx.restore()
    for i, (sc, xx) in enumerate(((sa, -230), (sb, 230))):
        changed = prev is not None and prev[i] != (sa, sb)[i]
        pulse = (1 - seg(t_since, 0, 0.7)) if changed else 0
        c = GREEN if win == i else WHITE
        if warn is not None and warn == i:
            c = GOLD
        text(ctx, str(sc), xx, 6, size, vlerp(c, GOLD, pulse), alpha=alpha, scale=1 + 0.3 * pulse, glow=0.6 + pulse)
        nm = NAME_A if i == 0 else NAME_B
        kit = KIT_A if i == 0 else KIT_B
        ctx.set_source_rgba(*kit.shirt, alpha); rrect(ctx, xx - 70, h / 2 - 34, 140, 10, 5); ctx.fill()
        text(ctx, nm, xx, -h / 2 + 30, 32, (0.8, 0.85, 1), alpha=alpha, shadow=False)
    text(ctx, '–', 0, 0, size * 0.6, (0.7, 0.75, 0.9), alpha=alpha)
    ctx.restore()

def progress_track(ctx, x, y, w, val, total, prog, col, label_left, alpha=1.0, mark=None):
    h = 54
    ctx.save()
    rrect(ctx, x, y, w, h, h / 2); ctx.set_source_rgba(1, 1, 1, 0.12 * alpha); ctx.fill()
    fw = w * val / total * ease_out(prog)
    if fw > 1:
        rrect(ctx, x, y, max(h, fw), h, h / 2)
        g = cairo.LinearGradient(x, y, x + w, y)
        g.add_color_stop_rgba(0, *col, alpha); g.add_color_stop_rgba(1, *vlerp(col, WHITE, 0.4), alpha)
        ctx.set_source(g); ctx.fill()
    for k in range(1, total):
        xx = x + w * k / total
        ctx.set_source_rgba(0, 0, 0.1, 0.35 * alpha); ctx.rectangle(xx - 1, y + 8, 2, h - 16); ctx.fill()
    text(ctx, label_left, x, y - 34, 34, WHITE, 'l', alpha=alpha)
    text(ctx, str(total), x + w + 16, y + h / 2, 44, GOLD, 'l', alpha=alpha)
    ctx.restore()

# ======================================================================== particles for 21 -> 15
_pts_cache = {}
def glyph_points(s, n=1600, size=520):
    key = (s, n)
    if key in _pts_cache:
        return _pts_cache[key]
    f = ImageFont.truetype(FONT_PATH, size)
    im = Image.new('L', (size * 2, int(size * 1.3)), 0)
    d = ImageDraw.Draw(im)
    bb = d.textbbox((0, 0), s, font=f)
    d.text(((im.width - (bb[2] - bb[0])) / 2 - bb[0], (im.height - (bb[3] - bb[1])) / 2 - bb[1]), s, font=f, fill=255)
    a = np.array(im)
    ys, xs = np.nonzero(a > 128)
    rng = np.random.default_rng(len(s) * 31 + ord(s[0]))
    idx = rng.choice(len(xs), n, replace=len(xs) < n)
    P = np.stack([xs[idx] - im.width / 2, ys[idx] - im.height / 2], 1).astype(float)
    P = P[np.lexsort((P[:, 1], P[:, 0]))]
    _pts_cache[key] = P
    return P

def morph_digits(ctx, a, b, cx, cy, prog, scale=1.0, col_a=WHITE, col_b=GOLD, alpha=1.0, t=0.0):
    A, B = glyph_points(a), glyph_points(b)
    rng = np.random.default_rng(3)
    burst = rng.normal(0, 1, A.shape) * 260
    p = ease(prog)
    explode = math.sin(math.pi * clamp(prog)) ** 1.2
    P = A * (1 - p) + B * p + burst * explode
    col = vlerp(col_a, col_b, p)
    ctx.save(); ctx.translate(cx, cy); ctx.scale(scale, scale)
    ctx.set_operator(cairo.OPERATOR_ADD)
    sz = 7 + 5 * explode
    for x, y in P:
        ctx.rectangle(x - sz / 2, y - sz / 2, sz, sz)
    ctx.set_source_rgba(*col, 0.85 * alpha); ctx.fill()
    for x, y in P[::3]:
        ctx.arc(x, y, sz * 1.6, 0, 6.283); ctx.new_sub_path()
    ctx.set_source_rgba(*col, 0.12 * alpha); ctx.fill()
    ctx.restore()

def led_board(ctx, cx, cy, w, h, alpha=1.0):
    ctx.save()
    panel(ctx, cx - w / 2, cy - h / 2, w, h, alpha, (0.02, 0.03, 0.08), ELEC, r=20)
    ctx.set_source_rgba(1, 1, 1, 0.03 * alpha)
    for yy in range(int(cy - h / 2) + 8, int(cy + h / 2) - 8, 8):
        ctx.rectangle(cx - w / 2 + 10, yy, w - 20, 1)
    ctx.fill(); ctx.restore()

# ======================================================================== subtitle-free labels helpers
def headline(ctx, lines, t, t0, y=420, size=92, cols=None, out=None, stagger=0.12):
    for i, s in enumerate(lines):
        a, sc = pop(t, t0 + i * stagger, out=out)
        c = cols[i] if cols else WHITE
        text(ctx, s, W / 2, y + i * size * 1.15, size, c, alpha=a, scale=sc, stroke=6, stroke_col=(0.02, 0.04, 0.15), glow=0.4)

def chip(ctx, s, cx, cy, t, t0, col=GOLD, size=40, out=None, textcol=(0.04, 0.06, 0.18)):
    a, sc = pop(t, t0, out=out)
    if a <= 0:
        return
    w = text_w(ctx, s, size) + 50
    h = size * 1.6
    ctx.save(); ctx.translate(cx, cy); ctx.scale(sc, sc)
    rrect(ctx, -w / 2, -h / 2, w, h, h / 2); ctx.set_source_rgba(*col, a); ctx.fill()
    text(ctx, s, 0, 0, size, textcol, alpha=a, shadow=False)
    ctx.restore()

class Scene:
    def __init__(self, info):
        self.dur = info['dur']
        self.cues = info['cues']
        self.ev = []
    def c(self, i):
        return self.cues[i][0]
    def ce(self, i):
        return self.cues[i][1]
    def events(self):
        return self.ev

# shared camera for the signature smash shot (opening + loop ending)
HOOK_CAM = dict(pos=(1.3, 1.35, 8.2), target=(-0.3, 2.0, -4.6), fov=24)

def hook_rally():
    # B jump-smashes from the far court straight down the line towards the near camera
    hits = [(0.0, 'A', (-1.9, 2.6, 4.6), 'clear'), (1.35, 'B', (-0.4, 2.75, -4.9), 'smash')]
    return Rally(hits, end=(1.35 + 0.62, (1.2, 1.4, 7.75)), homeA=(-1.9, 4.2), homeB=(-0.2, -4.6))

# ======================================================================== SCENE 1 — hook
class S1(Scene):
    def __init__(self, info):
        super().__init__(info)
        self.r = hook_rally()
        self.slow = 0.4                    # slow motion factor (rally time per real second)
        self.T0 = 0.95                     # rally time at t=0 (B already rising for the smash)
        self.impact = (1.97 - self.T0) / self.slow   # shuttle reaches camera
        c1, c2 = self.c(1), self.c(2)
        self.ev = [(0.0, 'boom', 0.6), (0.0, 'cheer', 0.7), ((1.35 - self.T0) / self.slow, 'smash', 1.2),
                   (self.impact - 0.5, 'whoosh', 1.0), (self.impact, 'boom', 1.0),
                   (self.impact + 0.6, 'shimmer', 0.9), (self.impact + 1.6, 'boom', 0.7),
                   (c1, 'whoosh', 0.7), (c1 + 0.4, 'click', 0.8), (c1 + 3.4, 'whoosh', 0.6),
                   (c2 - 0.3, 'riser', 0.8), (c2 + 1.6, 'whoosh', 0.9), (self.dur - 0.25, 'boom', 0.8)]

    def render(self, ctx, t):
        c1, c2 = self.c(1), self.c(2)
        imp = self.impact
        if t < imp:
            rt = self.T0 + t * self.slow
            k = cam_path([(0, HOOK_CAM), (imp, dict(HOOK_CAM, fov=44))], t)
            cam = make_cam(k)
            rally_scene(ctx, cam, self.r, rt, excitement=1.0, shuttle_size=2.4)
            vignette(ctx, 0.65)
            light_streaks(ctx, t, 0.3 * seg(t, 0.4, imp))
            a, sc = pop(t, 0.25)
            text(ctx, 'BADMINTON', W / 2, 330, 96, WHITE, alpha=a, scale=sc, stroke=6, stroke_col=(0.02, .04, .15))
            text(ctx, 'BAKAL BERUBAH!', W / 2, 440, 96, GOLD, alpha=a, scale=sc, stroke=6, stroke_col=(0.02, .04, .15), glow=0.6)
            flash(ctx, seg(t, imp - 0.12, imp) * 0.9)
            return
        # ---- after impact: arena from below, giant board 21 -> 15
        u = t - imp
        if t < c1:
            k = cam_path([(0, dict(pos=(0, 1.0, 11), target=(0, 6.0, -6), fov=60)),
                          (c1 - imp, dict(pos=(1.5, 1.5, 9.5), target=(0, 5.5, -6), fov=56))], u)
            cam = make_cam(k, shake=(math.sin(u * 50) * 14 * (1 - seg(u, 0, 0.4)), 0))
            draw_arena(ctx, cam, t, 0.9)
            dim(ctx, 0.35)
            led_board(ctx, W / 2, 900, 900, 640)
            mp = seg(u, 0.7, 1.9)
            morph_digits(ctx, '21', '15', W / 2, 900, mp, 0.95)
            text(ctx, 'MATA SET', W / 2, 640, 40, (0.7, 0.8, 1), alpha=1)
            a = seg(u, 1.9, 2.3)
            text(ctx, '15 MATA', W / 2, 1265, 70, GOLD, alpha=a, glow=0.5, scale=0.8 + 0.2 * ease_out_back(seg(u, 1.9, 2.3)))
            text(ctx, 'BADMINTON BAKAL BERUBAH!', W / 2, 320, 64, WHITE, stroke=5, stroke_col=(0.02, .04, .15))
            flash(ctx, (1 - seg(u, 0, 0.35)) * 0.8)
            flash(ctx, (1 - seg(u, 1.85, 2.2)) * 0.35 * (u > 1.85), ELEC)
            vignette(ctx, 0.5)
            light_streaks(ctx, t, 0.5 * (1 - seg(u, 0, 0.6)), seed=3)
            return
        # ---- date reveal with arena orbit
        u = t - c1
        ang = 0.6 + u * 0.12
        if t < c2:
            k = dict(pos=(math.sin(ang) * 15, 8.5 - u * 0.2, math.cos(ang) * 15), target=(0, 0.5, 0), fov=50)
            cam = make_cam(k)
            r = Multi([build_rally(c1 + 2.5 + 2.4 * i, 'AB'[i % 2], 4, 11 + i) for i in range(3)])
            rally_scene(ctx, cam, r.at(t), t, excitement=0.6, shuttle_size=2.6)
            dim(ctx, 0.25)
            vignette(ctx, 0.6)
            # calendar card
            a, sc = pop(t, c1 + 0.15)
            ctx.save(); ctx.translate(W / 2, 760); ctx.scale(sc, sc)
            panel(ctx, -300, -230, 600, 460, a, BRAND, GOLD, r=40)
            ctx.set_source_rgba(*RED, a); rrect(ctx, -300, -230, 600, 110, 40); ctx.fill()
            ctx.set_source_rgba(*RED, a); ctx.rectangle(-300, -160, 600, 40); ctx.fill()
            text(ctx, 'JANUARI', 0, -172, 58, WHITE, alpha=a, shadow=False)
            text(ctx, '4', 0, 30, 230, WHITE, alpha=a, glow=0.3)
            text(ctx, '2027', 0, 170, 64, GOLD, alpha=a)
            ctx.restore()
            for i, s in enumerate(('BERKUAT KUASA', '4 JANUARI 2027')):
                aa, ss = pop(t, c1 + 0.9 + i * 0.25)
                text(ctx, s, W / 2, 1100 + i * 92, 74 if i else 52, GOLD if i else WHITE, alpha=aa, scale=ss,
                     stroke=5, stroke_col=(0.02, .04, .15), glow=0.4 * i)
            # sub-beat: "PERUBAHAN TERBESAR"
            chip(ctx, 'PERUBAHAN BESAR', W / 2, 360, t, c1 + 3.4, GOLD, 44)
            return
        # ---- "Jom kita fahami": rush into the court
        u = t - c2
        k = cam_path([(0, dict(pos=(0, 14, 13), target=(0, 0, -1), fov=48)),
                      (self.dur - c2, dict(pos=(0, 4.5, 3.5), target=(0, 0, -3), fov=70, roll=0.25))], u)
        cam = make_cam(k)
        draw_arena(ctx, cam, t, 0.8)
        draw_net(ctx, cam)
        vignette(ctx, 0.55)
        light_streaks(ctx, t, seg(u, 1.0, self.dur - c2), seed=5, n=16)
        headline(ctx, ['APA YANG', 'BERUBAH?'], t, c2 + 0.1, y=700, size=110, cols=[WHITE, GOLD])
        flash(ctx, seg(t, self.dur - 0.25, self.dur) * 0.9)

# ======================================================================== SCENE 2 — old vs new
class S2(Scene):
    def __init__(self, info):
        super().__init__(info)
        c = self.c
        self.rallyB = [build_rally(c(3) + 1.0 + i * 1.9, 'AB'[(i + 1) % 2], 3, 40 + i, final='smash') for i in range(3)]
        self.score3 = ScoreTrack([(0, 0, 0)] + [(r.end[0], *s) for r, s in zip(self.rallyB, ((0, 1), (1, 1), (2, 1)))])
        self.ev = [(0.0, 'whoosh', 0.8), (c(0) + 0.6, 'boom', 0.7), (c(0) + 4.2, 'stamp', 1.0), (c(0) + 6.6, 'stamp', 0.9),
                   (c(1), 'whoosh', 0.8), (c(1) + 1.2, 'click', 0.7), (c(1) + 3.2, 'click', 0.7),
                   (c(2), 'whoosh', 0.7), (c(2) + 0.6, 'shimmer', 0.8), (c(2) + 2.0, 'click', 0.7),
                   (c(3), 'whoosh', 0.6), (c(4), 'whoosh', 0.7), (c(4) + 0.6, 'ding', 0.9), (c(4) + 3.0, 'click', 0.8),
                   (c(5), 'whoosh', 0.8), (c(5) + 2.0, 'whoosh', 0.6), (c(5) + 4.6, 'click', 0.8)]
        for r in self.rallyB:
            self.ev += rally_events(r)

    def court_cam(self, t, cx):
        ang = 0.25 * math.sin(t * 0.3)
        return Cam((math.sin(ang) * 15, 10.5, math.cos(ang) * 15), (0, 0, 0.5), 44, shake=(cx - W / 2, 120))

    def render(self, ctx, t):
        c = self.c
        if t < c(1):
            # title: aerial orbit, "FORMAT BAHARU 3 x 15", approval stamp
            ang = -0.5 + t * 0.06
            cam = Cam((math.sin(ang) * 13, 16 - t * 0.25, math.cos(ang) * 13), (0, 0, 0), 46)
            draw_arena(ctx, cam, t, 0.5)
            draw_net(ctx, cam)
            dim(ctx, 0.45)
            vignette(ctx, 0.6)
            text(ctx, 'BWF PERKENAL', W / 2, 330, 64, (0.75, 0.82, 1), alpha=pop(t, c(0))[0], scale=pop(t, c(0))[1])
            text(ctx, 'FORMAT BAHARU', W / 2, 420, 84, WHITE, alpha=pop(t, c(0) + 0.15)[0], scale=pop(t, c(0) + 0.15)[1], stroke=5, stroke_col=(0.02, .04, .15))
            a, sc = pop(t, c(0) + 0.6, dur=0.5)
            text(ctx, '3 × 15', W / 2, 700, 300, GOLD, alpha=a, scale=sc, glow=1.0, stroke=8, stroke_col=(0.1, 0.06, 0))
            chip(ctx, 'TERBAIK 3 SET  •  15 MATA', W / 2, 920, t, c(0) + 1.6, ELEC, 42, textcol=WHITE)
            # approval stamp
            for i, (s1, s2, tt, col) in enumerate((('DILULUSKAN', '25 APRIL 2026', c(0) + 4.2, GREEN),
                                                   ('BERKUAT KUASA', '4 JANUARI 2027', c(0) + 6.6, GOLD))):
                a = seg(t, tt, tt + 0.15)
                if a > 0:
                    s = 1 + 1.2 * (1 - ease_out(seg(t, tt, tt + 0.22)))
                    ctx.save(); ctx.translate(W / 2, 1110 + i * 175); ctx.rotate(-0.05 + 0.1 * i); ctx.scale(s, s)
                    ctx.set_line_width(7); rrect(ctx, -330, -72, 660, 144, 18); ctx.set_source_rgba(*col, a); ctx.stroke()
                    rrect(ctx, -330, -72, 660, 144, 18); ctx.set_source_rgba(0.02, 0.05, 0.12, 0.7 * a); ctx.fill()
                    text(ctx, s1, 0, -28, 42, col, alpha=a, shadow=False)
                    text(ctx, s2, 0, 30, 56, WHITE, alpha=a, shadow=False)
                    ctx.restore()
            return
        if t < c(3):
            # split screen old vs new
            u = t - c(1)
            g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .02, .03, .1); g.add_color_stop_rgb(1, .05, .08, .22)
            ctx.set_source(g); ctx.paint()
            new_on = seg(t, c(2), c(2) + 0.5)
            for side, cx in ((0, W * 0.25), (1, W * 0.75)):
                ctx.save(); ctx.rectangle(side * W / 2, 0, W / 2, H); ctx.clip()
                cam = Cam((0.0, 25, 13.5 + 0.8 * math.sin(t * 0.4 + side)), (0, 0, 0.6), 50, shake=(cx - W / 2, 60))
                draw_arena(ctx, cam, t, 0.4, court_tint=1.0)
                draw_net(ctx, cam)
                if side == 1:
                    dim(ctx, 0.65 * (1 - new_on))
                else:
                    dim(ctx, 0.25 * new_on)
                ctx.restore()
            ctx.set_source_rgba(*GOLD, 1); ctx.rectangle(W / 2 - 3, 0, 6, H); ctx.fill()
            # headers
            label(ctx, 'LAMA', W * 0.25, 250, 52, t, c(1), WHITE, (0.3, 0.32, 0.4), WHITE)
            label(ctx, 'BAHARU', W * 0.75, 250, 52, t, c(2), (0.04, 0.06, 0.18), GOLD, WHITE)
            text(ctx, '3 × 21', W * 0.25, 370, 96, WHITE, alpha=pop(t, c(1) + 0.3)[0], scale=pop(t, c(1) + 0.3)[1], stroke=5, stroke_col=(0, 0, 0.1))
            text(ctx, '3 × 15', W * 0.75, 370, 96, GOLD, alpha=pop(t, c(2) + 0.2)[0], scale=pop(t, c(2) + 0.2)[1], stroke=5, stroke_col=(0, 0, 0.1), glow=0.6)
            # stat boxes
            for side, (win, rest) in enumerate((('21', '11'), ('15', '8'))):
                cx = W * (0.25 + 0.5 * side)
                t0 = c(1) + 1.2 if side == 0 else c(2) + 0.4
                for j, (lab, val, tj) in enumerate((('MENANG', win, t0), ('REHAT', rest, t0 + (2.0 if side == 0 else 1.6)))):
                    a, sc = pop(t, tj)
                    if a <= 0:
                        continue
                    ctx.save(); ctx.translate(cx, 900 + j * 235); ctx.scale(sc, sc)
                    panel(ctx, -215, -105, 430, 210, a, (0.05, 0.08, 0.22), GOLD if side else (0.6, 0.65, 0.8), r=26)
                    text(ctx, lab, 0, -60, 36, (0.75, 0.8, 0.95), alpha=a, shadow=False)
                    text(ctx, val, 0, 25, 120, GOLD if side else WHITE, alpha=a, glow=0.4 * side)
                    ctx.restore()
            # morph line in the middle
            if t > c(2) + 2.0:
                a, sc = pop(t, c(2) + 2.0)
                ctx.save(); ctx.translate(W / 2, 630); ctx.scale(sc, sc)
                panel(ctx, -420, -62, 840, 124, a, BRAND, GOLD, r=30)
                text(ctx, '21 MATA  →  15 MATA', 0, 2, 60, WHITE, alpha=a, shadow=False)
                ctx.restore()
            return
        if t < c(4):
            # 1 rally = 1 point
            u = t - c(3)
            k = dict(pos=(4.5 + u * 0.3, 6.0, 12.0), target=(0, 0.6, -0.5), fov=50)
            cam = make_cam(k)
            m = Multi(self.rallyB)
            rally_scene(ctx, cam, m.at(t), t, excitement=0.7, shuttle_size=2.6)
            vignette(ctx, 0.55)
            (sa, sb), prev, since = self.score3.at(t)
            scorebug(ctx, 260, 170, sa, sb, since, prev)
            headline(ctx, ['1 RALI = 1 MATA'], t, c(3) + 0.1, y=470, size=96, cols=[GOLD])
            return
        if t < c(5):
            # win 2 games + interval 11 -> 8, 60s
            u = t - c(4)
            cam = Cam((math.sin(u * 0.1) * 3, 13, 12), (0, 0, 0), 50)
            draw_arena(ctx, cam, t, 0.4); draw_net(ctx, cam)
            dim(ctx, 0.6); vignette(ctx, 0.6)
            headline(ctx, ['MENANG 2 SET'], t, c(4) + 0.1, y=330, size=100, cols=[WHITE])
            for i in range(3):
                cx = W / 2 + (i - 1) * 240
                a, sc = pop(t, c(4) + 0.4 + i * 0.15)
                ctx.save(); ctx.translate(cx, 560); ctx.scale(sc, sc)
                panel(ctx, -100, -100, 200, 200, a, (0.06, 0.1, 0.25), GREEN if i < 2 else (0.5, 0.55, 0.7), r=30)
                text(ctx, f'SET {i + 1}', 0, -60, 30, (0.8, 0.85, 1), alpha=a, shadow=False)
                ctx.restore()
                if i < 2:
                    checkmark(ctx, cx, 580, 58, seg(t, c(4) + 0.6 + i * 0.25, c(4) + 1.2 + i * 0.25), alpha=a)
                else:
                    text(ctx, '?', cx, 585, 90, (0.6, 0.65, 0.8), alpha=a * 0.7)
            text(ctx, 'masih perlu', W / 2, 720, 40, (0.75, 0.8, 0.95), 'c', FONT_B, alpha=pop(t, c(4) + 1.0)[0])
            # interval card
            t1 = c(4) + 2.6
            a, sc = pop(t, t1)
            if a > 0:
                ctx.save(); ctx.translate(W / 2, 960); ctx.scale(sc, sc)
                panel(ctx, -440, -200, 880, 400, a, BRAND, GOLD, r=34)
                text(ctx, 'REHAT SET', 0, -140, 44, (0.8, 0.85, 1), alpha=a, shadow=False)
                p = seg(t, t1 + 0.6, t1 + 1.6)
                text(ctx, '11', -170, -10, 150, WHITE, alpha=a * (1 - 0.6 * p))
                if p > 0:
                    ctx.set_source_rgba(*RED, a * p); ctx.set_line_width(12)
                    ctx.move_to(-250, -10); ctx.line_to(lerp(-250, -90, p), -10); ctx.stroke()
                text(ctx, '→', 0, -10, 110, GOLD, alpha=a)
                text(ctx, '8', 170, -10, 170, GOLD, alpha=a * p, scale=0.6 + 0.4 * ease_out_back(p), glow=0.8)
                text(ctx, 'MATA', 0, 105, 44, WHITE, alpha=a, shadow=False)
                ctx.restore()
            # 60 s ring
            t2 = c(4) + 4.0
            a, sc = pop(t, t2)
            if a > 0:
                ctx.save(); ctx.translate(W / 2, 1235); ctx.scale(sc, sc)
                ctx.set_source_rgba(0.05, 0.08, 0.2, 0.9 * a); ctx.arc(0, 0, 95, 0, 6.283); ctx.fill()
                ctx.set_line_width(14); ctx.set_source_rgba(1, 1, 1, 0.15 * a); ctx.arc(0, 0, 95, 0, 6.283); ctx.stroke()
                ctx.set_source_rgba(*ELEC, a); ctx.arc(0, 0, 95, -math.pi / 2, -math.pi / 2 + 6.283 * seg(t, t2, t2 + 1.8)); ctx.stroke()
                text(ctx, '60', 0, -8, 76, WHITE, alpha=a, shadow=False)
                text(ctx, 'SAAT', 0, 46, 28, ELEC, alpha=a, shadow=False)
                ctx.restore()
            return
        # deciding game: change ends at 8; 2-min interval unchanged
        u = t - c(5)
        cam = Cam((0, 17.5, 4.5 + u * 0.05), (0, 0, 0.2), 48)
        draw_arena(ctx, cam, t, 0.4); draw_net(ctx, cam)
        dim(ctx, 0.35); vignette(ctx, 0.5)
        headline(ctx, ['SET PENENTUAN'], t, c(5) + 0.1, y=300, size=84, cols=[GOLD])
        bigscore(ctx, W / 2, 470, 8, 5, 99, None, alpha=pop(t, c(5) + 0.4)[0], size=150, scale=0.62 * pop(t, c(5) + 0.4)[1])
        # players swap halves
        p = ease(seg(t, c(5) + 1.4, c(5) + 3.4))
        for who, kit, z0 in (('A', KIT_A, 3.6), ('B', KIT_B, -3.6)):
            z = lerp(z0, -z0, p)
            x = (1.6 if who == 'A' else -1.6) * math.sin(p * math.pi) + 0.3 * (1 if who == 'A' else -1)
            yaw = (math.pi if z > 0 else 0)
            J = athlete_joints((x, z), yaw, run=t * 9, run_amt=math.sin(p * math.pi) * 0.9)
            draw_athlete(ctx, cam, J, kit)
        aa = seg(t, c(5) + 1.2, c(5) + 1.5)
        if aa > 0:
            for sgn in (1, -1):
                pts = [cam.p((sgn * 2.2, 0.05, sgn * 4.2 * (1 - 2 * q)))[:2] for q in np.linspace(0, 1, 14)]
                pts = [(x + sgn * 60 * math.sin(math.pi * q), y) for (x, y), q in zip(pts, np.linspace(0, 1, 14))]
                arrow(ctx, pts, seg(t, c(5) + 1.3, c(5) + 3.0), GOLD if sgn > 0 else ELEC, 12, aa)
        chip(ctx, 'TUKAR GELANGGANG PADA 8', W / 2, 1040, t, c(5) + 1.6, GOLD, 44)
        a, sc = pop(t, c(5) + 4.4)
        if a > 0:
            ctx.save(); ctx.translate(W / 2, 1190); ctx.scale(sc, sc)
            panel(ctx, -400, -70, 800, 140, a, (0.05, 0.25, 0.14), GREEN, r=30)
            text(ctx, 'REHAT ANTARA SET: 2 MINIT', 0, -18, 42, WHITE, alpha=a, shadow=False)
            text(ctx, 'KEKAL', 0, 34, 34, GREEN, alpha=a, shadow=False)
            ctx.restore()

# ======================================================================== SCENE 3 — deuce simulation
class S3(Scene):
    def __init__(self, info):
        super().__init__(info)
        c = self.c
        self.freeze0, self.freeze1 = c(2) - 0.15, c(3) + 0.2
        # rally 1 ends at 14-14 just as "Kedudukan 14 sama" is said
        r0 = build_rally(c(1) + 0.15, 'B', 4, 301)
        # rally 2: starts before the freeze, A wins at c(4) -> 15-14 (freeze shifts its clock)
        fz = self.freeze1 - self.freeze0
        r1 = build_rally(c(4) + 0.1 - fz, 'A', 6, 302)
        r2 = build_rally(c(5) + 0.1 - fz, 'A', 4, 303)
        self.m1 = Multi([r0, r1, r2])
        self.score1 = ScoreTrack([(0, 14, 13), (c(1) + 0.15, 14, 14), (c(4) + 0.1, 15, 14), (c(5) + 0.1, 16, 14)])
        # second simulated game: 20-20 -> 21-20
        r3 = build_rally(c(8) + 2.2, 'A', 5, 304)
        self.m2 = Multi([r3])
        self.ev = [(c(0), 'whoosh', 0.6), (self.freeze0, 'freeze', 1.0), (self.freeze1, 'whoosh', 0.8),
                   (c(1) + 0.15, 'click', 0.9), (c(2), 'tick', 0.6), (c(2) + 0.5, 'tick', 0.6), (c(2) + 1.0, 'tick', 0.6),
                   (c(4) + 0.1, 'click', 0.9), (c(5) + 0.1, 'click', 1.0), (c(5) + 0.2, 'win', 1.0),
                   (c(6), 'whoosh', 0.9)]
        for k in range(6):
            self.ev.append((c(6) + 0.6 + k * 0.42, 'click', 0.6))
        self.ev += [(c(7) + 0.2, 'stamp', 0.9), (c(8) + 2.2, 'click', 1.0), (c(8) + 2.3, 'win', 1.0)]
        for r in (r0,):
            self.ev += rally_events(r)
        for r in (r1, r2):
            for (tt, k, g) in rally_events(r):
                self.ev.append((tt + (fz if tt > self.freeze0 else 0), k, g))
        self.ev += rally_events(r3)

    def render(self, ctx, t):
        c = self.c
        if t < c(6):
            fz = self.freeze1 - self.freeze0
            frozen = self.freeze0 <= t < self.freeze1
            rt = self.freeze0 if frozen else (t if t < self.freeze0 else t - fz)
            ang = 0.35 + 0.15 * math.sin(t * 0.25)
            k = dict(pos=(math.sin(ang) * 11.5, 5.2, math.cos(ang) * 11.5), target=(0, 0.9, -0.3), fov=52)
            if frozen:
                u = t - self.freeze0
                k = dict(pos=(math.sin(ang + u * 0.05) * 10.5, 5.0, math.cos(ang + u * 0.05) * 10.5), target=(0, 1.2, -0.3), fov=50)
            cam = make_cam(k)
            sp = rally_scene(ctx, cam, self.m1.at(rt), rt, excitement=0.9, shuttle_size=2.6)
            vignette(ctx, 0.55)
            (sa, sb), prev, since = self.score1.at(t)
            win = 0 if (sa, sb) == (16, 14) else None
            if frozen:
                u = t - self.freeze0
                ctx.save(); ctx.set_source_rgba(0.1, 0.2, 0.6, 0.35 * seg(u, 0, 0.2)); ctx.paint(); ctx.restore()
                # pulsing ring on frozen shuttle
                s = cam.p(sp)
                ctx.set_source_rgba(*GOLD, 0.9 * (1 - (u * 1.5 % 1))); ctx.set_line_width(6)
                ctx.arc(s[0], s[1], 30 + 60 * (u * 1.5 % 1), 0, 6.283); ctx.stroke()
                headline(ctx, ['14–14.', 'SIAPA MENANG?'], t, self.freeze0 + 0.05, y=330, size=100, cols=[GOLD, WHITE])
                chip(ctx, f'{NAME_A}?', W * 0.3, 1180, t, self.freeze0 + 0.3, KIT_A.shirt, 50, textcol=WHITE)
                chip(ctx, f'{NAME_B}?', W * 0.7, 1180, t, self.freeze0 + 0.45, KIT_B.shirt, 50)
                # timer bar
                ctx.set_source_rgba(*GOLD, 0.9); ctx.rectangle(140, 1075, (W - 280) * (1 - seg(u, 0, fz)), 10); ctx.fill()
                text(ctx, '❚❚ JEDA', W / 2, 1020, 34, WHITE, 'c', FONT_B, alpha=0.8 * (0.5 + 0.5 * math.sin(u * 8)))
            else:
                big_a = 1 - seg(t, c(0) - 0.2, c(0)) * 0 if True else 1
                warn = 0 if (sa, sb) == (15, 14) else None
                bigscore(ctx, W / 2, 520, sa, sb, since, prev, win=win, size=200, warn=warn,
                         scale=0.8 + 0.06 * (1 - seg(since, 0, 0.5)))
                if t >= self.freeze1:
                    chip(ctx, 'PERLU DAHULUI 2 MATA', W / 2, 330, t, self.freeze1 + 0.05, ELEC, 46, textcol=WHITE,
                         out=c(4) - 0.2)
                if c(4) <= t < c(5):
                    chip(ctx, '15–14  BELUM CUKUP', W / 2, 330, t, c(4) + 0.15, GOLD, 48, out=c(5) - 0.15)
                if t >= c(5):
                    headline(ctx, ['MENANG!'], t, c(5) + 0.15, y=320, size=130, cols=[GREEN])
                    chip(ctx, '16–14  •  BEZA 2 MATA', W / 2, 760, t, c(5) + 0.5, GREEN, 44)
            if c(5) + 0.1 <= t < c(5) + 1.6:
                confetti(ctx, t - c(5) - 0.1)
            scorebug(ctx, 260, 160 if False else 1500, sa, sb, since, prev, games=(1, 0), win=win, alpha=0)
            return
        # ---- second simulated game: deuce chain up to 20-20, cap 21
        if t < c(8):
            u = t - c(6)
            cam = Cam((math.sin(0.8 + u * 0.08) * 12, 9, math.cos(0.8 + u * 0.08) * 12), (0, 0, 0), 50)
            draw_arena(ctx, cam, t, 0.8); draw_net(ctx, cam)
            dim(ctx, 0.45); vignette(ctx, 0.6)
            headline(ctx, ['TIADA HAD?'], t, c(6) + 0.1, y=320, size=96, cols=[WHITE], out=c(7) - 0.2)
            n = min(5, int(seg(t, c(6) + 0.6, c(6) + 0.6 + 5 * 0.42) * 5.0001))
            sc = 15 + n
            bigscore(ctx, W / 2, 620, sc, sc, (t - c(6) - 0.6) % 0.42, (sc - 1, sc - 1), size=200, scale=0.85)
            # vertical meter 15..21
            x0 = W / 2 - 330
            for i, v in enumerate(range(15, 22)):
                xx = x0 + i * 110
                on = v <= sc
                cap = v == 21
                ctx.save(); rrect(ctx, xx - 45, 900, 90, 90, 18)
                ctx.set_source_rgba(*(GOLD if cap else (ELEC if on else (0.2, 0.25, 0.4))), 0.95 if on or cap else 0.6); ctx.fill(); ctx.restore()
                text(ctx, str(v), xx, 945, 44, (0.04, 0.06, 0.18) if on or cap else WHITE, shadow=False)
            if t >= c(7):
                a, s = pop(t, c(7) + 0.2)
                ctx.save(); ctx.translate(W / 2, 1170); ctx.scale(s, s)
                panel(ctx, -360, -80, 720, 160, a, (0.3, 0.2, 0.02), GOLD, r=30)
                text(ctx, 'MAKSIMUM 21 MATA', 0, 0, 60, GOLD, alpha=a, shadow=False)
                ctx.restore()
            return
        # 20-20 -> 21-20 decided by the next point
        u = t - c(8)
        k = dict(pos=(-5.5 + u * 0.15, 4.8, 10.5), target=(0, 1.0, -0.5), fov=54)
        cam = make_cam(k)
        rally_scene(ctx, cam, self.m2.at(t), t, excitement=1.0, shuttle_size=2.6)
        vignette(ctx, 0.55)
        done = t >= c(8) + 2.2
        sa = 21 if done else 20
        bigscore(ctx, W / 2, 520, sa, 20, t - c(8) - 2.2, (20, 20), win=0 if done else None, size=200, scale=0.8)
        if not done:
            chip(ctx, '20–20: MATA SETERUSNYA MENANG', W / 2, 330, t, c(8) + 0.1, GOLD, 40)
        else:
            headline(ctx, ['MENANG!'], t, c(8) + 2.3, y=320, size=130, cols=[GREEN])
            chip(ctx, 'MATA KE-21 MENENTUKAN', W / 2, 760, t, c(8) + 2.6, GREEN, 44)
            if t < c(8) + 3.8:
                confetti(ctx, t - c(8) - 2.2)

def confetti(ctx, u):
    rng = random.Random(9)
    for i in range(90):
        x0 = rng.uniform(0, W); vx = rng.uniform(-200, 200); vy = rng.uniform(-1500, -700)
        col = rng.choice([GOLD, GREEN, WHITE, ELEC])
        x = x0 + vx * u; y = 1500 + vy * u + 1400 * u * u
        a = 1 - seg(u, 1.0, 1.5)
        ctx.save(); ctx.translate(x, y); ctx.rotate(u * rng.uniform(-8, 8))
        ctx.set_source_rgba(*col, a); ctx.rectangle(-9, -5, 18, 10); ctx.fill(); ctx.restore()

# ======================================================================== SCENE 4 — impact on players
class S4(Scene):
    def __init__(self, info):
        super().__init__(info)
        c = self.c
        # quick points montage: A races to 8-3 between c(1)+0.3 and c(3)-0.4
        seq = [(1, 0), (2, 0), (2, 1), (3, 1), (4, 1), (4, 2), (5, 2), (6, 2), (6, 3), (7, 3), (8, 3)]
        t0, t1 = c(1) + 0.4, c(3) - 0.5
        self.pts = [(lerp(t0, t1, i / (len(seq) - 1)), a, b) for i, (a, b) in enumerate(seq)]
        self.score = ScoreTrack([(0, 0, 0)] + self.pts)
        self.rallies = []
        for i, (tt, a, b) in enumerate(self.pts):
            win = 'A' if (i == 0 or a > self.pts[i - 1][1]) else 'B'
            self.rallies.append(build_rally(tt, win, 2, 400 + i))
        self.m = Multi(self.rallies)
        self.ev = [(0.0, 'whoosh', 0.7), (0.2, 'heart', 0.8), (1.0, 'heart', 0.8), (1.8, 'heart', 0.8), (c(1), 'whoosh', 0.7)]
        for tt, a, b in self.pts:
            self.ev += [(tt, 'click', 0.7), (tt - 0.42, 'smash', 0.6), (tt, 'land', 0.5)]
        self.ev += [(c(3), 'whoosh', 0.7), (c(3) + 0.5, 'riser', 0.5), (c(4), 'whoosh', 0.7), (c(4) + 1.0, 'stamp', 0.9),
                    (c(5), 'whoosh', 0.8)]
        for k in range(10):
            self.ev.append((c(5) + 0.3 + k * 0.28, 'squeak', 0.55))
        self.ev += [(c(6), 'whoosh', 0.8), (c(6) + 0.9, 'net', 1.0), (c(6) + 1.1, 'buzz', 0.8), (c(6) + 1.2, 'groan', 0.8),
                    (c(6) + 3.4, 'whoosh', 0.7), (c(6) + 4.0, 'down', 0.8)]

    def render(self, ctx, t):
        c = self.c
        if t < c(1):
            # close-up concentration of DANIAL (slow starter): low camera, push-in
            u = t / c(1)
            k = dict(pos=(-4.6 + 0.6 * u, 1.5, -2.2 - 0.3 * u), target=(-0.2, 1.05, -4.5), fov=lerp(34, 26, u))
            cam = make_cam(k)
            draw_arena(ctx, cam, t, 0.3)
            J = athlete_joints((-0.2, -4.5), 0.0, crouch=0.5, run=t * 2, run_amt=0.0)
            draw_athlete(ctx, cam, J, KIT_B)
            # heartbeat red pulse
            hb = max(0, math.sin(t * 7.5)) ** 8
            ctx.set_source_rgba(0.6, 0.05, 0.1, 0.15 * hb); ctx.paint()
            vignette(ctx, 0.85)
            headline(ctx, ['APA KESANNYA', 'KEPADA PEMAIN?'], t, 0.2, y=330, size=82, cols=[WHITE, GOLD])
            return
        if t < c(3):
            # fast start by ARIF: rapid points 0-0 -> 8-3
            ang = 0.2 + 0.2 * math.sin(t * 0.5)
            k = dict(pos=(math.sin(ang) * 12.5, 7.5, math.cos(ang) * 12.5), target=(0, 0.5, -0.5), fov=50)
            cam = make_cam(k)
            rally_scene(ctx, cam, self.m.at(t), t, excitement=0.8, shuttle_size=2.6)
            vignette(ctx, 0.55)
            (sa, sb), prev, since = self.score.at(t)
            bigscore(ctx, W / 2, 470, sa, sb, since, prev, size=170, scale=0.78)
            chip(ctx, f'{NAME_B} LAMBAT BERMULA', W / 2, 270, t, c(1) + 0.2, (0.5, 0.55, 0.7), 38, textcol=WHITE, out=c(2) + 2.5)
            if t > c(2) + 2.6:
                # gap visualization bars
                a = seg(t, c(2) + 2.6, c(2) + 3.0)
                for i, (nm, v, kit) in enumerate(((NAME_A, sa, KIT_A), (NAME_B, sb, KIT_B))):
                    y = 1060 + i * 110
                    text(ctx, nm, 120, y, 40, WHITE, 'l', alpha=a)
                    ctx.set_source_rgba(*kit.shirt, a); rrect(ctx, 340, y - 32, 75 * v * ease_out(a), 64, 14); ctx.fill()
                    text(ctx, str(v), 340 + 75 * v + 50, y, 48, GOLD, alpha=a)
                if sa - sb >= 5:
                    chip(ctx, f'JURANG +{sa - sb}', W / 2, 1290, t, self.pts[-1][0] + 0.1, RED, 48, textcol=WHITE)
            return
        if t < c(5):
            # how many more points needed: 21 vs 15
            u = t - c(3)
            cam = Cam((math.sin(u * 0.05) * 2, 11, 13), (0, 0, 0), 48)
            draw_arena(ctx, cam, t, 0.3); draw_net(ctx, cam)
            dim(ctx, 0.65); vignette(ctx, 0.6)
            bigscore(ctx, W / 2, 330, 8, 3, 99, None, size=120, scale=0.6)
            progress_track(ctx, 110, 640, 800, 8, 21, seg(t, c(3) + 0.3, c(3) + 1.2), (0.55, 0.6, 0.75), 'FORMAT 21 MATA',
                           alpha=seg(t, c(3), c(3) + 0.3))
            a, s = pop(t, c(3) + 1.4)
            text(ctx, 'LAWAN PERLU 13 LAGI', W / 2, 790, 52, WHITE, alpha=a, scale=s)
            progress_track(ctx, 110, 1020, 800, 8, 15, seg(t, c(4) + 0.2, c(4) + 1.0), RED, 'FORMAT 15 MATA',
                           alpha=seg(t, c(4), c(4) + 0.3))
            a, s = pop(t, c(4) + 1.0)
            text(ctx, 'HANYA 7 LAGI!', W / 2, 1180, 84, RED, alpha=a, scale=s, glow=0.7, stroke=5, stroke_col=(0.1, 0, 0))
            return
        if t < c(6):
            # PERLU BERMULA PANTAS: explosive footwork with trails & tactical arrows (top-down)
            u = t - c(5)
            cam = Cam((0, 12, 6.5), (0, 0, 2.6), 50)
            draw_arena(ctx, cam, t, 0.6)
            draw_net(ctx, cam)
            corners = [(0.2, 4.0), (-2.0, 2.3), (0.2, 4.0), (2.0, 5.6), (0.2, 4.0), (-2.0, 5.6), (0.2, 4.0), (2.0, 2.3)]
            def pos_at(tt):
                q = clamp(tt / (len(corners) * 0.33)) * (len(corners) - 1)
                i = int(min(q, len(corners) - 2)); f = ease(q - i)
                return vlerp(corners[i], corners[i + 1], f)
            trail = [pos_at(u - k * 0.03) for k in range(14)]
            pts = [cam.p((x, 0.02, z))[:2] for x, z in trail]
            for i in range(len(pts) - 1):
                ctx.set_source_rgba(*GOLD, 0.6 * (1 - i / len(pts))); ctx.set_line_width(14 * (1 - i / len(pts)))
                ctx.move_to(*pts[i]); ctx.line_to(*pts[i + 1]); ctx.stroke()
            for j, cxz in enumerate(corners[1::2]):
                a = cam.p((0.2, 0.02, 4.0))[:2]; b = cam.p((cxz[0], 0.02, cxz[1]))[:2]
                arrow(ctx, [a, b], seg(u, 0.1 + j * 0.15, 0.5 + j * 0.15), ELEC, 7, 0.8, 22, dash=[18, 12])
            p = pos_at(u); p2 = pos_at(u + 0.03)
            sp = math.hypot(p2[0] - p[0], p2[1] - p[1]) / 0.03
            J = athlete_joints(p, math.pi, run=u * 14, run_amt=clamp(sp / 3), crouch=0.5, lunge=clamp(1 - sp / 2))
            draw_athlete(ctx, cam, J, KIT_A)
            vignette(ctx, 0.55)
            headline(ctx, ['PERLU', 'BERMULA PANTAS'], t, c(5) + 0.05, y=300, size=96, cols=[WHITE, GOLD])
            return
        # mistakes cost more / comeback harder
        u = t - c(6)
        split = 3.4
        if u < split:
            k = dict(pos=(6.5, 1.6, 2.0), target=(0, 1.1, 0), fov=44)
            cam = make_cam(k)
            draw_arena(ctx, cam, t, 0.5)
            r = Rally([(0.0, 'B', (-0.6, 1.0, -2.3), 'lift'), (0.5, 'A', (0.4, 1.0, 1.6), 'net')], end=(0.9, (0.1, 1.15, 0.02)))
            J = athlete_joints((0.7, 2.0), math.pi, crouch=0.8, lunge=0.7, swing=clamp(u - 0.3) * 1.6 + 0.2)
            objs = []
            draw_net(ctx, cam)
            sp, sv = r.shuttle(min(u, 0.9))
            if u > 0.9:
                sp = (0.1, max(0.03, 1.15 - (u - 0.9) * 2.5 * (u - 0.9) * 4), 0.06)
            draw_athlete(ctx, cam, J, KIT_A)
            draw_shuttle(ctx, cam, sp, sv if u < 0.9 else (0, -1, 0), size=2.0, glow=0.5)
            if u > 1.1:
                a = seg(u, 1.1, 1.3)
                s = cam.p((0.1, 1.1, 0))
                ctx.set_source_rgba(*RED, a); ctx.set_line_width(26); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                r0 = 110 * (0.6 + 0.4 * ease_out_back(seg(u, 1.1, 1.4)))
                ctx.move_to(s[0] - r0, s[1] - r0); ctx.line_to(s[0] + r0, s[1] + r0)
                ctx.move_to(s[0] + r0, s[1] - r0); ctx.line_to(s[0] - r0, s[1] + r0); ctx.stroke()
                ctx.set_source_rgba(*RED, 0.12 * a); ctx.paint()
            vignette(ctx, 0.6)
            headline(ctx, ['KESILAPAN', 'LEBIH MAHAL'], t, c(6) + 0.05, y=300, size=100, cols=[WHITE, RED])
            chip(ctx, 'SETIAP MATA = 1/15 SET', W / 2, 1250, t, c(6) + 1.5, GOLD, 40)
            return
        uu = u - split
        cam = Cam((math.sin(uu * 0.1) * 2, 12, 12), (0, 0, 0), 48)
        draw_arena(ctx, cam, t, 0.3); draw_net(ctx, cam)
        dim(ctx, 0.6); vignette(ctx, 0.6)
        headline(ctx, ['COMEBACK', 'LEBIH MENCABAR'], t, c(6) + split + 0.05, y=300, size=96, cols=[WHITE, GOLD])
        # chances to come back from 3-8 before the opponent reaches game point
        p = seg(uu, 0.3, 1.8)
        for row, (lab, n, col, sub) in enumerate((('FORMAT 21 MATA', 13, (0.6, 0.65, 0.8), 'lawan perlu 13 mata lagi'),
                                                  ('FORMAT 15 MATA', 7, RED, 'lawan perlu 7 mata lagi'))):
            y = 680 + row * 300
            a = seg(uu, 0.2 + row * 0.6, 0.5 + row * 0.6)
            text(ctx, lab, 110, y, 44, col, 'l', alpha=a)
            text(ctx, sub, 110, y + 56, 34, (0.8, 0.85, 1), 'l', FONT_B, alpha=a)
            for i in range(13):
                on = i < n and i < p * 13.5
                cx = 140 + i * 66; cy = y + 140
                ctx.set_source_rgba(*(col if on else (0.25, 0.28, 0.4)), (1 if on else 0.35) * a)
                ctx.arc(cx, cy, 24, 0, 6.283); ctx.fill()
        a, sc2 = pop(uu, 2.2)
        text(ctx, 'RUANG UNTUK BANGKIT LEBIH KECIL', W / 2, 1250, 44, GOLD, alpha=a, scale=sc2)

# ======================================================================== SCENE 5 — benefits infographic
def box3(ctx, cam, x0, x1, y0, y1, z0, z1, col, alpha=1.0):
    faces = [((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), 1.15),   # top
             ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), 1.0),    # front
             ((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0), 0.7)]    # right
    for *pts, sh in faces:
        poly3(ctx, cam, pts, (min(1, col[0] * sh), min(1, col[1] * sh), min(1, col[2] * sh), alpha))

def icon(ctx, kind, cx, cy, r, a, t):
    ctx.save(); ctx.translate(cx, cy)
    ctx.set_source_rgba(0.06, 0.1, 0.28, 0.95 * a); ctx.arc(0, 0, r, 0, 6.283); ctx.fill()
    ctx.set_source_rgba(*ELEC, a); ctx.set_line_width(5); ctx.arc(0, 0, r, 0, 6.283); ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, a); ctx.set_line_width(r * 0.09); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    s = r / 100
    if kind == 'stopwatch':
        ctx.arc(0, 8 * s, 52 * s, 0, 6.283); ctx.stroke()
        ctx.rectangle(-12 * s, -62 * s, 24 * s, 14 * s); ctx.fill()
        ang = t * 4
        ctx.move_to(0, 8 * s); ctx.line_to(math.sin(ang) * 40 * s, 8 * s - math.cos(ang) * 40 * s); ctx.stroke()
    elif kind == 'recovery':
        ctx.rectangle(-50 * s, -26 * s, 92 * s, 52 * s); ctx.stroke()
        ctx.rectangle(44 * s, -10 * s, 10 * s, 20 * s); ctx.fill()
        lvl = 0.3 + 0.6 * ((t * 0.6) % 1)
        ctx.set_source_rgba(*GREEN, a); ctx.rectangle(-42 * s, -18 * s, 76 * s * lvl, 36 * s); ctx.fill()
    elif kind == 'crowd':
        for i, (x, y, rr) in enumerate(((-38, 10, 18), (38, 10, 18), (0, -4, 22))):
            ctx.set_source_rgba(1, 1, 1, a)
            yy = y * s - abs(math.sin(t * 5 + i)) * 8 * s
            ctx.arc(x * s, yy - rr * s, rr * 0.65 * s, 0, 6.283); ctx.fill()
            ctx.arc(x * s, yy + rr * 1.3 * s, rr * 1.1 * s, math.pi, 2 * math.pi); ctx.fill()
    elif kind == 'tv':
        rrect(ctx, -56 * s, -38 * s, 112 * s, 74 * s, 10 * s); ctx.stroke()
        ctx.move_to(-20 * s, 52 * s); ctx.line_to(20 * s, 52 * s); ctx.stroke()
        ctx.set_source_rgba(*RED, a * (0.5 + 0.5 * math.sin(t * 6))); ctx.arc(36 * s, -22 * s, 8 * s, 0, 6.283); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, a); ctx.move_to(-12 * s, -16 * s); ctx.line_to(16 * s, 0); ctx.line_to(-12 * s, 16 * s); ctx.close_path(); ctx.fill()
    ctx.restore()

class S5(Scene):
    def __init__(self, info):
        super().__init__(info)
        c = self.c
        self.ev = [(0.0, 'whoosh', 0.7), (c(0) + 0.3, 'shimmer', 0.6)]
        for k in range(14):
            self.ev.append((c(1) + 1.6 + k * 0.17, 'tick', 0.45))
        self.ev += [(c(1) + 4.2, 'stamp', 0.8), (c(2), 'whoosh', 0.8), (c(2) + 0.4, 'shatter', 1.0), (c(2) + 1.4, 'stamp', 0.9),
                    (c(3), 'riser', 0.6), (c(3) + 1.0, 'boom', 0.9), (c(4), 'whoosh', 0.6), (c(4) + 0.3, 'pop', 0.7),
                    (c(5), 'whoosh', 0.8)]
        for i in range(4):
            self.ev.append((c(5) + 0.3 + i * 2.2, 'pop', 0.8))

    def render(self, ctx, t):
        c = self.c
        # brand gradient background with soft arena
        ang = 0.4 * math.sin(t * 0.15)
        bgcam = Cam((math.sin(ang) * 18, 6, math.cos(ang) * 18), (0, 2, 0), 55)
        draw_arena(ctx, bgcam, t, 0.3)
        ctx.set_source_rgba(*BRAND, 0.72); ctx.paint()
        vignette(ctx, 0.7)
        if t < c(4):
            headline(ctx, ['MATA MINIMUM', 'MENANG 2 SET TERUS'], t, c(0) + 0.1, y=270, size=66, cols=[GOLD, WHITE])
            # pseudo-3D (extruded) horizontal bars
            sway = 0.5 + 0.5 * math.sin(t * 0.6)
            dx, dy = 26 + 10 * sway, -22 - 6 * sway
            ppm = 17.5                       # pixels per point -> 42 points = 735 px
            x0 = 150
            def bar(y, val, segs, alpha=1.0):
                x = x0; rem = val
                for s_len, col in segs:
                    l = min(rem, s_len)
                    if l <= 0:
                        break
                    w = l * ppm - 3
                    ctx.set_source_rgba(*col, alpha); ctx.rectangle(x, y, w, 110); ctx.fill()
                    ctx.move_to(x, y); ctx.line_to(x + dx, y + dy); ctx.line_to(x + w + dx, y + dy); ctx.line_to(x + w, y); ctx.close_path()
                    ctx.set_source_rgba(*vlerp(col, WHITE, 0.35), alpha); ctx.fill()
                    x += l * ppm; rem -= l
                if val > 0.3:
                    xe = x0 + val * ppm - 3
                    ctx.move_to(xe, y); ctx.line_to(xe + dx, y + dy); ctx.line_to(xe + dx, y + 110 + dy); ctx.line_to(xe, y + 110); ctx.close_path()
                    ctx.set_source_rgba(*[c * 0.6 for c in segs[min(len(segs) - 1, int((val - 0.01) // segs[0][0]))][1]], alpha); ctx.fill()
                return x0 + val * ppm
            p_old = ease_out(seg(t, c(1) + 1.6, c(1) + 4.0))
            old = 42 * p_old
            a = seg(t, c(1), c(1) + 0.4)
            text(ctx, 'FORMAT LAMA  (21 + 21)', x0, 520, 40, (0.8, 0.85, 1), 'l', alpha=a)
            xe = bar(570, old, [(21, (0.55, 0.6, 0.78)), (21, (0.42, 0.47, 0.66))], a)
            text(ctx, str(int(round(old))), min(xe + 50, 960), 625, 84, WHITE, 'l' if xe + 50 < 860 else 'r', alpha=seg(t, c(1) + 1.6, c(1) + 1.9))
            if t >= c(2):
                q = ease(seg(t, c(2) + 0.2, c(2) + 1.3))
                val = lerp(42, 30, q)
                a = seg(t, c(2), c(2) + 0.3)
                text(ctx, 'FORMAT BAHARU  (15 + 15)', x0, 790, 40, GOLD, 'l', alpha=a)
                xe = bar(840, val, [(15, GOLD), (15, (0.95, 0.62, 0.1)), (12, (0.9, 0.3, 0.3))], a)
                if q > 0:
                    rng = random.Random(5)
                    u = seg(t, c(2) + 0.2, c(2) + 2.2) * 1.6
                    for i in range(70):
                        x = x0 + rng.uniform(30, 42) * ppm; y = 840 + rng.uniform(0, 110)
                        vx = rng.uniform(-50, 500); vy = rng.uniform(-900, -200)
                        ctx.set_source_rgba(0.95, 0.35, 0.3, 1 - seg(u, 0.6, 1.6))
                        ctx.rectangle(x + vx * u, y + vy * u + 1600 * u * u, 14, 14); ctx.fill()
                text(ctx, str(int(round(val))), xe + 50, 895, 100, GOLD, 'l', glow=0.7)
            if t >= c(3):
                a, s = pop(t, c(3) + 0.9, dur=0.45)
                v = 28.6 * ease_out(seg(t, c(3) + 0.9, c(3) + 2.0))
                ctx.save(); ctx.translate(W / 2, 1130); ctx.scale(s, s)
                panel(ctx, -450, -170, 900, 340, a, (0.05, 0.25, 0.14), GREEN, r=40)
                text(ctx, f'{v:.1f}%', 0, -65, 150, GREEN, alpha=a, glow=0.8, shadow=False)
                text(ctx, 'KURANG MATA KEMENANGAN', 0, 55, 46, WHITE, alpha=a, shadow=False)
                text(ctx, '(42 − 30) ÷ 42 = 28.6%', 0, 120, 34, (0.85, 0.9, 1), 'c', FONT_B, alpha=a * seg(t, c(3) + 2.4, c(3) + 2.8), shadow=False)
                ctx.restore()
            return
        if t < c(5):
            # disclaimer: minimum points, not match duration
            a, s = pop(t, c(4) + 0.1)
            ctx.save(); ctx.translate(W / 2, 760); ctx.scale(s, s)
            panel(ctx, -460, -330, 920, 660, a, (0.05, 0.08, 0.22), GOLD, r=40)
            text(ctx, 'INGAT!', 0, -240, 70, GOLD, alpha=a)
            text(ctx, '28.6% =', 0, -110, 80, WHITE, alpha=a)
            text(ctx, 'MATA MINIMUM', 0, 0, 74, GREEN, alpha=a)
            ctx.set_source_rgba(1, 1, 1, 0.25 * a); ctx.rectangle(-360, 80, 720, 3); ctx.fill()
            text(ctx, 'BUKAN', 0, 150, 50, (0.8, 0.85, 1), alpha=a)
            text(ctx, 'TEMPOH PERLAWANAN', 0, 230, 56, RED, alpha=a)
            ctx.restore()
            p = seg(t, c(4) + 1.8, c(4) + 2.4)
            if p > 0:
                ctx.set_source_rgba(*RED, a); ctx.set_line_width(10)
                ctx.move_to(W / 2 - 300, 990); ctx.line_to(W / 2 - 300 + 600 * p, 990); ctx.stroke()
            return
        # icons: aims of BWF (stated as aims, with question mark on fatigue)
        items = [('stopwatch', 'PERLAWANAN', 'LEBIH PANTAS', WHITE), ('recovery', 'KURANG', 'KELETIHAN?', GREEN),
                 ('crowd', 'LEBIH', 'MENDEBARKAN', GOLD), ('tv', 'TARIKAN', 'PENONTON', ELEC)]
        chip(ctx, 'SASARAN BWF', W / 2, 250, t, c(5) + 0.05, GOLD, 48)
        for i, (k, l1, l2, col) in enumerate(items):
            t0 = c(5) + 0.3 + i * 2.2
            a, s = pop(t, t0)
            if a <= 0:
                continue
            cx = W * (0.3 if i % 2 == 0 else 0.7)
            cy = 520 + (i // 2) * 470
            ctx.save(); ctx.translate(cx, cy); ctx.scale(s, s)
            icon(ctx, k, 0, 0, 130, a, t)
            text(ctx, l1, 0, 185, 40, (0.85, 0.9, 1), alpha=a)
            text(ctx, l2, 0, 238, 46, col, alpha=a)
            ctx.restore()
            # highlight current
            if t0 <= t < t0 + 2.2:
                ctx.set_source_rgba(*GOLD, 0.6 * (1 - seg(t, t0, t0 + 2.2))); ctx.set_line_width(6)
                ctx.arc(cx, cy, 150 + 30 * seg(t, t0, t0 + 1), 0, 6.283); ctx.stroke()

# ======================================================================== SCENE 6 — who benefits
class S6(Scene):
    def __init__(self, info):
        super().__init__(info)
        c = self.c
        self.ev = [(0.0, 'whoosh', 0.8), (c(0) + 0.3, 'boom', 0.7), (c(1), 'whoosh', 0.8), (c(2), 'whoosh', 0.8), (c(3), 'whoosh', 0.8),
                   (c(3) + 0.4, 'boom', 0.6)]
        for k in range(4):
            self.ev += [(c(1) + 0.6 + k * 1.4, 'smash', 0.7), (c(1) + 0.3 + k * 1.4, 'squeak', 0.5)]
        for k in range(5):
            self.ev += [(c(2) + 0.5 + k * 1.3, 'hit', 0.6)]

    def player_panel(self, ctx, t, who, cx, active):
        kit = KIT_A if who == 'A' else KIT_B
        cam = Cam((6.8, 1.4, 0.3 if who == 'A' else -0.3), (0, 1.05, 0), 40, shake=(cx - W / 2, 80))
        # dark stage
        ctx.set_source_rgba(0.03, 0.05, 0.14, 1); ctx.paint()
        g = cairo.RadialGradient(cx, 900, 50, cx, 900, 600)
        g.add_color_stop_rgba(0, *kit.shirt, 0.35); g.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.set_source(g); ctx.paint()
        poly3(ctx, cam, [(-3, 0, -3), (3, 0, -3), (3, 0, 3), (-3, 0, 3)], (0.08, 0.35, 0.25, 1))
        if who == 'A':
            ph = (t % 1.4) / 1.4
            sw = 0 if ph < 0.25 else (seg(ph, 0.25, 0.55) if ph < 0.55 else 1 + seg(ph, 0.55, 0.85))
            jump = 0.4 * math.sin(math.pi * seg(ph, 0.4, 0.8))
            J = athlete_joints((0, 0), math.pi / 2, swing=sw, jump=jump, crouch=0.3)
        else:
            ph = (t % 1.3) / 1.3
            sw = 0
            J = athlete_joints((0, 0.3 * math.sin(t * 2.4)), math.pi / 2, crouch=0.9, lunge=0.5 * abs(math.sin(t * 2.4)),
                               run=t * 5, run_amt=0.25)
        draw_athlete(ctx, cam, J, kit, rim=GOLD if who == 'A' else ELEC)
        dim(ctx, 0 if active else 0.55)

    def render(self, ctx, t):
        c = self.c
        a_on = t < c(2) or t >= c(3)
        b_on = t < c(1) or t >= c(2)
        for who, cx, active in (('A', W * 0.25, a_on), ('B', W * 0.75, b_on)):
            ctx.save(); ctx.rectangle(0 if who == 'A' else W / 2, 0, W / 2, H); ctx.clip()
            self.player_panel(ctx, t, who, cx, active)
            ctx.restore()
        ctx.set_source_rgba(*GOLD, 1); ctx.rectangle(W / 2 - 3, 0, 6, H); ctx.fill()
        vignette(ctx, 0.55)
        # tactical overlays
        if c(1) <= t < c(2):
            for k in range(3):
                y0 = 520 + k * 60
                arrow(ctx, [(140, y0), (330, y0 + 330 + k * 40)], seg((t - c(1)) % 1.4, 0.4, 0.7), RED, 9, 0.9, 26)
            chip(ctx, 'SMASH KENCANG', W * 0.25, 1000, t, c(1) + 0.8, RED, 34, textcol=WHITE)
            chip(ctx, 'GERAK KAKI PANTAS', W * 0.25, 1080, t, c(1) + 1.6, GOLD, 30)
            chip(ctx, 'MUNGKIN BERKELEBIHAN', W * 0.25, 1160, t, c(1) + 3.5, (0.55, 0.6, 0.75), 28, textcol=WHITE)
        if c(2) <= t < c(3):
            u = t - c(2)
            for k in range(3):
                cx0 = W * 0.75
                pts = [(cx0 - 200 + 400 * q, 560 + k * 70 - 260 * math.sin(math.pi * q)) for q in np.linspace(0, 1, 24)]
                if k % 2:
                    pts = pts[::-1]
                arrow(ctx, pts, seg((u + k * 0.4) % 2.6, 0, 1.6), ELEC, 7, 0.85, 22, dash=[16, 10])
            chip(ctx, 'RALI PANJANG', W * 0.75, 1000, t, c(2) + 0.8, ELEC, 34, textcol=WHITE)
            chip(ctx, 'KAWALAN', W * 0.75, 1080, t, c(2) + 1.6, WHITE, 32)
            chip(ctx, 'UBAH STRATEGI', W * 0.75, 1160, t, c(2) + 3.8, GREEN, 30)
        # headers
        text(ctx, NAME_A, W * 0.25, 210, 46, KIT_A.trim, alpha=1)
        text(ctx, NAME_B, W * 0.75, 210, 46, KIT_B.trim, alpha=1)
        text(ctx, 'PEMAIN', W * 0.25, 300, 46, WHITE, alpha=pop(t, c(0) + 0.2)[0])
        text(ctx, 'AGRESIF?', W * 0.25, 360, 62, RED, alpha=pop(t, c(0) + 0.2)[0], scale=pop(t, c(0) + 0.2)[1])
        text(ctx, 'PEMAIN', W * 0.75, 300, 46, WHITE, alpha=pop(t, c(0) + 0.4)[0])
        text(ctx, 'BERTAHAN?', W * 0.75, 360, 62, ELEC, alpha=pop(t, c(0) + 0.4)[0], scale=pop(t, c(0) + 0.4)[1])
        if t < c(1):
            a, s = pop(t, c(0) + 0.6)
            ctx.save(); ctx.translate(W / 2, 780); ctx.scale(s, s)
            ctx.set_source_rgba(*GOLD, a); ctx.arc(0, 0, 85, 0, 6.283); ctx.fill()
            text(ctx, 'VS', 0, 0, 80, (0.05, 0.07, 0.2), alpha=a, shadow=False)
            ctx.restore()
        if t >= c(3) or t < c(1):
            headline(ctx, ['SIAPA', 'LEBIH UNTUNG?'], t, (c(3) if t >= c(3) else c(0)) + 0.1, y=1080, size=86, cols=[WHITE, GOLD],
                     out=c(1) - 0.25 if t < c(1) else None)
        if t >= c(3):
            text(ctx, 'Jawapan sebenar di gelanggang', W / 2, 1230, 38, (0.85, 0.9, 1), 'c', FONT_B, alpha=seg(t, c(3) + 1.0, c(3) + 1.5))
        text(ctx, '*Analisis, bukan fakta saintifik', W / 2, 1290, 26, (0.7, 0.75, 0.9), 'c', FONT_B, alpha=0.85)

# ======================================================================== SCENE 7 — engagement + loop
class S7(Scene):
    def __init__(self, info):
        super().__init__(info)
        c = self.c
        self.r = build_rally(3.0, 'A', 4, 701, final='clear')
        hr = hook_rally()
        self.hook = hr
        # the last LOOP seconds replay the opening smash so the final frame matches frame 0
        self.loop = 1.6
        self.freeze_t = 1.75
        self.ev = [(0.0, 'whoosh', 0.7), (self.freeze_t, 'freeze', 1.0), (c(0) + 3.0, 'boom', 0.8), (c(1), 'whoosh', 0.7),
                   (c(1) + 0.4, 'pop', 0.8), (self.dur - self.loop, 'whoosh', 0.8)]
        for e in rally_events(self.r, crowd=False):
            if e[0] < self.freeze_t:
                self.ev.append(e)
        S1T0, slow = 0.95, 0.4
        # hook replay: rally time runs into S1's T0 at the cut
        st = self.dur - self.loop
        for k, (ht, who, p, kind) in enumerate(hr.hits):
            tt = st + (ht - (S1T0 - self.loop * slow)) / slow
            if st <= tt <= self.dur:
                self.ev.append((tt, 'smash' if kind == 'smash' else 'hit', 0.9))
        self.ev.append((self.dur - 0.6, 'riser', 0.7))

    def render(self, ctx, t):
        c = self.c
        st = self.dur - self.loop
        if t >= st:
            # replay of the opening shot leading exactly into frame 0
            S1T0, slow = 0.95, 0.4
            rt = S1T0 - (self.dur - t) * slow
            k = cam_path([(0, dict(HOOK_CAM, pos=(1.6, 2.2, 10.5), fov=62)), (self.loop, HOOK_CAM)], t - st)
            cam = make_cam(k)
            rally_scene(ctx, cam, self.hook, rt, excitement=1.0, shuttle_size=2.4)
            vignette(ctx, 0.65)
            a = 1 - seg(t, st, st + 0.5)
            text(ctx, 'MANA LEBIH MENARIK?', W / 2, 400, 74, GOLD, alpha=a, stroke=5, stroke_col=(0.02, 0.04, 0.15))
            return
        frozen = t >= self.freeze_t
        rt = min(t, self.freeze_t)
        ang = 0.9 + 0.25 * t / st
        k = dict(pos=(math.sin(ang) * 10, 4.2, math.cos(ang) * 10), target=(0, 1.6, 0), fov=50)
        cam = make_cam(k)
        sp = rally_scene(ctx, cam, self.r, rt, excitement=1.0, shuttle_size=2.8)
        vignette(ctx, 0.55)
        scorebug(ctx, 260, 160, 14, 13, 99, None, games=(1, 1), label_txt='MATA KEMENANGAN PERLAWANAN', alpha=1 - seg(t, self.freeze_t, self.freeze_t + 0.3))
        if frozen:
            u = t - self.freeze_t
            ctx.set_source_rgba(0.05, 0.1, 0.35, 0.45 * seg(u, 0, 0.3)); ctx.paint()
            s = cam.p(sp)
            ctx.set_source_rgba(*GOLD, 0.8 * (1 - (u * 1.2 % 1))); ctx.set_line_width(6)
            ctx.arc(s[0], s[1], 30 + 70 * (u * 1.2 % 1), 0, 6.283); ctx.stroke()
            a, sc = pop(t, self.freeze_t + 0.2)
            ctx.save(); ctx.translate(W / 2, 700); ctx.scale(sc, sc)
            text(ctx, '21', -250, 0, 220, (0.8, 0.85, 1), alpha=a, glow=0.3, stroke=6, stroke_col=(0, 0, 0.1))
            text(ctx, 'VS', 0, 0, 90, WHITE, alpha=a)
            text(ctx, '15', 250, 0, 220, GOLD, alpha=a, glow=0.8, stroke=6, stroke_col=(0.1, 0.05, 0))
            text(ctx, 'MATA', -250, 150, 44, (0.8, 0.85, 1), alpha=a)
            text(ctx, 'MATA', 250, 150, 44, GOLD, alpha=a)
            ctx.restore()
            headline(ctx, ['MANA LEBIH', 'MENARIK?'], t, c(0) + 3.0, y=330, size=96, cols=[WHITE, GOLD])
            if t >= c(1):
                a, sc = pop(t, c(1) + 0.3)
                ctx.save(); ctx.translate(W / 2, 990); ctx.scale(sc, sc)
                panel(ctx, -380, -70, 760, 140, a, BRAND, GOLD, r=70)
                # comment bubble icon
                ctx.set_source_rgba(1, 1, 1, a); rrect(ctx, -330, -38, 80, 60, 14); ctx.fill()
                ctx.move_to(-310, 20); ctx.line_to(-322, 42); ctx.line_to(-290, 20); ctx.fill()
                text(ctx, 'KOMEN: 15 ATAU 21?', 40, 0, 50, WHITE, alpha=a, shadow=False)
                ctx.restore()
        # brand signature + source
        ctx.save()
        a = seg(t, 0.5, 1.0)
        rrect(ctx, W / 2 - 190, 1110, 380, 64, 32); ctx.set_source_rgba(*BRAND, 0.95 * a); ctx.fill()
        text(ctx, 'NetworkSukan', W / 2, 1142, 38, WHITE, 'c', FONT_B, alpha=a, shadow=False)
        text(ctx, 'Sumber: BWF / Badminton Australia', W / 2, 1210, 30, (0.85, 0.9, 1), 'c', FONT_B, alpha=a)
        ctx.restore()

SCENES = [S1, S2, S3, S4, S5, S6, S7]
