"""Flat 2D vector style kit (news-explainer look): solid section colours, road-sign headings,
info cards with date badges, top-down court/players/shuttle, flat side-view athletes."""
import math, random
import numpy as np
import cairo
from engine import (W, H, clamp, lerp, ease, ease_out, ease_out_back, seg, vlerp, rrect, text_w,
                    athlete_joints, KIT_A, KIT_B, CL, CW, SW, SSL, LSL)
import engine as E

# ---------------------------------------------------------------- palette
NAVY = (0.07, 0.10, 0.26)
BRAND = (0x29 / 255, 0x3D / 255, 0x8F / 255)
SKY = (0.20, 0.52, 0.95)
SIGN_G = (0.0, 0.45, 0.26)
COURT = (0.16, 0.56, 0.36)
APRON = (0.10, 0.40, 0.27)
YELLOW = (1.0, 0.80, 0.13)
RED = (0.88, 0.17, 0.22)
GREEN = (0.20, 0.78, 0.42)
CREAM = (0.98, 0.96, 0.91)
INK = (0.07, 0.08, 0.13)
WHITE = (1, 1, 1)
GREY = (0.55, 0.58, 0.66)
PURPLE = (0.30, 0.16, 0.55)
HEAD = 'Inter ExtraBold'
BODY = 'Inter'

