"""2.5D/3D rendering engine on top of pycairo: camera projection, arena, court,
athletes, shuttle, HUD helpers. All geometry in metres, y up, court centred at 0."""
import math, random
import numpy as np
import cairo

W, H, FPS = 1080, 1920, 30
BRAND = (0x29/255, 0x3D/255, 0x8F/255)
ELEC = (0.15, 0.65, 1.0)
GOLD = (1.0, 0.78, 0.18)
GREEN = (0.2, 0.9, 0.45)
WHITE = (1, 1, 1)
RED = (1.0, 0.27, 0.3)
FONT = "Inter Black"
FONT_B = "Inter"

# ----------------------------------------------------------------- math utils
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def lerp(a, b, t):
    return a + (b - a) * t

def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)

def ease_out(t, p=3):
    t = clamp(t)
    return 1 - (1 - t) ** p

def ease_in(t, p=3):
    return clamp(t) ** p

def ease_out_back(t, s=1.7):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1

def seg(t, a, b):
    """0..1 progress of t through [a,b]."""
    if b <= a:
        return 1.0 if t >= b else 0.0
    return clamp((t - a) / (b - a))

def vlerp(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))

def norm(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return tuple(x / n for x in v)

def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

def dot(a, b):
    return sum(x * y for x, y in zip(a, b))

def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))

def add(a, b):
    return tuple(x + y for x, y in zip(a, b))

def mul(a, k):
    return tuple(x * k for x in a)

# ----------------------------------------------------------------- camera
class Cam:
    def __init__(self, pos, target, fov=50.0, roll=0.0, shake=(0, 0)):
        self.pos = np.array(pos, float)
        f = np.array(target, float) - self.pos
        f /= np.linalg.norm(f)
        up = np.array([0, 1.0, 0])
        r = np.cross(f, up)
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        if roll:
            c, s = math.cos(roll), math.sin(roll)
            r, u = r * c + u * s, -r * s + u * c
        self.f, self.r, self.u = f, r, u
        self.focal = (H / 2) / math.tan(math.radians(fov) / 2)
        self.cx = W / 2 + shake[0]
        self.cy = H / 2 + shake[1]

    def to_cam(self, P):
        d = np.asarray(P, float) - self.pos
        return np.stack([d @ self.r, d @ self.u, d @ self.f], -1)

    def proj_cam(self, C):
        z = np.maximum(C[..., 2], 1e-3)
        return np.stack([self.cx + self.focal * C[..., 0] / z,
                         self.cy - self.focal * C[..., 1] / z, C[..., 2]], -1)

    def p(self, P):
        return self.proj_cam(self.to_cam(P))

    def scale(self, P, size):
        z = max(float(self.to_cam(P)[2]), 1e-3)
        return self.focal * size / z

def cam_lerp(k0, k1, t):
    """keyframes are dicts pos,target,fov,roll"""
    return dict(pos=vlerp(k0['pos'], k1['pos'], t), target=vlerp(k0['target'], k1['target'], t),
                fov=lerp(k0.get('fov', 50), k1.get('fov', 50), t), roll=lerp(k0.get('roll', 0), k1.get('roll', 0), t))

def cam_path(keys, t):
    """keys: list of (time, dict). Smooth ease between successive keys."""
    if t <= keys[0][0]:
        k = keys[0][1]
    elif t >= keys[-1][0]:
        k = keys[-1][1]
    else:
        for (t0, a), (t1, b) in zip(keys, keys[1:]):
            if t0 <= t <= t1:
                k = cam_lerp(a, b, ease(seg(t, t0, t1)))
                break
    return k

def make_cam(k, shake=(0, 0)):
    return Cam(k['pos'], k['target'], k.get('fov', 50), k.get('roll', 0), shake)

def clip_poly_cam(C, near=0.15):
    out = []
    n = len(C)
    for i in range(n):
        a, b = C[i], C[(i + 1) % n]
        ina, inb = a[2] >= near, b[2] >= near
        if ina:
            out.append(a)
        if ina != inb:
            t = (near - a[2]) / (b[2] - a[2])
            out.append(a + (b - a) * t)
    return np.array(out) if out else None

def poly3(ctx, cam, pts, rgba):
    C = clip_poly_cam(cam.to_cam(np.array(pts, float)))
    if C is None or len(C) < 3:
        return
    S = cam.proj_cam(C)
    ctx.move_to(S[0, 0], S[0, 1])
    for x, y, _ in S[1:]:
        ctx.line_to(x, y)
    ctx.close_path()
    ctx.set_source_rgba(*rgba)
    ctx.fill()

def line3(ctx, cam, a, b, width_m, rgba, min_px=1.0):
    C = cam.to_cam(np.array([a, b], float))
    if C[0, 2] < 0.15 and C[1, 2] < 0.15:
        return
    if C[0, 2] < 0.15 or C[1, 2] < 0.15:
        i = 0 if C[0, 2] < 0.15 else 1
        j = 1 - i
        t = (0.15 - C[j, 2]) / (C[i, 2] - C[j, 2])
        C[i] = C[j] + (C[i] - C[j]) * t
    S = cam.proj_cam(C)
    zm = (C[0, 2] + C[1, 2]) / 2
    w = max(min_px, cam.focal * width_m / zm)
    ctx.set_line_width(w)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(*rgba)
    ctx.move_to(S[0, 0], S[0, 1])
    ctx.line_to(S[1, 0], S[1, 1])
    ctx.stroke()

# ----------------------------------------------------------------- arena
CL, CW, SW = 6.70, 3.05, 2.59      # half length, half doubles width, half singles width
SSL, LSL = 1.98, 5.94               # short service line, doubles long service line

_rng = np.random.default_rng(7)