def txt(ctx, s, x, y, size, col=WHITE, anchor='c', font=HEAD, alpha=1.0, scale=1.0, stroke=0, stroke_col=INK):
    """flat text: no glow, optional hard stroke"""
    if alpha <= 0.01 or scale <= 0.01:
        return 0
    ctx.save()
    ctx.select_font_face(font, 0, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    w = ctx.text_extents(s).x_advance
    ctx.translate(x, y); ctx.scale(scale, scale)
    ox = {'c': -w / 2, 'l': 0, 'r': -w}[anchor]
    ctx.move_to(ox, size * 0.36)
    ctx.text_path(s)
    if stroke:
        ctx.set_line_width(stroke); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_source_rgba(*stroke_col, alpha); ctx.stroke_preserve()
    ctx.set_source_rgba(*col, alpha); ctx.fill()
    ctx.restore()
    return w * scale

def tw(ctx, s, size, font=HEAD):
    ctx.save(); ctx.select_font_face(font, 0, 1); ctx.set_font_size(size)
    w = ctx.text_extents(s).x_advance; ctx.restore(); return w

def appear(t, t0, dur=0.4, out=None, out_dur=0.25):
    """(alpha, scale) with springy overshoot"""
    if t < t0:
        return 0.0, 0.02
    a = seg(t, t0, t0 + 0.12)
    s = ease_out_back(seg(t, t0, t0 + dur), 2.2)
    if out is not None and t > out:
        o = 1 - seg(t, out, out + out_dur)
        a *= o; s *= lerp(0.85, 1, o)
    return a, max(s, 0.02)

def slide(t, t0, dist=300, dur=0.45, out=None):
    """(alpha, offset) slide-in from the side"""
    if t < t0:
        return 0.0, dist
    p = ease_out(seg(t, t0, t0 + dur), 4)
    a = seg(t, t0, t0 + 0.15)
    off = dist * (1 - p)
    if out is not None and t > out:
        q = seg(t, out, out + 0.25)
        a *= 1 - q; off -= dist * ease(q)
    return a, off

def fill(ctx, col):
    ctx.set_source_rgb(*col); ctx.paint()

def shadow_shape(ctx, path_fn, dy=10, alpha=0.28):
    ctx.save(); ctx.translate(0, dy); path_fn(); ctx.set_source_rgba(0, 0, 0.05, alpha); ctx.fill(); ctx.restore()

# ---------------------------------------------------------------- backgrounds
def lanes_bg(ctx, t, base, speed=160, kind='shuttle', seed=1, density=1.0):
    """solid colour + scrolling lanes of small flat objects (like traffic seen from above)"""
    fill(ctx, base)
    lane_w = 135
    rr = random.Random(seed)
    light = vlerp(base, WHITE, 0.10)
    dark = vlerp(base, (0, 0, 0), 0.18)
    for i in range(9):
        x = 40 + i * lane_w
        # dashed lane lines
        ctx.set_source_rgba(*light, 1)
        off = (t * speed * (0.8 + 0.1 * (i % 3))) % 90
        for y in range(-90, H + 90, 90):
            ctx.rectangle(x - lane_w / 2 - 3, y + off, 6, 46)
        ctx.fill()
        # objects
        sp = speed * (0.9 + 0.5 * rr.random()) * (1 if i % 2 else -1)
        n = int(5 * density)
        for k in range(n):
            y0 = rr.uniform(0, H + 300)
            y = (y0 + t * sp) % (H + 300) - 150
            col = rr.choice([vlerp(base, WHITE, 0.22), vlerp(base, WHITE, 0.32), dark])
            ctx.save(); ctx.translate(x, y)
            if sp < 0:
                ctx.rotate(math.pi)
            if kind == 'shuttle':
                mini_shuttle(ctx, 0, 0, 34, col)
            else:
                rrect(ctx, -22, -40, 44, 80, 12); ctx.set_source_rgba(*col, 1); ctx.fill()
            ctx.restore()

def mini_shuttle(ctx, x, y, s, col, alpha=1.0):
    ctx.save(); ctx.translate(x, y)
    ctx.move_to(-s * 0.42, -s * 0.5); ctx.line_to(s * 0.42, -s * 0.5); ctx.line_to(s * 0.16, s * 0.25); ctx.line_to(-s * 0.16, s * 0.25)
    ctx.close_path(); ctx.set_source_rgba(*col, alpha); ctx.fill()
    ctx.arc(0, s * 0.33, s * 0.18, 0, 6.283); ctx.fill()
    ctx.restore()

def rays_bg(ctx, t, base, col2, n=18, alpha=0.18, cx=W / 2, cy=H * 0.42):
    fill(ctx, base)
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(t * 0.08)
    for i in range(n):
        a0 = i * 2 * math.pi / n
        ctx.move_to(0, 0); ctx.arc(0, 0, 2400, a0, a0 + math.pi / n); ctx.close_path()
    ctx.set_source_rgba(*col2, alpha); ctx.fill()
    ctx.restore()

def wipe(ctx, t, t0, col=YELLOW, dur=0.36, direction=1):
    """diagonal band wiping across the screen to hide a cut at t0 + dur/2"""
    if not (t0 <= t <= t0 + dur):
        return
    p = (t - t0) / dur
    x = lerp(-W * 1.6, W * 1.6, ease(p)) * direction
    ctx.save(); ctx.translate(W / 2 + x, H / 2); ctx.rotate(-0.35)
    ctx.rectangle(-W * 0.9, -H, W * 1.8, H * 2); ctx.set_source_rgb(*col); ctx.fill()
    ctx.rectangle(-W * 0.9 - 70, -H, 40, H * 2); ctx.set_source_rgb(*WHITE); ctx.fill()
    ctx.restore()

# ---------------------------------------------------------------- brand pill
def brand_pill(ctx, alpha=1.0, y=215):
    if alpha <= 0:
        return
    s = 'NETWORKSUKAN'
    w = tw(ctx, s, 40) + 70
    def path():
        rrect(ctx, W / 2 - w / 2, y - 38, w, 76, 38)
    shadow_shape(ctx, path, 6, 0.25 * alpha)
    path(); ctx.set_source_rgba(*RED, alpha); ctx.fill()
    path(); ctx.set_line_width(5); ctx.set_source_rgba(1, 1, 1, alpha); ctx.stroke()
    txt(ctx, s, W / 2, y, 40, WHITE, alpha=alpha)

# ---------------------------------------------------------------- road signs
SIGN_STYLES = {
    'green': (SIGN_G, WHITE, WHITE),
    'blue': (BRAND, WHITE, WHITE),
    'yellow': (YELLOW, INK, INK),
    'red': (RED, WHITE, WHITE),
    'white': (CREAM, INK, INK),
}

def draw_arrow_icon(ctx, x, y, s, direction, col):
    ctx.save(); ctx.translate(x, y)
    ctx.rotate({'up': 0, 'right': math.pi / 2, 'down': math.pi, 'left': -math.pi / 2}[direction])
    ctx.move_to(0, -s * 0.5); ctx.line_to(s * 0.42, -s * 0.05); ctx.line_to(s * 0.15, -s * 0.05); ctx.line_to(s * 0.15, s * 0.5)
    ctx.line_to(-s * 0.15, s * 0.5); ctx.line_to(-s * 0.15, -s * 0.05); ctx.line_to(-s * 0.42, -s * 0.05); ctx.close_path()
    ctx.set_source_rgb(*col); ctx.fill()
    ctx.restore()

def sign(ctx, lines, cx, cy, t, t0, style='green', size=72, arrow=None, out=None, posts=False, big=None, minw=0,
         line_cols=None):
    """lines: list of str. big: index of a line drawn 1.6x (e.g. 'SESAK!')."""
    a, sc = appear(t, t0, out=out)
    if a <= 0:
        return
    bg, border, fg = SIGN_STYLES[style]
    sizes = [size * (1.6 if big == i else 1.0) for i in range(len(lines))]
    widths = [tw(ctx, l, s) for l, s in zip(lines, sizes)]
    aw = size * 1.1 if arrow else 0
    w = max(max(widths) + aw + 90, minw)
    h = sum(s * 1.18 for s in sizes) + 70
    wob = math.sin(max(0, t - t0) * 9) * math.exp(-max(0, t - t0) * 4) * 0.05
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(wob); ctx.scale(sc, sc)
    if posts:
        for px in (-w * 0.28, w * 0.28):
            ctx.rectangle(px - 9, -cy - 50, 18, cy + 50 - h / 2 + 10)
        ctx.set_source_rgba(0.72, 0.74, 0.8, a); ctx.fill()
    def path():
        rrect(ctx, -w / 2, -h / 2, w, h, 26)
    shadow_shape(ctx, path, 12, 0.3 * a)
    path(); ctx.set_source_rgba(*bg, a); ctx.fill()
    rrect(ctx, -w / 2 + 12, -h / 2 + 12, w - 24, h - 24, 18)
    ctx.set_line_width(6); ctx.set_source_rgba(*border, a); ctx.stroke()
    y = -h / 2 + 35
    for i, (l, s) in enumerate(zip(lines, sizes)):
        y += s * 0.59
        col = line_cols[i] if line_cols else fg
        txt(ctx, l, -aw / 2, y, s, col, alpha=a)
        y += s * 0.59
    if arrow:
        draw_arrow_icon(ctx, w / 2 - aw / 2 - 40, 0, size * 0.95, arrow, fg)
    ctx.restore()

def info_card(ctx, x, y, w, badge, title, sub, t, t0, out=None, badge_col=YELLOW, title_col=WHITE, h=128):
    """row: yellow badge (2 lines) + title + subtitle, slides in from the right"""
    a, off = slide(t, t0, 260, out=out)
    if a <= 0:
        return
    ctx.save(); ctx.translate(x + off, y)
    def path():
        rrect(ctx, 0, 0, w, h, 18)
    path(); ctx.set_source_rgba(0, 0, 0.06, 0.38 * a); ctx.fill()
    rrect(ctx, 14, 14, 150, h - 28, 12)
    ctx.set_source_rgba(*badge_col, a); ctx.fill()
    txt(ctx, badge[0], 89, 14 + (h - 28) * 0.36, 44, INK, alpha=a)
    txt(ctx, badge[1], 89, 14 + (h - 28) * 0.76, 26, INK, alpha=a)
    txt(ctx, title, 190, h * 0.36, 44, title_col, 'l', alpha=a)
    txt(ctx, sub, 190, h * 0.72, 30, (0.88, 0.9, 0.96), 'l', BODY, alpha=a)
    ctx.restore()

def tag_bar(ctx, left, right, cx, cy, t, t0, col=RED, size=36, out=None):
    """'Awas | Jalan ...' style label"""
    a, sc = appear(t, t0, out=out)
    if a <= 0:
        return
    wl, wr = tw(ctx, left, size), tw(ctx, right, size, BODY)
    w = wl + wr + 90
    h = size * 1.7
    ctx.save(); ctx.translate(cx, cy); ctx.scale(sc, sc)
    rrect(ctx, -w / 2, -h / 2, w, h, 10); ctx.set_source_rgba(*col, a); ctx.fill()
    txt(ctx, left, -w / 2 + 25, 0, size, WHITE, 'l', alpha=a)
    ctx.set_source_rgba(1, 1, 1, 0.7 * a); ctx.rectangle(-w / 2 + 45 + wl, -h * 0.28, 3, h * 0.56); ctx.fill()
    txt(ctx, right, -w / 2 + 65 + wl, 0, size, WHITE, 'l', BODY, alpha=a)
    ctx.restore()

def pill(ctx, s, cx, cy, t, t0, col=YELLOW, fg=INK, size=42, out=None):
    a, sc = appear(t, t0, out=out)
    if a <= 0:
        return
    w = tw(ctx, s, size) + 60
    h = size * 1.6
    ctx.save(); ctx.translate(cx, cy); ctx.scale(sc, sc)
    rrect(ctx, -w / 2, -h / 2 + 6, w, h, h / 2); ctx.set_source_rgba(0, 0, 0.05, 0.25 * a); ctx.fill()
    rrect(ctx, -w / 2, -h / 2, w, h, h / 2); ctx.set_source_rgba(*col, a); ctx.fill()
    txt(ctx, s, 0, 0, size, fg, alpha=a)
    ctx.restore()

def big_number(ctx, s, cx, cy, size, col, t, t0, out=None, stroke_col=INK):
    a, sc = appear(t, t0, out=out)
    txt(ctx, s, cx, cy + size * 0.06, size, (0, 0, 0.05), alpha=0.25 * a, scale=sc)
    txt(ctx, s, cx, cy, size, col, alpha=a, scale=sc)

# ---------------------------------------------------------------- score card (flat)
def score_card(ctx, cx, cy, sa, sb, t_since=99, prev=None, win=None, warn=None, alpha=1.0, scale=1.0, names=('ARIF', 'DANIAL')):
    if alpha <= 0:
        return
    ctx.save(); ctx.translate(cx, cy); ctx.scale(scale, scale)
    w, h = 760, 250
    def path():
        rrect(ctx, -w / 2, -h / 2, w, h, 30)
    shadow_shape(ctx, path, 12, 0.3 * alpha)
    path(); ctx.set_source_rgba(*CREAM, alpha); ctx.fill()
    for i, (sc_, kit, nm) in enumerate(((sa, KIT_A, names[0]), (sb, KIT_B, names[1]))):
        x0 = -w / 2 + i * w / 2
        changed = prev is not None and prev[i] != (sa, sb)[i]
        pulse = (1 - seg(t_since, 0, 0.5)) if changed else 0
        boxc = GREEN if win == i else (YELLOW if warn == i else (INK if i == 0 else BRAND))
        rrect(ctx, x0 + 22, -h / 2 + 62, w / 2 - 44, h - 84, 20); ctx.set_source_rgba(*boxc, alpha); ctx.fill()
        txt(ctx, nm, x0 + w / 4, -h / 2 + 34, 34, INK, alpha=alpha)
        ctx.set_source_rgba(*kit.shirt if i == 0 else SKY, alpha)
        rrect(ctx, x0 + w / 4 - 40, -h / 2 + 52, 80, 6, 3); ctx.fill()
        fg = INK if boxc in (YELLOW, GREEN) else WHITE
        txt(ctx, str(sc_), x0 + w / 4, 30, 140, fg, alpha=alpha, scale=1 + 0.25 * pulse)
    ctx.restore()

# ---------------------------------------------------------------- top-down court / players / shuttle
class Top:
    """oblique top-down mapping: world (x, y, z) -> screen; y (height) lifts things up the screen"""
    def __init__(self, cx, cy, s, rot=0.0):
        self.cx, self.cy, self.s, self.rot = cx, cy, s, rot
    def p(self, x, z, y=0.0):
        c, s_ = math.cos(self.rot), math.sin(self.rot)
        X, Z = x * c - z * s_, x * s_ + z * c
        return self.cx + X * self.s, self.cy + Z * self.s - y * self.s * 0.55

def court_top(ctx, T, alpha=1.0, net=True):
    s = T.s
    def quad(x0, z0, x1, z1, col, a=1.0):
        pts = [T.p(x0, z0), T.p(x1, z0), T.p(x1, z1), T.p(x0, z1)]
        ctx.move_to(*pts[0]); [ctx.line_to(*q) for q in pts[1:]]; ctx.close_path()
        ctx.set_source_rgba(*col, alpha * a); ctx.fill()
    # drop shadow + apron + court
    ctx.save(); ctx.translate(0, 14)
    quad(-CW - 0.8, -CL - 0.8, CW + 0.8, CL + 0.8, (0, 0, 0.05), 0.3); ctx.restore()
    quad(-CW - 0.8, -CL - 0.8, CW + 0.8, CL + 0.8, APRON)
    quad(-CW - 0.03, -CL - 0.03, CW + 0.03, CL + 0.03, COURT)
    lw = 0.045
    white = (0.97, 0.98, 0.98)
    for sg in (-1, 1):
        quad(-CW, sg * CL - lw / 2, CW, sg * CL + lw / 2, white)
        quad(-CW, sg * LSL - lw / 2, CW, sg * LSL + lw / 2, white)
        quad(-CW, sg * SSL - lw / 2, CW, sg * SSL + lw / 2, white)
        quad(sg * CW - lw / 2, -CL, sg * CW + lw / 2, CL, white)
        quad(sg * SW - lw / 2, -CL, sg * SW + lw / 2, CL, white)
        quad(-lw / 2, min(sg * SSL, sg * CL), lw / 2, max(sg * SSL, sg * CL), white)
    if net:
        a, b = T.p(-CW - 0.15, 0), T.p(CW + 0.15, 0)
        a2, b2 = T.p(-CW - 0.15, 0, 1.55), T.p(CW + 0.15, 0, 1.55)
        # shadow of the net on the floor
        ctx.set_source_rgba(0, 0, 0.05, 0.22 * alpha); ctx.set_line_width(0.25 * s)
        ctx.move_to(a[0], a[1] + 0.2 * s); ctx.line_to(b[0], b[1] + 0.2 * s); ctx.stroke()
        # net mesh band
        ctx.move_to(*a2); ctx.line_to(*b2); ctx.line_to(b2[0], b2[1] + 0.42 * s); ctx.line_to(a2[0], a2[1] + 0.42 * s); ctx.close_path()
        ctx.set_source_rgba(0.08, 0.1, 0.14, 0.55 * alpha); ctx.fill()
        ctx.set_source_rgba(0.97, 0.97, 0.97, alpha); ctx.set_line_width(max(3, 0.07 * s))
        ctx.move_to(*a2); ctx.line_to(*b2); ctx.stroke()
        for q in (a, b):
            ctx.set_line_width(max(4, 0.06 * s)); ctx.set_source_rgba(0.85, 0.86, 0.9, alpha)
            ctx.move_to(q[0], q[1]); ctx.line_to(q[0], q[1] - 1.55 * s * 0.55); ctx.stroke()

PSCALE = 1.7

def player_top(ctx, T, base, yaw, kit, run=0.0, run_amt=0.0, swing=0.0, jump=0.0, alpha=1.0, trail=None):
    s = T.s * PSCALE
    x, z = base
    fx, fz = math.sin(yaw), math.cos(yaw)          # forward
    rx, rz = -math.cos(yaw), math.sin(yaw)          # athlete's right
    # rotate world dirs by T.rot
    c, sn = math.cos(T.rot), math.sin(T.rot)
    F = (fx * c - fz * sn, fx * sn + fz * c)
    R = (rx * c - rz * sn, rx * sn + rz * c)
    px, py = T.p(x, z)
    # movement trail
    if trail:
        pts = [T.p(a, b) for a, b in trail]
        for i in range(len(pts) - 1):
            k = i / len(pts)
            ctx.set_source_rgba(*kit.trim, 0.45 * (1 - k) * alpha); ctx.set_line_width(0.3 * s * (1 - k))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.move_to(*pts[i]); ctx.line_to(*pts[i + 1]); ctx.stroke()
    # shadow
    ctx.save(); ctx.translate(px + 0.12 * s, py + 0.15 * s); ctx.scale(1, 0.75)
    ctx.arc(0, 0, 0.42 * s * (1 - 0.25 * jump), 0, 6.283); ctx.set_source_rgba(0, 0, 0.05, 0.25 * alpha); ctx.fill(); ctx.restore()
    lift = jump * T.s * 0.55
    M = cairo.Matrix(R[0] * s, R[1] * s, F[0] * s, F[1] * s, px, py - lift)
    ctx.save(); ctx.transform(M)
    # feet
    for side in (-1, 1):
        v = 0.2 * math.sin(run + (0 if side > 0 else math.pi)) * run_amt
        rrect(ctx, side * 0.14 - 0.065, v - 0.13, 0.13, 0.26, 0.06)
        ctx.set_source_rgba(0.96, 0.96, 0.98, alpha); ctx.fill()
    # racket arm angle (radians, 0 = forward, + = to the right side)
    if swing <= 0:
        ang = 0.55 + 0.15 * math.sin(run) * run_amt
    elif swing <= 1:
        ang = lerp(0.55, 2.5, ease(swing))
    else:
        ang = lerp(2.5, -0.8, ease_out(swing - 1, 2))
    sh = (0.24, 0.0)
    hand = (sh[0] + math.sin(ang) * 0.5, sh[1] + math.cos(ang) * 0.5)
    tip = (hand[0] + math.sin(ang - 0.25) * 0.62, hand[1] + math.cos(ang - 0.25) * 0.62)
    neck = (hand[0] + math.sin(ang - 0.25) * 0.32, hand[1] + math.cos(ang - 0.25) * 0.32)
    head_c = ((neck[0] + tip[0]) / 2, (neck[1] + tip[1]) / 2)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    # left arm
    ctx.set_source_rgba(*kit.skin, alpha); ctx.set_line_width(0.1)
    ctx.move_to(-0.24, 0); ctx.line_to(-0.3, 0.34); ctx.stroke()
    # body (shoulders)
    ctx.save(); ctx.scale(1, 0.55); ctx.arc(0, 0, 0.3, 0, 6.283); ctx.restore()
    ctx.set_source_rgba(*kit.shirt, alpha); ctx.fill()
    ctx.save(); ctx.scale(1, 0.55); ctx.arc(0, 0, 0.3, 0.15, math.pi - 0.15); ctx.restore()
    ctx.set_source_rgba(*kit.trim, alpha); ctx.set_line_width(0.04); ctx.stroke()
    # racket arm + racket
    ctx.set_source_rgba(*kit.skin, alpha); ctx.set_line_width(0.1)
    ctx.move_to(*sh); ctx.line_to(*hand); ctx.stroke()
    ctx.set_source_rgba(0.15, 0.15, 0.2, alpha); ctx.set_line_width(0.035)
    ctx.move_to(*hand); ctx.line_to(*neck); ctx.stroke()
    ctx.save(); ctx.translate(*head_c); ctx.rotate(-(ang - 0.25)); ctx.scale(0.12, 0.16)
    ctx.arc(0, 0, 1, 0, 6.283); ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.35 * alpha); ctx.fill_preserve()
    ctx.set_source_rgba(*kit.trim, alpha); ctx.set_line_width(0.03); ctx.stroke()
    # head: skin with hair cap (face toward forward)
    ctx.arc(0, 0.03, 0.12, 0, 6.283); ctx.set_source_rgba(*kit.skin, alpha); ctx.fill()
    ctx.arc(0, -0.01, 0.118, 0, 6.283); ctx.set_source_rgba(*kit.hair, alpha); ctx.fill()
    if kit.band:
        ctx.arc(0, -0.01, 0.12, 0.3, math.pi - 0.3); ctx.set_source_rgba(*kit.band, alpha); ctx.set_line_width(0.035); ctx.stroke()
    ctx.restore()

def shuttle_top(ctx, T, pos, vel, size=1.0, trail=None, alpha=1.0, glow=False):
    x, y, z = pos
    s = T.s
    if trail:
        pts = [T.p(a, c, b) for a, b, c in trail]
        for i in range(len(pts) - 1):
            k = (i + 1) / len(pts)
            ctx.set_source_rgba(1, 1, 1, 0.55 * k * alpha); ctx.set_line_width(0.09 * s * k * size)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.move_to(*pts[i]); ctx.line_to(*pts[i + 1]); ctx.stroke()
    # floor shadow
    sx, sy = T.p(x, z)
    ctx.save(); ctx.translate(sx, sy); ctx.scale(1, 0.6)
    ctx.arc(0, 0, 0.09 * s * size, 0, 6.283); ctx.set_source_rgba(0, 0, 0.05, 0.25 * alpha / (1 + y * 0.3)); ctx.fill(); ctx.restore()
    px, py = T.p(x, z, y)
    # direction on screen
    q = T.p(x + vel[0], z + vel[2], y + vel[1])
    ang = math.atan2(q[1] - py, q[0] - px)
    k = 0.14 * s * size * (1 + 0.07 * y)
    if glow:
        rg = cairo.RadialGradient(px, py, 0, px, py, k * 3)
        rg.add_color_stop_rgba(0, 1, 1, 0.8, 0.6 * alpha); rg.add_color_stop_rgba(1, 1, 1, 0.8, 0)
        ctx.set_source(rg); ctx.arc(px, py, k * 3, 0, 6.283); ctx.fill()
    ctx.save(); ctx.translate(px, py); ctx.rotate(ang - math.pi / 2)
    # skirt trails behind the cork (cork leads in direction of travel)
    ctx.move_to(-k * 0.55, -k * 1.0); ctx.line_to(k * 0.55, -k * 1.0); ctx.line_to(k * 0.2, k * 0.15); ctx.line_to(-k * 0.2, k * 0.15); ctx.close_path()
    ctx.set_source_rgba(1, 1, 1, alpha); ctx.fill()
    ctx.set_source_rgba(0.7, 0.72, 0.8, alpha); ctx.set_line_width(max(1, k * 0.06))
    for u in (-0.3, 0, 0.3):
        ctx.move_to(u * k * 1.6, -k * 0.95); ctx.line_to(u * k * 0.5, k * 0.1)
    ctx.stroke()
    ctx.arc(0, k * 0.3, k * 0.26, 0, 6.283); ctx.set_source_rgba(*YELLOW, alpha); ctx.fill()
    ctx.restore()