def _crowd():
    pts, cols = [], []
    pal = np.array([[0.9, 0.2, 0.25], [0.95, 0.85, 0.3], [0.2, 0.45, 0.95], [0.95, 0.95, 0.95],
                    [0.3, 0.8, 0.5], [0.15, 0.2, 0.45], [0.8, 0.4, 0.15], [0.55, 0.25, 0.7]])
    # stands on four sides, 14 rising rows
    for row in range(16):
        y = 1.2 + row * 0.55
        d = 1.0 + row * 0.85
        # behind each baseline
        for side in (-1, 1):
            n = 70 + row * 4
            xs = np.linspace(-9 - row * 0.5, 9 + row * 0.5, n) + _rng.normal(0, 0.08, n)
            z = side * (CL + 5.0 + d) + _rng.normal(0, 0.05, n)
            pts += [(x, y + _rng.normal(0, 0.04), zz) for x, zz in zip(xs, z)]
        for side in (-1, 1):
            n = 110 + row * 5
            zs = np.linspace(-15 - row * .5, 15 + row * .5, n) + _rng.normal(0, 0.08, n)
            x = side * (CW + 5.5 + d) + _rng.normal(0, 0.05, n)
            pts += [(xx, y + _rng.normal(0, 0.04), z) for xx, z in zip(x, zs)]
    pts = np.array(pts)
    cols = pal[_rng.integers(0, len(pal), len(pts))] * _rng.uniform(0.45, 1.0, (len(pts), 1))
    phase = _rng.uniform(0, 6.28, len(pts))
    return pts, cols, phase

CROWD_P, CROWD_C, CROWD_PH = _crowd()
LIGHTS = np.array([(x, 15.0, z) for x in (-8, -3, 3, 8) for z in (-14, -7, 0, 7, 14)], float)
FLASH_SEEDS = _rng.uniform(0, 1000, 60)

def draw_arena(ctx, cam, t, excitement=0.5, court_tint=1.0):
    # backdrop gradient
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.02, 0.03, 0.10)
    g.add_color_stop_rgb(0.45, 0.06, 0.09, 0.25)
    g.add_color_stop_rgb(1, 0.02, 0.03, 0.08)
    ctx.set_source(g)
    ctx.paint()
    # stand structure (dark tiers) as big polys
    for side in (-1, 1):
        poly3(ctx, cam, [(-20, 0, side*(CL+5)), (20, 0, side*(CL+5)), (26, 10, side*(CL+19)), (-26, 10, side*(CL+19))],
              (0.05, 0.07, 0.17, 1))
        poly3(ctx, cam, [(side*(CW+5.5), 0, -22), (side*(CW+5.5), 0, 22), (side*(CW+20), 10, 28), (side*(CW+20), 10, -28)],
              (0.05, 0.07, 0.17, 1))
    # LED ribbon boards
    for side in (-1, 1):
        poly3(ctx, cam, [(-12, 0, side*(CL+4.0)), (12, 0, side*(CL+4.0)), (12, 0.8, side*(CL+4.0)), (-12, 0.8, side*(CL+4.0))],
              (*BRAND, 1))
        poly3(ctx, cam, [(side*(CW+4.5), 0, -16), (side*(CW+4.5), 0, 16), (side*(CW+4.5), 0.8, 16), (side*(CW+4.5), 0.8, -16)],
              (*BRAND, 1))
        poly3(ctx, cam, [(-12, 0.72, side*(CL+3.98)), (12, 0.72, side*(CL+3.98)), (12, 0.8, side*(CL+3.98)), (-12, 0.8, side*(CL+3.98))],
              (*ELEC, 0.9))
        poly3(ctx, cam, [(side*(CW+4.48), 0.72, -16), (side*(CW+4.48), 0.72, 16), (side*(CW+4.48), 0.8, 16), (side*(CW+4.48), 0.8, -16)],
              (*ELEC, 0.9))
    # crowd
    C = cam.to_cam(CROWD_P)
    vis = C[:, 2] > 0.5
    S = cam.proj_cam(C[vis])
    cols = CROWD_C[vis]
    ph = CROWD_PH[vis]
    bob = np.sin(t * (4 + excitement * 6) + ph) * excitement
    sizes = cam.focal * 0.22 / S[:, 2]
    onscreen = (S[:, 0] > -50) & (S[:, 0] < W + 50) & (S[:, 1] > -50) & (S[:, 1] < H + 50)
    order = np.argsort(-S[:, 2])
    for i in order:
        if not onscreen[i]:
            continue
        x, y, z = S[i]
        s = sizes[i]
        yy = y - bob[i] * s * 0.6
        c = cols[i]
        if s < 1.2:
            ctx.set_source_rgba(c[0], c[1], c[2], 0.8)
            ctx.rectangle(x, yy, max(1, s * 1.4), max(1, s * 2))
            ctx.fill()
            continue
        ctx.set_source_rgba(c[0], c[1], c[2], 0.95)
        ctx.rectangle(x - s * 0.9, yy - s * 0.2, s * 1.8, s * 2.2)
        ctx.fill()
        ctx.set_source_rgba(0.85 * 0.6, 0.65 * 0.6, 0.5 * 0.6, 1)
        ctx.arc(x, yy - s * 0.9, s * 0.6, 0, 6.283)
        ctx.fill()
    # phone / camera flashes
    for k, sd in enumerate(FLASH_SEEDS):
        ft = (t * (0.6 + excitement) + sd) % 7.0
        if ft < 0.12:
            idx = int(sd * 37) % len(CROWD_P)
            P = CROWD_P[idx]
            s = cam.p(P)
            if s[2] > 0.5:
                r = cam.focal * 0.6 / s[2] * (1 - ft / 0.12)
                rg = cairo.RadialGradient(s[0], s[1], 0, s[0], s[1], max(r, 2) * 3)
                rg.add_color_stop_rgba(0, 1, 1, 1, 0.9)
                rg.add_color_stop_rgba(1, 1, 1, 1, 0)
                ctx.set_source(rg)
                ctx.arc(s[0], s[1], max(r, 2) * 3, 0, 6.283)
                ctx.fill()
    # floor
    poly3(ctx, cam, [(-30, 0, -30), (30, 0, -30), (30, 0, 30), (-30, 0, 30)], (0.07, 0.09, 0.2, 1))
    poly3(ctx, cam, [(-CW-2.0, 0, -CL-2.3), (CW+2.0, 0, -CL-2.3), (CW+2.0, 0, CL+2.3), (-CW-2.0, 0, CL+2.3)],
          (0.12, 0.16, 0.42, 1))
    draw_court(ctx, cam, court_tint)
    # overhead lights glows
    ctx.set_operator(cairo.OPERATOR_ADD)
    S = cam.p(LIGHTS)
    for x, y, z in S:
        if z < 0.5 or not (-200 < x < W + 200 and -200 < y < H + 200):
            continue
        r = max(6, cam.focal * 1.6 / z)
        rg = cairo.RadialGradient(x, y, 0, x, y, r)
        rg.add_color_stop_rgba(0, 1, 1, 0.95, 0.9)
        rg.add_color_stop_rgba(0.15, 0.8, 0.9, 1, 0.35)
        rg.add_color_stop_rgba(1, 0.2, 0.4, 1, 0)
        ctx.set_source(rg)
        ctx.arc(x, y, r, 0, 6.283)
        ctx.fill()
    ctx.set_operator(cairo.OPERATOR_OVER)