def rally_top(ctx, T, rally, t, alpha=1.0, trails=False):
    objs = []
    for who, kit in (('A', KIT_A), ('B', KIT_B)):
        base, ph, ra, sw, jp = rally.player(who, t)
        yaw = 0.0 if who == 'B' else math.pi
        tr = None
        if trails:
            tr = [rally.player(who, t - k * 0.04)[0] for k in range(12)]
        objs.append((base[1], lambda b=base, y=yaw, k=kit, p=ph, r=ra, s=sw, j=jp, tr=tr:
                     player_top(ctx, T, b, y, k, p, r, s, j, alpha, tr)))
    objs.sort(key=lambda o: o[0])
    sp, sv = rally.shuttle(t)
    # players behind net first (far = negative z), shuttle last
    for zz, fn in objs:
        fn()
    shuttle_top(ctx, T, sp, sv, 1.6, rally.trail(t, 8, 0.025), alpha)
    return sp

# ---------------------------------------------------------------- flat side-view athlete
def athlete_side(ctx, J, ox, oy, s, kit, alpha=1.0, flip=False):
    """orthographic side view: screen x = world x, y = -world y. Painter by z."""
    def P(k):
        v = J[k] if isinstance(k, str) else k
        return (ox + (-v[0] if flip else v[0]) * s, oy - v[1] * s)
    def limb(a, b, w, col):
        A, B = P(a), P(b)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w * s)
        ctx.set_source_rgba(*col, alpha); ctx.move_to(*A); ctx.line_to(*B); ctx.stroke()
    shade = lambda c: tuple(x * 0.78 for x in c)
    # ground shadow
    fx = (J['foot_l'][0] + J['foot_r'][0]) / 2
    ctx.save(); ctx.translate(*P((fx, 0, 0))); ctx.scale(1, 0.18)
    ctx.arc(0, 0, 0.5 * s, 0, 6.283); ctx.set_source_rgba(0, 0, 0.05, 0.22 * alpha); ctx.fill(); ctx.restore()
    far = 'l' if J['sh_l'][2] < J['sh_r'][2] else 'r'
    near = 'r' if far == 'l' else 'l'
    def leg(sd, dark):
        f = (lambda c: shade(c)) if dark else (lambda c: c)
        limb('hip_' + sd, 'knee_' + sd, 0.16, f(kit.skin))
        limb('knee_' + sd, 'foot_' + sd, 0.12, f(kit.skin))
        ft = J['foot_' + sd]
        limb(ft, (ft[0] + 0.12, ft[1], ft[2]), 0.11, f((0.95, 0.95, 0.97)))
    def arm(sd, dark):
        f = (lambda c: shade(c)) if dark else (lambda c: c)
        limb('sh_' + sd, 'el_' + sd, 0.1, f(kit.shirt))
        limb('el_' + sd, 'hand_' + sd, 0.08, f(kit.skin))
    def racket():
        limb('hand_r', 'rk_neck', 0.03, (0.15, 0.15, 0.2))
        A, B = P('rk_neck'), P('rk_tip')
        cx, cy = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
        ang = math.atan2(B[1] - A[1], B[0] - A[0])
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(ang); ctx.scale(0.16 * s, 0.11 * s)
        ctx.arc(0, 0, 1, 0, 6.283); ctx.restore()
        ctx.set_source_rgba(1, 1, 1, 0.4 * alpha); ctx.fill_preserve()
        ctx.set_source_rgba(*kit.trim, alpha); ctx.set_line_width(0.03 * s); ctx.stroke()
    leg(far, True)
    arm(far, True)
    if far == 'r':
        racket()
    leg(near, False)
    # shorts + torso
    limb('pelvis', 'chest', 0.32, kit.shirt)
    limb((J['pelvis'][0], J['pelvis'][1] + 0.02, 0), (J['pelvis'][0], J['pelvis'][1] - 0.1, 0), 0.34, kit.shorts)
    limb('chest', 'neck', 0.26, kit.shirt)
    limb('neck', 'head', 0.09, kit.skin)
    hc = P('head')
    ctx.arc(hc[0], hc[1], 0.12 * s, 0, 6.283); ctx.set_source_rgba(*kit.skin, alpha); ctx.fill()
    d = -1 if flip else 1
    fwd = J['head'][0] - J['neck'][0]
    ctx.arc(hc[0] - d * 0.02 * s, hc[1] - 0.025 * s, 0.118 * s, math.pi * 0.95, math.pi * 2.05)
    ctx.set_source_rgba(*kit.hair, alpha); ctx.fill()
    if kit.band:
        ctx.set_source_rgba(*kit.band, alpha); ctx.set_line_width(0.035 * s)
        ctx.move_to(hc[0] - 0.12 * s, hc[1] - 0.02 * s); ctx.line_to(hc[0] + 0.12 * s, hc[1] - 0.02 * s); ctx.stroke()
    # trim stripe on shirt
    limb('chest', 'pelvis', 0.05, kit.trim)
    if near == 'r':
        racket()
    arm(near, False)

# ---------------------------------------------------------------- flat stadium illustration
def stadium(ctx, cx, cy, w, t, base=PURPLE, beams=True, alpha=1.0, crowd_seed=3):
    h = w * 0.42
    if beams:
        cols = [(1, 0.4, 0.7), (0.5, 0.6, 1), (0.6, 1, 0.9), (1, 0.85, 0.4)]
        for i in range(8):
            ang = -math.pi / 2 + (i - 3.5) * 0.22 + 0.12 * math.sin(t * 0.8 + i)
            x0 = cx + (i - 3.5) * w * 0.1
            y0 = cy - h * 0.2
            L = h * 2.6
            ctx.move_to(x0, y0)
            ctx.line_to(x0 + math.cos(ang - 0.05) * L, y0 + math.sin(ang - 0.05) * L)
            ctx.line_to(x0 + math.cos(ang + 0.05) * L, y0 + math.sin(ang + 0.05) * L)
            ctx.close_path(); ctx.set_source_rgba(*cols[i % 4], 0.22 * alpha); ctx.fill()
    # bowl
    ctx.save(); ctx.translate(cx, cy); ctx.scale(1, 0.42)
    ctx.arc(0, 30, w / 2, 0, 6.283); ctx.set_source_rgba(*vlerp(base, (0, 0, 0), 0.35), alpha); ctx.fill()
    ctx.arc(0, 0, w / 2, 0, 6.283); ctx.set_source_rgba(*vlerp(base, WHITE, 0.15), alpha); ctx.fill()
    ctx.arc(0, 0, w * 0.43, 0, 6.283); ctx.set_source_rgba(*vlerp(base, (0, 0, 0), 0.5), alpha); ctx.fill()
    rr = random.Random(crowd_seed)
    for i in range(260):
        a = rr.uniform(0, 6.283); r = rr.uniform(w * 0.3, w * 0.42)
        on = 0.5 + 0.5 * math.sin(t * 6 + i)
        ctx.arc(math.cos(a) * r, math.sin(a) * r, 5 + 2 * on, 0, 6.283)
        ctx.set_source_rgba(*rr.choice([(1, 0.9, 0.5), (1, 0.5, 0.8), (0.6, 0.8, 1), (1, 1, 1)]), (0.5 + 0.5 * on) * alpha); ctx.fill()
    ctx.restore()
    # court in the middle
    ctx.save(); ctx.translate(cx, cy); ctx.scale(1, 0.42)
    rrect(ctx, -w * 0.17, -w * 0.25, w * 0.34, w * 0.5, 10); ctx.restore()
    ctx.set_source_rgba(*COURT, alpha); ctx.fill()
    ctx.save(); ctx.translate(cx, cy); ctx.scale(1, 0.42)
    ctx.rectangle(-w * 0.15, -w * 0.23, w * 0.3, w * 0.46); ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.8 * alpha); ctx.set_line_width(3); ctx.stroke()
    ctx.move_to(cx - w * 0.15, cy); ctx.line_to(cx + w * 0.15, cy); ctx.stroke()