def draw_court(ctx, cam, tint=1.0):
    g = (0.10 * tint, 0.48 * tint, 0.33 * tint, 1)
    poly3(ctx, cam, [(-CW-0.6, 0.001, -CL-0.6), (CW+0.6, 0.001, -CL-0.6), (CW+0.6, 0.001, CL+0.6), (-CW-0.6, 0.001, CL+0.6)], g)
    # subtle light pool
    lw = 0.04
    white = (0.97, 0.97, 0.97, 1)
    y = 0.002
    def hline(z, x0=-CW, x1=CW):
        poly3(ctx, cam, [(x0, y, z - lw/2), (x1, y, z - lw/2), (x1, y, z + lw/2), (x0, y, z + lw/2)], white)
    def vline(x, z0=-CL, z1=CL):
        poly3(ctx, cam, [(x - lw/2, y, z0), (x + lw/2, y, z0), (x + lw/2, y, z1), (x - lw/2, y, z1)], white)
    for s in (-1, 1):
        hline(s * (CL - lw/2))
        hline(s * (LSL + lw/2))
        hline(s * (SSL + lw/2))
        vline(s * (CW - lw/2))
        vline(s * (SW - lw/2))
        vline(0, *sorted((s * SSL, s * CL)))

def draw_net(ctx, cam, alpha=1.0):
    # posts
    for s in (-1, 1):
        line3(ctx, cam, (s*(CW+0.02), 0, 0), (s*(CW+0.02), 1.55, 0), 0.04, (0.85, 0.85, 0.9, alpha))
    top = lambda x: 1.524 + (1.55 - 1.524) * (abs(x) / CW) ** 2
    xs = np.linspace(-CW, CW, 25)
    # mesh
    for x in xs:
        line3(ctx, cam, (x, top(x) - 0.76, 0), (x, top(x), 0), 0.006, (0.05, 0.05, 0.08, 0.55 * alpha), 0.6)
    for k in range(9):
        h = k / 8 * 0.76
        for a, b in zip(xs, xs[1:]):
            line3(ctx, cam, (a, top(a) - 0.76 + h, 0), (b, top(b) - 0.76 + h, 0), 0.006, (0.05, 0.05, 0.08, 0.55 * alpha), 0.6)
    for a, b in zip(xs, xs[1:]):
        line3(ctx, cam, (a, top(a), 0), (b, top(b), 0), 0.07, (0.97, 0.97, 0.97, alpha))

# ----------------------------------------------------------------- athletes
class Kit:
    def __init__(self, shirt, trim, shorts, skin, hair, band=None):
        self.shirt, self.trim, self.shorts, self.skin, self.hair, self.band = shirt, trim, shorts, skin, hair, band

KIT_A = Kit((0.85, 0.12, 0.18), GOLD, (0.1, 0.1, 0.14), (0.78, 0.56, 0.40), (0.08, 0.06, 0.05), band=GOLD)
KIT_B = Kit((0.95, 0.96, 1.0), ELEC, (0.13, 0.2, 0.55), (0.86, 0.68, 0.52), (0.12, 0.08, 0.06))