# ---------------------------------------------------------------- icons (flat)
def icon_circle(ctx, kind, cx, cy, r, a, t, col=BRAND):
    ctx.save()
    ctx.arc(cx, cy + 8, r, 0, 6.283); ctx.set_source_rgba(0, 0, 0.05, 0.25 * a); ctx.fill()
    ctx.arc(cx, cy, r, 0, 6.283); ctx.set_source_rgba(*CREAM, a); ctx.fill()
    ctx.restore()
    # reuse the engine icons but recoloured: draw dark glyphs on cream
    ctx.save(); ctx.translate(cx, cy)
    s = r / 100
    ctx.set_source_rgba(*col, a); ctx.set_line_width(r * 0.1); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if kind == 'stopwatch':
        ctx.arc(0, 8 * s, 52 * s, 0, 6.283); ctx.stroke()
        ctx.rectangle(-12 * s, -64 * s, 24 * s, 16 * s); ctx.fill()
        ang = t * 4
        ctx.set_source_rgba(*RED, a); ctx.move_to(0, 8 * s); ctx.line_to(math.sin(ang) * 40 * s, 8 * s - math.cos(ang) * 40 * s); ctx.stroke()
    elif kind == 'recovery':
        rrect(ctx, -52 * s, -28 * s, 94 * s, 56 * s, 8 * s); ctx.stroke()
        ctx.rectangle(44 * s, -10 * s, 12 * s, 20 * s); ctx.fill()
        lvl = 0.3 + 0.6 * ((t * 0.6) % 1)
        ctx.set_source_rgba(*GREEN, a); ctx.rectangle(-42 * s, -18 * s, 74 * s * lvl, 36 * s); ctx.fill()
    elif kind == 'crowd':
        for i, (x, y, rr_) in enumerate(((-40, 12, 18), (40, 12, 18), (0, -2, 23))):
            yy = y * s - abs(math.sin(t * 5 + i)) * 8 * s
            ctx.set_source_rgba(*(col if i == 2 else vlerp(col, WHITE, 0.35)), a)
            ctx.arc(x * s, yy - rr_ * s, rr_ * 0.65 * s, 0, 6.283); ctx.fill()
            ctx.arc(x * s, yy + rr_ * 1.3 * s, rr_ * 1.1 * s, math.pi, 2 * math.pi); ctx.fill()
    elif kind == 'tv':
        rrect(ctx, -58 * s, -40 * s, 116 * s, 78 * s, 10 * s); ctx.stroke()
        ctx.move_to(-22 * s, 56 * s); ctx.line_to(22 * s, 56 * s); ctx.stroke()
        ctx.set_source_rgba(*RED, a * (0.5 + 0.5 * math.sin(t * 6))); ctx.arc(38 * s, -24 * s, 8 * s, 0, 6.283); ctx.fill()
        ctx.set_source_rgba(*col, a); ctx.move_to(-12 * s, -18 * s); ctx.line_to(18 * s, 0); ctx.line_to(-12 * s, 18 * s); ctx.close_path(); ctx.fill()
    elif kind == 'calendar':
        rrect(ctx, -55 * s, -45 * s, 110 * s, 100 * s, 12 * s); ctx.stroke()
        ctx.set_source_rgba(*RED, a); ctx.rectangle(-55 * s, -45 * s, 110 * s, 28 * s); ctx.fill()
    ctx.restore()

def check(ctx, cx, cy, r, prog, col=GREEN, alpha=1.0):
    if prog <= 0:
        return
    ctx.save()
    ctx.arc(cx, cy, r, 0, 6.283); ctx.set_source_rgba(*col, alpha * clamp(prog * 3)); ctx.fill()
    p = clamp((prog - 0.2) / 0.8)
    pts = [(-0.42, 0.02), (-0.12, 0.3), (0.45, -0.32)]
    ctx.set_line_width(r * 0.22); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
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

def cross_mark(ctx, cx, cy, r, prog, alpha=1.0):
    if prog <= 0:
        return
    ctx.save(); ctx.translate(cx, cy); s = ease_out_back(clamp(prog), 2)
    ctx.scale(s, s)
    ctx.arc(0, 0, r, 0, 6.283); ctx.set_source_rgba(*RED, alpha); ctx.fill()
    ctx.set_line_width(r * 0.22); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.move_to(-r * 0.4, -r * 0.4); ctx.line_to(r * 0.4, r * 0.4); ctx.move_to(r * 0.4, -r * 0.4); ctx.line_to(-r * 0.4, r * 0.4); ctx.stroke()
    ctx.restore()