def _rot(v, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    x, y, z = v
    return (x * c + z * s, y, -x * s + z * c)

def athlete_joints(base, yaw, run=0.0, run_amt=0.0, swing=0.0, jump=0.0, crouch=0.0, lunge=0.0):
    """Return joint positions in world. Local frame: +z forward (facing), +x to the athlete's LEFT? we use x right.
    swing: 0 ready, 0..1 preparation (racket back), 1..2 forward swing to follow-through."""
    bx, bz = base
    by = jump
    cr = crouch * 0.18
    def W(v):
        r = _rot(v, yaw)
        return (bx + r[0], by + r[1], bz + r[2])
    hip_y = 0.95 - cr
    J = {}
    J['pelvis'] = (0, hip_y, 0)
    lean = 0.08 + 0.1 * crouch + 0.12 * run_amt
    J['chest'] = (0, hip_y + 0.42, lean)
    J['neck'] = (0, hip_y + 0.56, lean * 1.2)
    J['head'] = (0, hip_y + 0.70, lean * 1.3)
    # legs
    for side, ph in (('r', 0.0), ('l', math.pi)):
        sx = -0.11 if side == 'r' else 0.11
        a = math.sin(run + ph) * 0.55 * run_amt
        spread = 0.18 * crouch
        if lunge and side == 'r':
            a += 0.9 * lunge
        hip = (sx, hip_y, 0)
        knee_bend = 0.25 * crouch + max(0, math.sin(run + ph + 1.2)) * 0.8 * run_amt + 0.6 * lunge * (side == 'r')
        thigh = 0.46
        kx = sx + (spread if side == 'l' else -spread) * 0.5
        knee = (kx * 1.15 + (-spread if side == 'r' else spread) * 0.3, hip_y - thigh * math.cos(a), thigh * math.sin(a) + 0.06 * crouch)
        sh = 0.45
        aa = a - knee_bend
        foot_y = max(0.04 - jump, knee[1] - sh * math.cos(aa))
        foot = (kx * 1.3 + (-spread if side == 'r' else spread) * 0.5, foot_y, knee[2] + sh * math.sin(aa) - 0.05)
        J['hip_' + side], J['knee_' + side], J['foot_' + side] = hip, knee, foot
    # arms
    sy = hip_y + 0.47
    J['sh_r'] = (-0.2, sy, lean)
    J['sh_l'] = (0.2, sy, lean)
    # racket arm (right) angle in sagittal plane, measured from straight down, forward positive
    if swing <= 0:
        th = 0.9 + math.sin(run) * 0.3 * run_amt
        side_out = 0.35
    elif swing <= 1:
        th = lerp(0.9, -2.6, ease(swing))      # raise up & back (behind head)
        side_out = lerp(0.35, 0.55, swing)
    else:
        u = swing - 1
        th = lerp(-2.6, 3.6, ease_out(u, 2))   # whip forward over the top, follow through down
        side_out = lerp(0.55, 0.15, u)
    ua = 0.30
    fa = 0.28
    shr = J['sh_r']
    el = (shr[0] - side_out * 0.25, shr[1] - ua * math.cos(th), shr[2] + ua * math.sin(th))
    bend = 0.5 if swing <= 1 else lerp(0.5, 0.05, ease(swing - 1))
    th2 = th - bend
    hand = (el[0] - side_out * 0.12, el[1] - fa * math.cos(th2), el[2] + fa * math.sin(th2))
    J['el_r'], J['hand_r'] = el, hand
    # racket direction continues the forearm with extra wrist cock
    th3 = th2 - (0.7 if 0 < swing < 1.25 else 0.15)
    rdir = (-0.05, -math.cos(th3), math.sin(th3))
    J['rk_tip'] = tuple(h + d * 0.66 for h, d in zip(hand, rdir))
    J['rk_neck'] = tuple(h + d * 0.36 for h, d in zip(hand, rdir))
    # left arm counter balance
    tl = -2.2 * clamp(swing) if swing <= 1 else lerp(-2.2, 0.6, ease(swing - 1))
    tl += math.sin(run + math.pi) * 0.5 * run_amt
    shl = J['sh_l']
    ell = (shl[0] + 0.08, shl[1] - ua * math.cos(tl), shl[2] + ua * math.sin(tl))
    hl = (ell[0] + 0.02, ell[1] - fa * math.cos(tl - 0.4), ell[2] + fa * math.sin(tl - 0.4))
    J['el_l'], J['hand_l'] = ell, hl
    return {k: W(v) for k, v in J.items()}

def draw_athlete(ctx, cam, J, kit, rim=ELEC, alpha=1.0, trail=None):
    def P(k):
        return cam.p(J[k])
    def limb(a, b, w, col, outline=True):
        A, B = cam.p(J[a] if isinstance(a, str) else a), cam.p(J[b] if isinstance(b, str) else b)
        if A[2] < 0.2 or B[2] < 0.2:
            return
        z = (A[2] + B[2]) / 2
        px = cam.focal * w / z
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        if outline:
            ctx.set_source_rgba(0.02, 0.03, 0.08, 0.55 * alpha)
            ctx.set_line_width(px * 1.18)
            ctx.move_to(A[0], A[1]); ctx.line_to(B[0], B[1]); ctx.stroke()
        ctx.set_source_rgba(*col, alpha)
        ctx.set_line_width(px)
        ctx.move_to(A[0], A[1]); ctx.line_to(B[0], B[1]); ctx.stroke()
        # rim light
        ctx.set_source_rgba(*rim, 0.35 * alpha)
        ctx.set_line_width(max(1, px * 0.22))
        ctx.move_to(A[0] + px * 0.3, A[1]); ctx.line_to(B[0] + px * 0.3, B[1]); ctx.stroke()
    # shadow
    pel = J['pelvis']
    sc = cam.p((pel[0], 0.003, pel[2]))
    if sc[2] > 0.2:
        rx = cam.focal * 0.45 / sc[2]
        ctx.save(); ctx.translate(sc[0], sc[1]); ctx.scale(1, 0.3)
        rg = cairo.RadialGradient(0, 0, 0, 0, 0, rx)
        rg.add_color_stop_rgba(0, 0, 0, 0, 0.45 * alpha); rg.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.set_source(rg); ctx.arc(0, 0, rx, 0, 6.283); ctx.fill(); ctx.restore()
    # order far side first
    zr = cam.to_cam(J['sh_r'])[2]
    zl = cam.to_cam(J['sh_l'])[2]
    far, near = ('l', 'r') if zl > zr else ('r', 'l')
    def leg(s):
        limb('hip_' + s, 'knee_' + s, 0.15, kit.shorts if True else kit.skin)
        limb('knee_' + s, 'foot_' + s, 0.10, kit.skin)
        f = J['foot_' + s]
        limb(f, (f[0], f[1], f[2] + 0.001), 0.13, (0.96, 0.96, 0.98))
    def arm(s):
        limb('sh_' + s, 'el_' + s, 0.095, kit.shirt)
        limb('el_' + s, 'hand_' + s, 0.075, kit.skin)
    def racket():
        A, B, T = J['hand_r'], J['rk_neck'], J['rk_tip']
        limb(A, B, 0.022, (0.15, 0.15, 0.18), outline=False)
        # head: ellipse around centre in plane containing shaft
        c = tuple((b + t) / 2 for b, t in zip(B, T))
        ax = norm(sub(T, B))
        side = norm(cross(ax, (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)))
        pts = [add(c, add(mul(ax, 0.15 * math.cos(a)), mul(side, 0.115 * math.sin(a)))) for a in np.linspace(0, 6.283, 20)]
        S = cam.p(np.array(pts))
        if (S[:, 2] < 0.2).any():
            return
        ctx.move_to(S[0, 0], S[0, 1])
        for x, y, _ in S[1:]:
            ctx.line_to(x, y)
        ctx.close_path()
        ctx.set_source_rgba(0.9, 0.95, 1, 0.18 * alpha); ctx.fill_preserve()
        ctx.set_line_width(max(1.2, cam.focal * 0.014 / S[0, 2]))
        ctx.set_source_rgba(*kit.trim, alpha); ctx.stroke()
    leg(far); arm(far) if far == 'l' else None
    if far == 'r':
        racket(); arm('r')
    leg(near)
    # torso
    limb('pelvis', 'chest', 0.30, kit.shirt)
    limb('chest', 'neck', 0.26, kit.shirt)
    limb('sh_l', 'sh_r', 0.13, kit.shirt)
    limb('pelvis', ('pelvis' and J['pelvis']), 0.27, kit.shorts)
    limb((J['hip_l'][0], J['hip_l'][1] + 0.05, J['hip_l'][2]), (J['hip_r'][0], J['hip_r'][1] + 0.05, J['hip_r'][2]), 0.18, kit.shorts)
    # trim stripe
    limb('chest', 'neck', 0.05, kit.trim, outline=False)
    # head
    hc = cam.p(J['head'])
    if hc[2] > 0.2:
        r = cam.focal * 0.105 / hc[2]
        ctx.set_source_rgba(0.02, 0.03, 0.08, 0.5 * alpha); ctx.arc(hc[0], hc[1], r * 1.1, 0, 6.283); ctx.fill()
        ctx.set_source_rgba(*kit.skin, alpha); ctx.arc(hc[0], hc[1], r, 0, 6.283); ctx.fill()
        ctx.set_source_rgba(*kit.hair, alpha); ctx.arc(hc[0], hc[1] - r * 0.15, r * 0.98, math.pi * 1.02, math.pi * 1.98); ctx.fill()
        if kit.band:
            ctx.set_source_rgba(*kit.band, alpha); ctx.set_line_width(r * 0.22)
            ctx.arc(hc[0], hc[1], r * 0.93, math.pi * 1.05, math.pi * 1.95); ctx.stroke()
        ctx.set_source_rgba(*rim, 0.5 * alpha); ctx.set_line_width(max(1, r * 0.15))
        ctx.arc(hc[0], hc[1], r * 0.95, -0.9, 0.9); ctx.stroke()
    if near == 'l':
        arm('l')
    else:
        racket(); arm('r')
    if far == 'r':
        arm('l') if False else None

# ----------------------------------------------------------------- shuttle
def draw_shuttle(ctx, cam, pos, vel, size=1.0, trail=None, glow=0.0, alpha=1.0):
    if trail is not None and len(trail) > 1:
        S = cam.p(np.array(trail))
        ok = S[:, 2] > 0.2
        n = len(S)
        for i in range(n - 1):
            if ok[i] and ok[i + 1]:
                a = (i + 1) / n
                w = max(1.0, cam.focal * 0.05 * size / S[i, 2]) * a
                ctx.set_source_rgba(0.75, 0.9, 1, 0.5 * a * alpha)
                ctx.set_line_width(w)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.move_to(S[i, 0], S[i, 1]); ctx.line_to(S[i + 1, 0], S[i + 1, 1]); ctx.stroke()
    v = norm(vel) if any(abs(x) > 1e-6 for x in vel) else (0, -1, 0)
    cork = pos
    back = sub(pos, mul(v, 0.075 * size))
    side = norm(cross(v, (0, 1, 0) if abs(v[1]) < 0.95 else (1, 0, 0)))
    up = norm(cross(side, v))
    c = cam.p(cork)
    if c[2] < 0.2:
        return
    if glow > 0:
        r = max(10, cam.focal * 0.25 * size / c[2])
        ctx.set_operator(cairo.OPERATOR_ADD)
        rg = cairo.RadialGradient(c[0], c[1], 0, c[0], c[1], r)
        rg.add_color_stop_rgba(0, 0.6, 0.85, 1, 0.7 * glow); rg.add_color_stop_rgba(1, 0.1, 0.3, 1, 0)
        ctx.set_source(rg); ctx.arc(c[0], c[1], r, 0, 6.283); ctx.fill()
        ctx.set_operator(cairo.OPERATOR_OVER)
    # skirt as cone fan
    rim_pts = [add(back, add(mul(side, 0.034 * size * math.cos(a)), mul(up, 0.034 * size * math.sin(a)))) for a in np.linspace(0, 6.283, 16)]
    base_pts = [add(sub(pos, mul(v, 0.012 * size)), add(mul(side, 0.012 * size * math.cos(a)), mul(up, 0.012 * size * math.sin(a)))) for a in np.linspace(0, 6.283, 16)]
    R = cam.p(np.array(rim_pts)); B = cam.p(np.array(base_pts))
    if (R[:, 2] < 0.2).any():
        return
    hull = np.vstack([R[:, :2], B[:, :2]])
    # convex hull quick (monotone chain)
    pts = sorted(map(tuple, hull))
    def cr(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0: hi.pop()
        hi.append(p)
    hl = lo[:-1] + hi[:-1]
    ctx.move_to(*hl[0])
    for p in hl[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(0.98, 0.98, 1, 0.92 * alpha); ctx.fill()
    # feather ribs
    ctx.set_source_rgba(0.6, 0.65, 0.75, 0.6 * alpha)
    ctx.set_line_width(max(0.6, cam.focal * 0.002 * size / c[2]))
    for i in range(0, 16, 2):
        ctx.move_to(B[i, 0], B[i, 1]); ctx.line_to(R[i, 0], R[i, 1])
    ctx.stroke()
    ctx.set_source_rgba(0.2, 0.35, 0.8, 0.8 * alpha)
    ctx.move_to(R[0, 0], R[0, 1])
    for x, y, _ in R[1:]:
        ctx.line_to(x, y)
    ctx.close_path(); ctx.stroke()
    r = max(1.5, cam.focal * 0.0125 * size / c[2])
    ctx.set_source_rgba(1, 1, 1, alpha); ctx.arc(c[0], c[1], r, 0, 6.283); ctx.fill()
    ctx.set_source_rgba(*GOLD, alpha * 0.9); ctx.arc(c[0], c[1], r * 0.55, 0, 6.283); ctx.fill()

# ----------------------------------------------------------------- rally simulation
class Rally:
    """hits: list of (time, player 'A'|'B', (x,y,z) contact point, kind)
    A plays on the near (+z) half, B on the far (-z) half by default."""
    def __init__(self, hits, end=None, homeA=(0.3, 4.2), homeB=(-0.2, -4.2)):
        self.hits = hits
        self.end = end       # (time, (x,y,z)) where shuttle lands after last hit
        self.home = {'A': homeA, 'B': homeB}

    def shuttle(self, t):
        hs = self.hits
        segs = []
        for i in range(len(hs)):
            t0, _, p0, k = hs[i]
            if i + 1 < len(hs):
                t1, p1 = hs[i + 1][0], hs[i + 1][2]
            elif self.end:
                t1, p1 = self.end
            else:
                continue
            segs.append((t0, t1, p0, p1, k))
        if not segs:
            return hs[0][2], (0, 0, 0)
        if t < segs[0][0]:
            t0, t1, p0, p1, k = segs[0]
            return p0, sub(p1, p0)
        for t0, t1, p0, p1, k in segs:
            if t0 <= t <= t1:
                return self._arc(t, t0, t1, p0, p1, k)
        t0, t1, p0, p1, k = segs[-1]
        return p1, (0, 0, 0)

    @staticmethod
    def _arc(t, t0, t1, p0, p1, k):
        u = seg(t, t0, t1)
        h = {'clear': 4.2, 'lift': 3.2, 'drive': 0.35, 'drop': 0.9, 'smash': -0.2, 'net': 0.35, 'serve': 1.2}.get(k, 1.0)
        def P(u):
            # aerodynamic drag: horizontal progress decelerates, apex shifted late (realistic shuttle trajectory)
            uh = 1 - (1 - u) ** 1.55 if k != 'smash' else 1 - (1 - u) ** 1.2
            x = lerp(p0[0], p1[0], uh)
            z = lerp(p0[2], p1[2], uh)
            y = lerp(p0[1], p1[1], u) + h * 4 * uh * (1 - uh) * (1 - 0.25 * u)
            return (x, y, z)
        a = P(u)
        b = P(min(1, u + 0.01))
        return a, sub(b, a)

    def trail(self, t, n=10, dt=0.02):
        return [self.shuttle(t - i * dt)[0] for i in range(n, -1, -1)]

    def player(self, who, t):
        """returns base(x,z), run phase, run amount, swing, jump"""
        own = [(ht, p, k) for ht, w, p, k in self.hits if w == who]
        home = self.home[who]
        off = -0.35 if who == 'A' else 0.35   # right-handed: body offset from contact point
        keys = []
        for ht, p, k in own:
            bx = p[0] + (off if who == 'A' else off)
            bz = p[2] + (0.35 if who == 'A' else -0.35)
            keys.append((ht, (bx, bz), k))
        # position: move toward next own hit, return home after
        pos = home
        prev_t, prev_p = -99, home
        nxt = None
        for ht, bp, k in keys:
            if ht >= t:
                nxt = (ht, bp, k)
                break
            prev_t, prev_p = ht, bp
        if nxt:
            ht, bp, k = nxt
            start = max(prev_t + 0.35, ht - 1.3)
            if t < start:
                # recover toward home
                u = ease(seg(t, prev_t + 0.15, prev_t + 0.9))
                pos = vlerp(prev_p, home, u) if prev_t > -50 else home
                src = pos
            else:
                u0 = ease(seg(prev_t + 0.15, prev_t + 0.15, prev_t + 0.9)) if prev_t > -50 else 1
                src = vlerp(prev_p, home, u0) if prev_t > -50 else home
                u = ease(seg(t, start, ht - 0.05))
                pos = vlerp(src, bp, u)
        else:
            if prev_t > -50:
                u = ease(seg(t, prev_t + 0.15, prev_t + 1.0))
                pos = vlerp(prev_p, home, u)
        # swing
        swing, jump = 0.0, 0.0
        for ht, p, k in own:
            if ht - 0.45 <= t <= ht + 0.4:
                if t <= ht - 0.12:
                    swing = seg(t, ht - 0.45, ht - 0.12)
                else:
                    swing = 1 + seg(t, ht - 0.12, ht + 0.35)
                if k == 'smash':
                    jump = 0.45 * math.sin(math.pi * seg(t, ht - 0.35, ht + 0.3))
        # running speed estimate
        p2 = self._pos_only(who, t + 0.04, keys, home)
        sp = math.hypot(p2[0] - pos[0], p2[1] - pos[1]) / 0.04
        return pos, t * 11.0, clamp(sp / 3.5), swing, jump

    def _pos_only(self, who, t, keys, home):
        prev_t, prev_p, nxt = -99, home, None
        for ht, bp, k in keys:
            if ht >= t:
                nxt = (ht, bp); break
            prev_t, prev_p = ht, bp
        if nxt:
            ht, bp = nxt
            start = max(prev_t + 0.35, ht - 1.3)
            if t < start:
                return vlerp(prev_p, home, ease(seg(t, prev_t + 0.15, prev_t + 0.9))) if prev_t > -50 else home
            src = vlerp(prev_p, home, 1) if prev_t > -50 else home
            return vlerp(src, bp, ease(seg(t, start, ht - 0.05)))
        if prev_t > -50:
            return vlerp(prev_p, home, ease(seg(t, prev_t + 0.15, prev_t + 1.0)))
        return home

def rally_scene(ctx, cam, rally, t, excitement=0.6, slowmo=1.0, shuttle_size=2.2, freeze=None, draw_players=True,
                kitA=KIT_A, kitB=KIT_B, crouchA=0.4, crouchB=0.4, extra=None):
    tt = t if freeze is None else min(t, freeze)
    draw_arena(ctx, cam, t, excitement)
    objs = []
    for who, kit, cr in (('A', kitA, crouchA), ('B', kitB, crouchB)):
        if not draw_players:
            continue
        base, ph, ra, sw, jp = rally.player(who, tt)
        yaw = 0.0 if who == 'B' else math.pi       # B faces +z (toward net), A faces -z
        J = athlete_joints(base, yaw, run=ph, run_amt=ra, swing=sw, jump=jp, crouch=cr * (1 - ra))
        z = cam.to_cam((base[0], 1, base[1]))[2]
        objs.append((z, 'p', (J, kit)))
    objs.append((cam.to_cam((0, 1, 0))[2], 'net', None))
    sp, sv = rally.shuttle(tt)
    objs.append((cam.to_cam(sp)[2] - 0.01, 's', (sp, sv, rally.trail(tt))))
    if extra:
        objs += extra
    objs.sort(key=lambda o: -o[0])
    for z, kind, data in objs:
        if kind == 'p':
            draw_athlete(ctx, cam, data[0], data[1])
        elif kind == 'net':
            draw_net(ctx, cam)
        elif kind == 's':
            draw_shuttle(ctx, cam, data[0], data[1], size=shuttle_size, trail=data[2], glow=0.6)
        elif kind == 'fn':
            data(ctx, cam)
    return sp

# ----------------------------------------------------------------- 2D helpers
def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()

def text(ctx, s, x, y, size, color=WHITE, anchor='c', font=FONT, alpha=1.0, scale=1.0, stroke=0.0,
         stroke_col=(0, 0, 0), glow=0.0, shadow=True, italic=False, tracking=0.0):
    if alpha <= 0.01 or scale <= 0.01:
        return 0
    ctx.save()
    ctx.select_font_face(font, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    ext = ctx.text_extents(s)
    w = ext.x_advance + tracking * (len(s) - 1)
    asc = size * 0.72
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    ox = {'c': -w / 2, 'l': 0, 'r': -w}[anchor]
    oy = asc / 2
    def path():
        if tracking:
            cx = ox
            for ch in s:
                ctx.move_to(cx, oy); ctx.text_path(ch)
                cx += ctx.text_extents(ch).x_advance + tracking
        else:
            ctx.move_to(ox, oy); ctx.text_path(s)
    if glow > 0:
        ctx.set_operator(cairo.OPERATOR_ADD)
        for k, a in ((14, 0.06), (8, 0.1), (4, 0.16)):
            path(); ctx.set_line_width(k * size / 40); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.set_source_rgba(*color, a * glow * alpha); ctx.stroke()
        ctx.set_operator(cairo.OPERATOR_OVER)
    if shadow:
        ctx.save(); ctx.translate(size * 0.04, size * 0.06)
        path(); ctx.set_source_rgba(0, 0, 0.05, 0.55 * alpha); ctx.fill(); ctx.restore()
    if stroke > 0:
        path(); ctx.set_line_width(stroke); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_source_rgba(*stroke_col, alpha); ctx.stroke()
    path(); ctx.set_source_rgba(*color, alpha); ctx.fill()
    ctx.restore()
    return w * scale

def text_w(ctx, s, size, font=FONT):
    ctx.save(); ctx.select_font_face(font, 0, 1); ctx.set_font_size(size)
    w = ctx.text_extents(s).x_advance; ctx.restore(); return w

def pop(t, t0, dur=0.35, out=None, out_dur=0.25):
    """returns (alpha, scale) for a pop-in label"""
    a = seg(t, t0, t0 + dur * 0.6)
    s = 0.6 + 0.4 * ease_out_back(seg(t, t0, t0 + dur))
    if out is not None:
        o = 1 - seg(t, out, out + out_dur)
        a *= o
        s *= 1 + 0.15 * (1 - o)
    return a, s

def panel(ctx, x, y, w, h, alpha=1.0, col=BRAND, border=ELEC, r=22):
    ctx.save()
    rrect(ctx, x, y, w, h, r)
    g = cairo.LinearGradient(x, y, x, y + h)
    g.add_color_stop_rgba(0, col[0] * 1.25, col[1] * 1.25, col[2] * 1.25, 0.92 * alpha)
    g.add_color_stop_rgba(1, col[0] * 0.55, col[1] * 0.55, col[2] * 0.55, 0.92 * alpha)
    ctx.set_source(g); ctx.fill_preserve()
    ctx.set_line_width(4); ctx.set_source_rgba(*border, 0.9 * alpha); ctx.stroke()
    ctx.restore()

def label(ctx, s, cx, cy, size, t, t0, color=WHITE, bg=BRAND, border=GOLD, out=None, pad=28):
    a, sc = pop(t, t0, out=out)
    if a <= 0:
        return
    w = text_w(ctx, s, size) + pad * 2
    h = size * 1.45
    ctx.save(); ctx.translate(cx, cy); ctx.scale(sc, sc)
    panel(ctx, -w / 2, -h / 2, w, h, a, bg, border, r=h * 0.22)
    text(ctx, s, 0, 0, size, color, alpha=a, shadow=False)
    ctx.restore()

def vignette(ctx, strength=0.6):
    rg = cairo.RadialGradient(W / 2, H / 2, H * 0.25, W / 2, H / 2, H * 0.75)
    rg.add_color_stop_rgba(0, 0, 0, 0, 0)
    rg.add_color_stop_rgba(1, 0, 0, 0.03, strength)
    ctx.set_source(rg); ctx.paint()

def flash(ctx, a, col=(1, 1, 1)):
    if a > 0:
        ctx.set_source_rgba(*col, clamp(a)); ctx.paint()

def dim(ctx, a):
    if a > 0:
        ctx.set_source_rgba(0.01, 0.02, 0.07, clamp(a)); ctx.paint()

def checkmark(ctx, cx, cy, r, prog, col=GREEN, alpha=1.0):
    if prog <= 0:
        return
    ctx.save()
    ctx.set_source_rgba(*col, 0.25 * alpha); ctx.arc(cx, cy, r, 0, 6.283); ctx.fill()
    ctx.set_source_rgba(*col, alpha); ctx.set_line_width(r * 0.12); ctx.arc(cx, cy, r, -math.pi/2, -math.pi/2 + 6.283 * clamp(prog * 1.5)); ctx.stroke()
    p = clamp((prog - 0.3) / 0.7)
    pts = [(-0.45, 0.0), (-0.12, 0.33), (0.5, -0.35)]
    ctx.set_line_width(r * 0.2); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(cx + pts[0][0] * r, cy + pts[0][1] * r)
    if p < 0.4:
        q = p / 0.4
        ctx.line_to(cx + lerp(pts[0][0], pts[1][0], q) * r, cy + lerp(pts[0][1], pts[1][1], q) * r)
    else:
        ctx.line_to(cx + pts[1][0] * r, cy + pts[1][1] * r)
        q = (p - 0.4) / 0.6
        ctx.line_to(cx + lerp(pts[1][0], pts[2][0], q) * r, cy + lerp(pts[1][1], pts[2][1], q) * r)
    ctx.set_source_rgba(1, 1, 1, alpha); ctx.stroke()
    ctx.restore()

def arrow(ctx, pts, prog, col=GOLD, width=10, alpha=1.0, head=26, dash=None):
    """animated polyline arrow, pts in screen space"""
    if prog <= 0 or len(pts) < 2:
        return
    L = [0]
    for a, b in zip(pts, pts[1:]):
        L.append(L[-1] + math.hypot(b[0]-a[0], b[1]-a[1]))
    tot = L[-1] * clamp(prog)
    ctx.save()
    ctx.set_line_width(width); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if dash:
        ctx.set_dash(dash)
    ctx.move_to(*pts[0])
    end, d = pts[0], (1, 0)
    for i in range(1, len(pts)):
        if L[i] <= tot:
            ctx.line_to(*pts[i]); end = pts[i]; d = (pts[i][0]-pts[i-1][0], pts[i][1]-pts[i-1][1])
        else:
            q = (tot - L[i-1]) / max(1e-6, L[i] - L[i-1])
            end = (lerp(pts[i-1][0], pts[i][0], q), lerp(pts[i-1][1], pts[i][1], q))
            d = (pts[i][0]-pts[i-1][0], pts[i][1]-pts[i-1][1])
            ctx.line_to(*end); break
    ctx.set_source_rgba(*col, alpha); ctx.stroke()
    ctx.set_dash([])
    n = math.hypot(*d) or 1
    dx, dy = d[0] / n, d[1] / n
    ctx.move_to(end[0] + dx * head * 0.6, end[1] + dy * head * 0.6)
    ctx.line_to(end[0] - dx * head * 0.6 - dy * head * 0.5, end[1] - dy * head * 0.6 + dx * head * 0.5)
    ctx.line_to(end[0] - dx * head * 0.6 + dy * head * 0.5, end[1] - dy * head * 0.6 - dx * head * 0.5)
    ctx.close_path(); ctx.fill()
    ctx.restore()

def light_streaks(ctx, t, a=1.0, col=ELEC, n=10, seed=0):
    if a <= 0:
        return
    rr = random.Random(seed)
    ctx.save(); ctx.set_operator(cairo.OPERATOR_ADD)
    for i in range(n):
        y = rr.uniform(0, H)
        sp = rr.uniform(1500, 4000)
        x = (rr.uniform(0, W * 2) + t * sp) % (W * 2) - W * 0.5
        L = rr.uniform(200, 700)
        g = cairo.LinearGradient(x - L, y, x, y)
        g.add_color_stop_rgba(0, *col, 0); g.add_color_stop_rgba(1, *col, 0.5 * a)
        ctx.set_source(g); ctx.rectangle(x - L, y - 2, L, rr.uniform(2, 6)); ctx.fill()
    ctx.restore()
