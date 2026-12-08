"""Flat 2D versions of the seven scenes. They inherit timings, rallies and SFX events from scenes.py
and only replace render()."""
import math, random
import numpy as np
import cairo
import scenes as SC
from scenes import NAME_A, NAME_B, ScoreTrack, Multi, build_rally, morph_digits, hook_rally
from engine import (W, H, clamp, lerp, ease, ease_out, ease_out_back, seg, vlerp, rrect, Rally,
                    athlete_joints, KIT_A, KIT_B)
from flat import *

def subtle_dim(ctx, a):
    if a > 0:
        ctx.set_source_rgba(0.02, 0.03, 0.1, a); ctx.paint()

# ------------------------------------------------------------------ hook shot (shared by S1 start and S7 loop end)
HOOK_OX, HOOK_OY, HOOK_S = 400, 1330, 330

def hook_joints(rt):
    if rt < 0.9:
        sw = 0.0
    elif rt < 1.23:
        sw = seg(rt, 0.9, 1.23)
    else:
        sw = 1 + seg(rt, 1.23, 1.70)
    jump = 0.5 * math.sin(math.pi * seg(rt, 0.95, 1.75))
    return athlete_joints((0, 0), math.pi / 2, swing=sw, jump=jump, crouch=0.35 * (1 - seg(rt, 0.8, 1.0)),
                          run=rt * 3, run_amt=0.0)

def shuttle_front(ctx, x, y, r, alpha=1.0):
    """shuttle seen head-on (cork towards camera)"""
    ctx.save(); ctx.translate(x, y)
    ctx.arc(0, r * 0.08, r, 0, 6.283); ctx.set_source_rgba(0, 0, 0.05, 0.25 * alpha); ctx.fill()
    ctx.arc(0, 0, r, 0, 6.283); ctx.set_source_rgba(1, 1, 1, alpha); ctx.fill()
    ctx.set_source_rgba(0.72, 0.75, 0.85, alpha); ctx.set_line_width(max(1, r * 0.03))
    for i in range(16):
        a = i * math.pi / 8
        ctx.move_to(math.cos(a) * r * 0.32, math.sin(a) * r * 0.32); ctx.line_to(math.cos(a) * r * 0.97, math.sin(a) * r * 0.97)
    ctx.stroke()
    ctx.arc(0, 0, r * 0.97, 0, 6.283); ctx.set_source_rgba(*BRAND, alpha); ctx.set_line_width(max(1.5, r * 0.04)); ctx.stroke()
    ctx.arc(0, 0, r * 0.3, 0, 6.283); ctx.set_source_rgba(*YELLOW, alpha); ctx.fill()
    ctx.arc(0, 0, r * 0.3, 0, 6.283); ctx.set_source_rgba(*RED, alpha); ctx.set_line_width(r * 0.05); ctx.stroke()
    ctx.restore()

def hook_frame(ctx, rt, t, title_alpha_t=None):
    rays_bg(ctx, t, NAVY, BRAND, alpha=0.5, cy=1000)
    stadium(ctx, W / 2, 1580, 1500, t, PURPLE)
    J = hook_joints(rt)
    athlete_side(ctx, J, HOOK_OX, HOOK_OY, HOOK_S, KIT_B)
    Jc = hook_joints(1.35)
    tip = (HOOK_OX + (Jc['rk_tip'][0] + Jc['rk_neck'][0]) / 2 * HOOK_S, HOOK_OY - (Jc['rk_tip'][1] + Jc['rk_neck'][1]) / 2 * HOOK_S)
    if rt < 1.35:
        # incoming high clear from the top right
        u = seg(rt, 0.3, 1.35)
        x = lerp(W + 120, tip[0], u)
        y = lerp(120, tip[1], u) - 300 * math.sin(math.pi * u) * 0.3
        ang = math.atan2(tip[1] - 120, tip[0] - W - 120)
        ctx.save(); ctx.translate(x, y); ctx.rotate(ang - math.pi / 2)
        mini_shuttle(ctx, 0, 0, 60, WHITE); ctx.restore()
    else:
        u = seg(rt, 1.35, 1.97)
        k = u ** 2.2
        x = lerp(tip[0], W / 2, ease_out(u, 2))
        y = lerp(tip[1], 820, ease_out(u, 2))
        r = lerp(22, 900, k)
        # speed lines
        ctx.save(); ctx.set_source_rgba(1, 1, 1, 0.5 * u)
        rr = random.Random(int(rt * 30))
        for i in range(28):
            a = rr.uniform(0, 6.283); d0 = r * 1.1 + rr.uniform(0, 300)
            ctx.move_to(x + math.cos(a) * d0, y + math.sin(a) * d0)
            ctx.line_to(x + math.cos(a) * (d0 + 260), y + math.sin(a) * (d0 + 260))
        ctx.set_line_width(6); ctx.stroke(); ctx.restore()
        shuttle_front(ctx, x, y, r)

# ------------------------------------------------------------------ S1
class F1(SC.S1):
    def render(self, ctx, t):
        c1, c2 = self.c(1), self.c(2)
        imp = self.impact
        if t < imp:
            hook_frame(ctx, self.T0 + t * self.slow, t)
            sign(ctx, ['BADMINTON', 'BAKAL BERUBAH!'], W / 2, 420, t, 0.25, 'yellow', 74, posts=True)
            flash = seg(t, imp - 0.1, imp)
            if flash > 0:
                ctx.set_source_rgba(1, 1, 1, flash); ctx.paint()
            return
        u = t - imp
        if t < c1:
            lanes_bg(ctx, t, NAVY, 220)
            brand_pill(ctx)
            sign(ctx, ['BADMINTON', 'BAKAL BERUBAH!'], W / 2, 450, t, imp + 0.05, 'yellow', 70, posts=False)
            # scoreboard
            a, sc = appear(t, imp + 0.1)
            sc = max(sc, 0.02)
            ctx.save(); ctx.translate(W / 2, 930); ctx.scale(sc, sc)
            rrect(ctx, -430, -250 + 14, 860, 500, 34); ctx.set_source_rgba(0, 0, 0.05, 0.3); ctx.fill()
            rrect(ctx, -430, -250, 860, 500, 34); ctx.set_source_rgba(*INK, a); ctx.fill()
            rrect(ctx, -412, -232, 824, 464, 24); ctx.set_source_rgba(*YELLOW, a); ctx.set_line_width(6); ctx.stroke()
            txt(ctx, 'MATA SE-SET', 0, -195, 36, YELLOW, alpha=a)
            ctx.restore()
            morph_digits(ctx, '21', '15', W / 2, 960, seg(u, 0.7, 1.9), 0.72, WHITE, YELLOW)
            pill(ctx, 'DARI 21 KE 15 MATA', W / 2, 1250, t, imp + 2.0, RED, WHITE, 46)
            ctx.set_source_rgba(1, 1, 1, 1 - seg(u, 0, 0.3)); ctx.paint()
            return
        if t < c2:
            fill(ctx, RED)
            rays_bg(ctx, t, RED, (1, 0.4, 0.4), alpha=0.25, cy=850)
            brand_pill(ctx, y=215)
            stadium(ctx, W / 2, 820, 980, t, PURPLE)
            sign(ctx, ['Bermula 2027'], W / 2, 470, t, c1 + 0.1, 'green', 76, arrow='down', posts=True)
            info_card(ctx, 70, 1010, 940, ('4', 'JAN 2027'), 'Format 3 × 15 bermula', 'Sistem pemarkahan baharu BWF', t, c1 + 0.8)
            info_card(ctx, 70, 1150, 940, ('21', 'MATA'), 'Sistem lama ditamatkan', 'Format 3 × 21 diganti', t, c1 + 1.6, badge_col=CREAM)
            tag_bar(ctx, 'PENTING', 'Antara perubahan terbesar', W / 2, 1300, t, c1 + 3.4, INK)
            wipe(ctx, t, c1 - 0.18, YELLOW)
            return
        uu = t - c2
        fill(ctx, SIGN_G)
        rr = 0.35 * math.sin(uu * 0.4) - 0.2
        sc = lerp(46, 70, ease(seg(uu, 0, self.dur - c2)))
        T = Top(W / 2, 1000, sc, rr)
        court_top(ctx, T)
        for who, kit, base in (('A', KIT_A, (0.6, 4.0)), ('B', KIT_B, (-0.4, -4.0))):
            player_top(ctx, T, base, math.pi if who == 'A' else 0, kit, run=uu * 3, run_amt=0.1)
        brand_pill(ctx)
        sign(ctx, ['Apa yang', 'berubah?'], W / 2, 520, t, c2 + 0.1, 'blue', 84, arrow='down', posts=True)
        wipe(ctx, t, c2 - 0.18, YELLOW)
        wipe(ctx, t, self.dur - 0.2, YELLOW)

# ------------------------------------------------------------------ S2
class F2(SC.S2):
    def render(self, ctx, t):
        c = self.c
        if t < c(1):
            lanes_bg(ctx, t, BRAND, 140)
            brand_pill(ctx)
            sign(ctx, ['FORMAT BAHARU BWF'], W / 2, 400, t, 0.12, 'green', 64)
            big_number(ctx, '3 × 15', W / 2, 640, 250, YELLOW, t, 0.45)
            pill(ctx, 'Terbaik 3 set  •  15 mata', W / 2, 830, t, c(0) + 1.6, CREAM, INK, 44)
            info_card(ctx, 70, 960, 940, ('25', 'APR 2026'), 'Diluluskan BWF', 'Keputusan rasmi BWF', t, c(0) + 4.2)
            info_card(ctx, 70, 1110, 940, ('4', 'JAN 2027'), 'Mula berkuat kuasa', 'Semua set dimainkan hingga 15', t, c(0) + 6.6)
            wipe(ctx, t, -0.18)
            return
        if t < c(3):
            new_on = seg(t, c(2), c(2) + 0.4)
            for side in (0, 1):
                ctx.save(); ctx.rectangle(side * W / 2, 0, W / 2, H); ctx.clip()
                base = (0.30, 0.33, 0.42) if side == 0 else vlerp((0.22, 0.24, 0.3), YELLOW, new_on)
                fill(ctx, base)
                T = Top(W * (0.25 + 0.5 * side), 830, 40)
                court_top(ctx, T, alpha=1.0 if side == 0 else lerp(0.35, 1, new_on))
                ctx.restore()
            ctx.set_source_rgb(*WHITE); ctx.rectangle(W / 2 - 4, 0, 8, H); ctx.fill()
            pill(ctx, 'LAMA', W * 0.25, 255, t, c(1), CREAM, INK, 40)
            txt(ctx, '3 × 21', W * 0.25, 350, 84, WHITE, alpha=appear(t, c(1) + 0.2)[0], scale=appear(t, c(1) + 0.2)[1])
            pill(ctx, 'BAHARU', W * 0.75, 255, t, c(2), INK, YELLOW, 40)
            txt(ctx, '3 × 15', W * 0.75, 350, 84, INK, alpha=appear(t, c(2) + 0.15)[0], scale=appear(t, c(2) + 0.15)[1])
            for side, (win, rest) in enumerate((('21', '11'), ('15', '8'))):
                cx = W * (0.25 + 0.5 * side)
                t0 = c(1) + 1.2 if side == 0 else c(2) + 0.4
                for j, (lab, val, tj) in enumerate((('MENANG', win, t0), ('REHAT', rest, t0 + (2.0 if side == 0 else 1.6)))):
                    a, sc = appear(t, tj)
                    if a <= 0:
                        continue
                    x = cx + (j - 0.5) * 240
                    ctx.save(); ctx.translate(x, 1190); ctx.scale(sc, sc)
                    rrect(ctx, -110, -95 + 10, 220, 190, 22); ctx.set_source_rgba(0, 0, 0.05, 0.25 * a); ctx.fill()
                    rrect(ctx, -110, -95, 220, 190, 22); ctx.set_source_rgba(*(INK if side else CREAM), a); ctx.fill()
                    txt(ctx, lab, 0, -55, 30, YELLOW if side else GREY, alpha=a)
                    txt(ctx, val, 0, 25, 100, YELLOW if side else INK, alpha=a)
                    ctx.restore()
            sign(ctx, ['21 MATA  →  15 MATA'], W / 2, 480, t, c(2) + 2.0, 'blue', 48)
            wipe(ctx, t, c(1) - 0.18, YELLOW)
            return
        if t < c(4):
            lanes_bg(ctx, t, SKY, 90, density=0.5)
            T = Top(W / 2, 1000, 64)
            court_top(ctx, T)
            rally_top(ctx, T, Multi(self.rallyB).at(t), t)
            (sa, sb), prev, since = self.score3.at(t)
            score_card(ctx, W / 2, 300, sa, sb, since, prev, scale=0.62)
            pill(ctx, '1 RALI = 1 MATA', W / 2, 470, t, c(3) + 0.1, YELLOW, INK, 52)
            wipe(ctx, t, c(3) - 0.18, YELLOW)
            return
        if t < c(5):
            lanes_bg(ctx, t, NAVY, 120)
            brand_pill(ctx)
            sign(ctx, ['MASIH PERLU', 'MENANG 2 SET'], W / 2, 450, t, c(4) + 0.05, 'yellow', 64)
            for i in range(3):
                cx = W / 2 + (i - 1) * 250
                a, sc = appear(t, c(4) + 0.4 + i * 0.15)
                if a <= 0:
                    continue
                ctx.save(); ctx.translate(cx, 720); ctx.scale(sc, sc)
                rrect(ctx, -105, -105 + 10, 210, 210, 28); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
                rrect(ctx, -105, -105, 210, 210, 28); ctx.set_source_rgba(*CREAM, a); ctx.fill()
                txt(ctx, f'SET {i + 1}', 0, -70, 32, INK, alpha=a)
                ctx.restore()
                if i < 2:
                    check(ctx, cx, 740, 56, seg(t, c(4) + 0.6 + i * 0.25, c(4) + 1.2 + i * 0.25))
                else:
                    txt(ctx, '?', cx, 745, 90, GREY, alpha=a)
            t1 = c(4) + 2.6
            a, sc = appear(t, t1)
            if a > 0:
                ctx.save(); ctx.translate(W / 2, 1000); ctx.scale(sc, sc)
                rrect(ctx, -420, -130 + 12, 840, 260, 30); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
                rrect(ctx, -420, -130, 840, 260, 30); ctx.set_source_rgba(*BRAND, a); ctx.fill()
                txt(ctx, 'REHAT PADA', -190, -80, 34, (0.8, 0.85, 1), alpha=a)
                p = seg(t, t1 + 0.6, t1 + 1.4)
                txt(ctx, '11', -280, 20, 120, WHITE, alpha=a * (1 - 0.6 * p))
                if p > 0:
                    ctx.set_source_rgba(*RED, a); ctx.set_line_width(12)
                    ctx.move_to(-350, 20); ctx.line_to(lerp(-350, -210, p), 20); ctx.stroke()
                draw_arrow_icon(ctx, -110, 20, 70, 'right', YELLOW)
                txt(ctx, '8', 20, 20, 150, YELLOW, alpha=a * p, scale=0.6 + 0.4 * ease_out_back(p))
                txt(ctx, 'MATA', 20, 105, 30, WHITE, alpha=a * p)
                # 60 s ring inside the card
                t2 = c(4) + 4.0
                q = seg(t, t2, t2 + 0.3)
                ctx.arc(270, 10, 95, 0, 6.283); ctx.set_source_rgba(*NAVY, a * q); ctx.fill()
                ctx.set_line_width(14); ctx.set_source_rgba(*YELLOW, a * q)
                ctx.arc(270, 10, 95, -math.pi / 2, -math.pi / 2 + 6.283 * seg(t, t2, t2 + 1.8)); ctx.stroke()
                txt(ctx, '60', 270, -5, 70, WHITE, alpha=a * q)
                txt(ctx, 'SAAT', 270, 50, 26, YELLOW, alpha=a * q)
                ctx.restore()
            wipe(ctx, t, c(4) - 0.18, YELLOW)
            return
        fill(ctx, SIGN_G)
        T = Top(W / 2, 830, 42)
        court_top(ctx, T)
        p = ease(seg(t, c(5) + 1.4, c(5) + 3.4))
        for who, kit, z0 in (('A', KIT_A, 3.6), ('B', KIT_B, -3.6)):
            z = lerp(z0, -z0, p)
            x = (1.8 if who == 'A' else -1.8) * math.sin(p * math.pi) + 0.3 * (1 if who == 'A' else -1)
            yaw = math.pi if (z > 0) == (p < 0.5 or True) and z > 0 else 0.0
            yaw = math.pi if z > 0 else 0.0
            player_top(ctx, T, (x, z), yaw, kit, run=t * 9, run_amt=math.sin(p * math.pi))
        for sg, col in ((1, YELLOW), (-1, SKY)):
            pts = [T.p(sg * 2.4 + sg * 0.9 * math.sin(math.pi * q), sg * 4.0 * (1 - 2 * q)) for q in np.linspace(0, 1, 16)]
            E_arrow(ctx, pts, seg(t, c(5) + 1.3, c(5) + 3.0), col)
        sign(ctx, ['SET PENENTUAN'], W / 2, 330, t, c(5) + 0.05, 'yellow', 62)
        score_card(ctx, W / 2, 500, 8, 5, scale=0.5 * appear(t, c(5) + 0.4)[1], alpha=appear(t, c(5) + 0.4)[0])
        pill(ctx, 'Tukar gelanggang pada 8', W / 2, 1150, t, c(5) + 1.6, YELLOW, INK, 44)
        tag_bar(ctx, 'KEKAL', 'Rehat antara set: 2 minit', W / 2, 1260, t, c(5) + 4.4, INK, 38)
        wipe(ctx, t, c(5) - 0.18, YELLOW)

def E_arrow(ctx, pts, prog, col, width=12):
    import engine
    engine.arrow(ctx, pts, prog, col, width, 1.0, 34)

# ------------------------------------------------------------------ S3
class F3(SC.S3):
    def render(self, ctx, t):
        c = self.c
        if t < c(6):
            fz = self.freeze1 - self.freeze0
            frozen = self.freeze0 <= t < self.freeze1
            rt = self.freeze0 if frozen else (t if t < self.freeze0 else t - fz)
            lanes_bg(ctx, t, SKY, 90, density=0.5)
            T = Top(W / 2, 1010, 64, 0.0)
            court_top(ctx, T)
            sp = rally_top(ctx, T, self.m1.at(rt), rt)
            (sa, sb), prev, since = self.score1.at(t)
            win = 0 if (sa, sb) == (16, 14) else None
            warn = 0 if (sa, sb) == (15, 14) else None
            if frozen:
                u = t - self.freeze0
                subtle_dim(ctx, 0.55 * seg(u, 0, 0.2))
                px, py = T.p(sp[0], sp[2], sp[1])
                ctx.set_source_rgba(*YELLOW, 1 - (u * 1.5 % 1)); ctx.set_line_width(7)
                ctx.arc(px, py, 30 + 70 * (u * 1.5 % 1), 0, 6.283); ctx.stroke()
                sign(ctx, ['14–14', 'SIAPA MENANG?'], W / 2, 520, t, self.freeze0 + 0.05, 'yellow', 74, big=0)
                pill(ctx, f'{NAME_A}?', W * 0.3, 860, t, self.freeze0 + 0.3, KIT_A.shirt, WHITE, 52)
                pill(ctx, f'{NAME_B}?', W * 0.7, 860, t, self.freeze0 + 0.45, CREAM, BRAND, 52)
                ctx.set_source_rgba(*YELLOW, 1); rrect(ctx, 140, 980, (W - 280) * (1 - seg(u, 0, fz)), 16, 8); ctx.fill()
                txt(ctx, 'JEDA SEKEJAP — CUBA TEKA!', W / 2, 1040, 34, WHITE, alpha=0.6 + 0.4 * math.sin(u * 8))
                return
            score_card(ctx, W / 2, 330, sa, sb, since, prev, win=win, warn=warn, scale=0.8)
            if t >= self.freeze1 and t < c(4) - 0.2:
                pill(ctx, 'PERLU DAHULUI 2 MATA', W / 2, 520, t, self.freeze1 + 0.05, INK, YELLOW, 44)
            if c(4) <= t < c(5):
                pill(ctx, '15–14: BELUM CUKUP', W / 2, 520, t, c(4) + 0.15, YELLOW, INK, 46, out=c(5) - 0.15)
            if t >= c(5):
                sign(ctx, ['MENANG!'], W / 2, 640, t, c(5) + 0.15, 'green', 110)
                pill(ctx, '16–14  •  Beza 2 mata', W / 2, 800, t, c(5) + 0.5, CREAM, INK, 44)
                if t < c(5) + 1.6:
                    SC.confetti(ctx, t - c(5) - 0.1)
            if t < 0.2:
                wipe(ctx, t, -0.18, YELLOW)
            return
        if t < c(8):
            lanes_bg(ctx, t, NAVY, 160)
            sign(ctx, ['Tiada had?'], W / 2, 380, t, c(6) + 0.1, 'blue', 72, out=c(7) - 0.2)
            n = min(5, int(seg(t, c(6) + 0.6, c(6) + 0.6 + 5 * 0.42) * 5.0001))
            sc_ = 15 + n
            score_card(ctx, W / 2, 640, sc_, sc_, (t - c(6) - 0.6) % 0.42, (sc_ - 1, sc_ - 1), scale=0.8)
            for i, v in enumerate(range(15, 22)):
                xx = W / 2 + (i - 3) * 118
                on = v <= sc_
                cap = v == 21
                a, s_ = appear(t, c(6) + 0.2 + i * 0.05)
                ctx.save(); ctx.translate(xx, 930); ctx.scale(s_, s_)
                rrect(ctx, -50, -50 + 8, 100, 100, 20); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
                rrect(ctx, -50, -50, 100, 100, 20)
                ctx.set_source_rgba(*(YELLOW if cap else (SKY if on else (0.25, 0.28, 0.42))), a); ctx.fill()
                txt(ctx, str(v), 0, 0, 46, INK if (on or cap) else WHITE, alpha=a)
                ctx.restore()
            if t >= c(7):
                sign(ctx, ['MAKSIMUM 21 MATA'], W / 2, 1150, t, c(7) + 0.2, 'yellow', 64)
            wipe(ctx, t, c(6) - 0.18, YELLOW)
            return
        lanes_bg(ctx, t, SKY, 90, density=0.5)
        T = Top(W / 2, 1010, 64)
        court_top(ctx, T)
        rally_top(ctx, T, self.m2.at(t), t)
        done = t >= c(8) + 2.2
        sa = 21 if done else 20
        score_card(ctx, W / 2, 330, sa, 20, t - c(8) - 2.2, (20, 20), win=0 if done else None, scale=0.8)
        if not done:
            pill(ctx, '20–20: MATA SETERUSNYA MENANG', W / 2, 520, t, c(8) + 0.1, YELLOW, INK, 40)
        else:
            sign(ctx, ['MENANG!'], W / 2, 640, t, c(8) + 2.3, 'green', 110)
            pill(ctx, 'Mata ke-21 menentukan', W / 2, 800, t, c(8) + 2.6, CREAM, INK, 44)
            if t < c(8) + 3.8:
                SC.confetti(ctx, t - c(8) - 2.2)
        wipe(ctx, t, c(8) - 0.18, YELLOW)

# ------------------------------------------------------------------ S4
class F4(SC.S4):
    def render(self, ctx, t):
        c = self.c
        if t < c(1):
            rays_bg(ctx, t, NAVY, BRAND, alpha=0.6, cy=1000)
            # heart-rate line: calm, then a spike (pressure)
            x0, x1, yb = 90, 990, 960
            ctx.set_source_rgba(*CREAM, 1); rrect(ctx, 60, 760, 960, 400, 30); ctx.fill()
            pts = []
            for i in range(240):
                xx = lerp(x0, x1, i / 239)
                ph = (i / 239 * 3 - t * 1.4) % 1
                y = 0
                if 0.40 < ph < 0.44: y = -40
                elif 0.44 < ph < 0.48: y = 150
                elif 0.48 < ph < 0.52: y = -110
                pts.append((xx, yb + y * 0.9))
            ctx.set_line_width(9); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_source_rgba(*RED, 1)
            ctx.move_to(*pts[0]); [ctx.line_to(*p) for p in pts[1:]]; ctx.stroke()
            hb = 1 + 0.12 * max(0, math.sin(t * 8.8)) ** 6
            ctx.save(); ctx.translate(W / 2, 1260); ctx.scale(hb, hb)
            ctx.move_to(0, 40); ctx.curve_to(-120, -40, -60, -110, 0, -50); ctx.curve_to(60, -110, 120, -40, 0, 40)
            ctx.set_source_rgba(*RED, 1); ctx.fill(); ctx.restore()
            brand_pill(ctx)
            sign(ctx, ['Apa kesannya', 'kepada pemain?'], W / 2, 470, t, 0.2, 'white', 70)
            wipe(ctx, t, -0.18, YELLOW)
            return
        if t < c(3):
            lanes_bg(ctx, t, SKY, 90, density=0.5)
            T = Top(W / 2, 1010, 64)
            court_top(ctx, T)
            rally_top(ctx, T, self.m.at(t), t)
            (sa, sb), prev, since = self.score.at(t)
            score_card(ctx, W / 2, 330, sa, sb, since, prev, scale=0.8)
            tag_bar(ctx, 'DANIAL', 'lambat bermula', W / 2, 520, t, c(1) + 0.2, RED, 40, out=c(2) + 2.4)
            if t > c(2) + 2.6:
                a, off = slide(t, c(2) + 2.6, 300)
                ctx.save(); ctx.translate(off, 0)
                rrect(ctx, 60, 470, 960, 200, 24); ctx.set_source_rgba(*CREAM, a); ctx.fill()
                for i, (nm, v, col) in enumerate(((NAME_A, sa, KIT_A.shirt), (NAME_B, sb, BRAND))):
                    y = 520 + i * 100
                    txt(ctx, nm, 100, y, 38, INK, 'l', alpha=a)
                    rrect(ctx, 300, y - 30, 70 * v * ease_out(a), 60, 14); ctx.set_source_rgba(*col, a); ctx.fill()
                    txt(ctx, str(v), 300 + 70 * v + 40, y, 48, INK, alpha=a)
                ctx.restore()
                if sa - sb >= 5:
                    pill(ctx, f'JURANG +{sa - sb}', W / 2, 720, t, self.pts[-1][0] + 0.1, RED, WHITE, 50)
            wipe(ctx, t, c(1) - 0.18, YELLOW)
            return
        if t < c(5):
            fill(ctx, YELLOW)
            brand_pill(ctx)
            sign(ctx, ['Pendahuluan 8–3'], W / 2, 400, t, c(3) + 0.05, 'blue', 62)
            for row, (lab, total, col, t0, note) in enumerate((('FORMAT 21 MATA', 21, GREY, c(3), 'Lawan perlu 13 lagi'),
                                                              ('FORMAT 15 MATA', 15, RED, c(4), 'Hanya 7 lagi!'))):
                y = 650 + row * 330
                a = seg(t, t0, t0 + 0.3)
                txt(ctx, lab, 110, y, 40, INK, 'l', alpha=a)
                x0, w = 110, 780
                rrect(ctx, x0, y + 40, w, 70, 35); ctx.set_source_rgba(*INK, 0.15 * a); ctx.fill()
                fw = w * 8 / total * ease_out(seg(t, t0 + 0.3, t0 + 1.1))
                if fw > 2:
                    rrect(ctx, x0, y + 40, max(70, fw), 70, 35); ctx.set_source_rgba(*col, a); ctx.fill()
                for k in range(1, total):
                    ctx.set_source_rgba(*CREAM, 0.6 * a); ctx.rectangle(x0 + w * k / total - 1.5, y + 52, 3, 46); ctx.fill()
                txt(ctx, str(total), x0 + w + 50, y + 75, 56, INK, alpha=a)
                aa, ss = appear(t, t0 + 1.2)
                txt(ctx, note, W / 2, y + 180, 58 if row else 50, RED if row else INK, alpha=aa, scale=ss)
            wipe(ctx, t, c(3) - 0.18, BRAND)
            return
        if t < c(6):
            u = t - c(5)
            fill(ctx, SIGN_G)
            T = Top(W / 2, 760, 115)
            court_top(ctx, T)
            corners = [(0.2, 4.0), (-2.0, 2.3), (0.2, 4.0), (2.0, 5.6), (0.2, 4.0), (-2.0, 5.6), (0.2, 4.0), (2.0, 2.3)]
            def pos_at(tt):
                q = clamp(tt / (len(corners) * 0.33)) * (len(corners) - 1)
                i = int(min(q, len(corners) - 2)); f = ease(q - i)
                return vlerp(corners[i], corners[i + 1], f)
            for j, cxz in enumerate(corners[1::2]):
                E_arrow(ctx, [T.p(0.2, 4.0), T.p(*cxz)], seg(u, 0.1 + j * 0.15, 0.5 + j * 0.15), YELLOW, 9)
            p = pos_at(u); p2 = pos_at(u + 0.03)
            sp = math.hypot(p2[0] - p[0], p2[1] - p[1]) / 0.03
            player_top(ctx, T, p, math.pi, KIT_A, run=u * 14, run_amt=clamp(sp / 3), trail=[pos_at(u - k * 0.035) for k in range(14)])
            sign(ctx, ['Perlu bermula', 'PANTAS'], W / 2, 420, t, c(5) + 0.05, 'yellow', 72, big=1)
            wipe(ctx, t, c(5) - 0.18, YELLOW)
            return
        u = t - c(6)
        split = 3.4
        if u < split:
            fill(ctx, RED)
            rays_bg(ctx, t, RED, (1, 0.45, 0.45), alpha=0.2, cy=1000)
            # side view at the net: A lunges, shuttle clips the tape and drops
            gy = 1250; s = 260
            ctx.set_source_rgb(*COURT); ctx.rectangle(0, gy, W, H - gy); ctx.fill()
            netx = 640
            ctx.set_source_rgb(0.85, 0.86, 0.9); ctx.rectangle(netx - 7, gy - 1.55 * s, 14, 1.55 * s); ctx.fill()
            ctx.set_source_rgba(0.08, 0.1, 0.14, 0.6); ctx.rectangle(netx - 4, gy - 1.55 * s, 8, 0.76 * s); ctx.fill()
            ctx.set_source_rgb(1, 1, 1); ctx.rectangle(netx - 10, gy - 1.55 * s - 6, 20, 14); ctx.fill()
            J = athlete_joints((0, 0), math.pi / 2, crouch=0.8, lunge=0.7, swing=clamp(u - 0.3) * 1.6 + 0.2)
            athlete_side(ctx, J, 330, gy, s, KIT_A)
            if u < 0.9:
                q = u / 0.9
                x = lerp(330 + 0.9 * s, netx - 12, q); y = gy - lerp(0.9, 1.55, q) * s - 60 * math.sin(math.pi * q)
                ang = 0.0
            else:
                q = seg(u, 0.9, 1.35)
                x = netx - 14; y = gy - 1.55 * s + (1.55 * s - 18) * q * q
                ang = math.pi / 2 * q
            ctx.save(); ctx.translate(x, y); ctx.rotate(ang - math.pi / 2); mini_shuttle(ctx, 0, 0, 44, WHITE); ctx.restore()
            cross_mark(ctx, netx, gy - 1.55 * s - 170, 90, seg(u, 1.1, 1.4))
            sign(ctx, ['Kesilapan', 'LEBIH MAHAL'], W / 2, 430, t, c(6) + 0.05, 'yellow', 72, big=1)
            pill(ctx, 'Setiap mata = 1/15 set', W / 2, 1300, t, c(6) + 1.6, CREAM, INK, 40)
            wipe(ctx, t, c(6) - 0.18, YELLOW)
            return
        uu = u - split
        lanes_bg(ctx, t, NAVY, 120)
        sign(ctx, ['Comeback lebih', 'MENCABAR'], W / 2, 420, t, c(6) + split + 0.05, 'blue', 70, big=1)
        p = seg(uu, 0.3, 1.8)
        for row, (lab, n, col, sub) in enumerate((('FORMAT 21 MATA', 13, CREAM, 'Lawan perlu 13 mata lagi'),
                                                  ('FORMAT 15 MATA', 7, RED, 'Lawan perlu 7 mata lagi'))):
            y = 700 + row * 260
            a = seg(uu, 0.2 + row * 0.6, 0.5 + row * 0.6)
            txt(ctx, lab, 110, y, 42, col, 'l', alpha=a)
            txt(ctx, sub, 110, y + 52, 32, (0.8, 0.85, 1), 'l', BODY, alpha=a)
            for i in range(13):
                on = i < n and i < p * 13.5
                cx = 140 + i * 66; cy = y + 130
                ctx.set_source_rgba(*(col if on else (0.25, 0.28, 0.42)), a)
                ctx.arc(cx, cy, 24, 0, 6.283); ctx.fill()
        pill(ctx, 'Ruang untuk bangkit lebih kecil', W / 2, 1270, t, c(6) + split + 2.2, YELLOW, INK, 40)
        wipe(ctx, t, c(6) + split - 0.18, YELLOW)

# ------------------------------------------------------------------ S5
class F5(SC.S5):
    def render(self, ctx, t):
        c = self.c
        if t < c(4):
            lanes_bg(ctx, t, BRAND, 100, density=0.6)
            brand_pill(ctx)
            sign(ctx, ['Mata minimum', 'menang 2 set terus'], W / 2, 430, t, c(0) + 0.1, 'yellow', 58)
            x0, ppm = 110, 16.5
            def bar(y, val, segs, a):
                x = x0; rem = val
                for s_len, col in segs:
                    l = min(rem, s_len)
                    if l <= 0:
                        break
                    rrect(ctx, x, y + 8, l * ppm - 4, 100, 14); ctx.set_source_rgba(0, 0, 0.05, 0.25 * a); ctx.fill()
                    rrect(ctx, x, y, l * ppm - 4, 100, 14); ctx.set_source_rgba(*col, a); ctx.fill()
                    if l >= 6:
                        txt(ctx, str(int(round(l))), x + l * ppm / 2, y + 50, 40, INK, alpha=0.8 * a)
                    x += l * ppm; rem -= l
                return x0 + val * ppm
            old = 42 * ease_out(seg(t, c(1) + 1.6, c(1) + 4.0))
            a = seg(t, c(1), c(1) + 0.4)
            txt(ctx, 'FORMAT LAMA', x0, 620, 40, CREAM, 'l', alpha=a)
            xe = bar(660, old, [(21, CREAM), (21, (0.82, 0.84, 0.9))], a)
            txt(ctx, str(int(round(old))), xe + 22, 710, 80, WHITE, 'l', alpha=seg(t, c(1) + 1.6, c(1) + 1.9))
            if t >= c(2):
                q = ease(seg(t, c(2) + 0.2, c(2) + 1.3))
                val = lerp(42, 30, q)
                a = seg(t, c(2), c(2) + 0.3)
                txt(ctx, 'FORMAT BAHARU', x0, 840, 40, YELLOW, 'l', alpha=a)
                xe = bar(880, val, [(15, YELLOW), (15, (1.0, 0.66, 0.1)), (12, RED)], a)
                if q > 0:
                    rr = random.Random(5)
                    u = seg(t, c(2) + 0.2, c(2) + 2.2) * 1.6
                    for i in range(60):
                        x = x0 + rr.uniform(30, 42) * ppm; y = 880 + rr.uniform(0, 100)
                        vx = rr.uniform(-50, 500); vy = rr.uniform(-900, -200)
                        ctx.set_source_rgba(*RED, 1 - seg(u, 0.6, 1.6))
                        rrect(ctx, x + vx * u, y + vy * u + 1600 * u * u, 16, 16, 4); ctx.fill()
                txt(ctx, str(int(round(val))), xe + 30, 930, 96, YELLOW, 'l')
            if t >= c(3):
                a, s = appear(t, c(3) + 0.9)
                v = 28.6 * ease_out(seg(t, c(3) + 0.9, c(3) + 2.0))
                ctx.save(); ctx.translate(W / 2, 1160); ctx.scale(s, s)
                rrect(ctx, -440, -140 + 12, 880, 280, 34); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
                rrect(ctx, -440, -140, 880, 280, 34); ctx.set_source_rgba(*GREEN, a); ctx.fill()
                txt(ctx, f'{v:.1f}%', 0, -45, 140, INK, alpha=a)
                txt(ctx, 'KURANG MATA KEMENANGAN', 0, 60, 42, INK, alpha=a)
                txt(ctx, '(42 − 30) ÷ 42 = 28.6%', 0, 108, 30, (0.05, 0.25, 0.12), 'c', BODY, alpha=a * seg(t, c(3) + 2.4, c(3) + 2.8))
                ctx.restore()
            wipe(ctx, t, -0.18, YELLOW)
            return
        if t < c(5):
            fill(ctx, YELLOW)
            brand_pill(ctx)
            sign(ctx, ['INGAT!'], W / 2, 430, t, c(4) + 0.05, 'red', 80)
            a, s = appear(t, c(4) + 0.3)
            ctx.save(); ctx.translate(W / 2, 850); ctx.scale(s, s)
            rrect(ctx, -440, -260 + 12, 880, 520, 34); ctx.set_source_rgba(0, 0, 0.05, 0.25 * a); ctx.fill()
            rrect(ctx, -440, -260, 880, 520, 34); ctx.set_source_rgba(*CREAM, a); ctx.fill()
            txt(ctx, '28.6% merujuk kepada', 0, -170, 48, INK, alpha=a)
            pill(ctx, 'MATA MINIMUM', 0, -70, t, c(4) + 0.5, GREEN, INK, 60)
            txt(ctx, 'bukan', 0, 40, 44, GREY, 'c', BODY, alpha=a)
            txt(ctx, 'TEMPOH PERLAWANAN', 0, 130, 58, RED, alpha=a)
            p = seg(t, c(4) + 1.8, c(4) + 2.4)
            if p > 0:
                ctx.set_source_rgba(*RED, a); ctx.set_line_width(10)
                ctx.move_to(-320, 130); ctx.line_to(-320 + 640 * p, 130); ctx.stroke()
            ctx.restore()
            wipe(ctx, t, c(4) - 0.18, BRAND)
            return
        lanes_bg(ctx, t, NAVY, 110, density=0.6)
        brand_pill(ctx)
        sign(ctx, ['Sasaran BWF'], W / 2, 400, t, c(5) + 0.05, 'green', 70)
        items = [('stopwatch', 'Perlawanan', 'LEBIH PANTAS', WHITE), ('recovery', 'Kurang', 'KELETIHAN?', GREEN),
                 ('crowd', 'Lebih', 'MENDEBARKAN', YELLOW), ('tv', 'Tarik lebih ramai', 'PENONTON', SKY)]
        for i, (k, l1, l2, col) in enumerate(items):
            t0 = c(5) + 0.3 + i * 2.2
            a, s = appear(t, t0)
            if a <= 0:
                continue
            cx = W * (0.28 if i % 2 == 0 else 0.72)
            cy = 680 + (i // 2) * 400
            ctx.save(); ctx.translate(cx, cy); ctx.scale(s, s)
            icon_circle(ctx, k, 0, 0, 115, a, t)
            txt(ctx, l1, 0, 165, 36, (0.85, 0.9, 1), 'c', BODY, alpha=a)
            txt(ctx, l2, 0, 215, 44, col, alpha=a)
            ctx.restore()
        wipe(ctx, t, c(5) - 0.18, YELLOW)

# ------------------------------------------------------------------ S6
class F6(SC.S6):
    def render(self, ctx, t):
        c = self.c
        a_on = t < c(2) or t >= c(3)
        b_on = t < c(1) or t >= c(2)
        for who, x0, col, on in (('A', 0, RED, a_on), ('B', W / 2, SKY, b_on)):
            ctx.save(); ctx.rectangle(x0, 0, W / 2, H); ctx.clip()
            fill(ctx, col if on else vlerp(col, NAVY, 0.6))
            ctx.set_source_rgb(*vlerp(col, (0, 0, 0), 0.25)); ctx.rectangle(x0, 1150, W / 2, H); ctx.fill()
            kit = KIT_A if who == 'A' else KIT_B
            if who == 'A':
                ph = (t % 1.4) / 1.4
                sw = 0 if ph < 0.25 else (seg(ph, 0.25, 0.55) if ph < 0.55 else 1 + seg(ph, 0.55, 0.85))
                J = athlete_joints((0, 0), math.pi / 2, swing=sw, jump=0.45 * math.sin(math.pi * seg(ph, 0.4, 0.8)), crouch=0.3)
                athlete_side(ctx, J, x0 + 210, 1150, 250, kit)
            else:
                J = athlete_joints((0, 0), math.pi / 2, crouch=0.9, lunge=0.5 * abs(math.sin(t * 2.4)), run=t * 5, run_amt=0.25)
                athlete_side(ctx, J, x0 + 330 + 30 * math.sin(t * 2.4), 1150, 250, kit, flip=True)
            if not on:
                subtle_dim(ctx, 0.35)
            ctx.restore()
        ctx.set_source_rgb(*WHITE); ctx.rectangle(W / 2 - 4, 0, 8, H); ctx.fill()
        if c(1) <= t < c(2):
            for k in range(3):
                E_arrow(ctx, [(120 + k * 50, 520), (360 + k * 40, 900 + k * 40)], seg((t - c(1)) % 1.4, 0.4, 0.7), YELLOW, 9)
            pill(ctx, 'Smash kencang', W * 0.25, 1195, t, c(1) + 0.8, YELLOW, INK, 34)
            pill(ctx, 'Gerak kaki pantas', W * 0.25, 1258, t, c(1) + 1.6, CREAM, INK, 32)
        if c(2) <= t < c(3):
            u = t - c(2)
            for k in range(3):
                pts = [(W * 0.75 - 200 + 400 * q, 640 + k * 70 - 240 * math.sin(math.pi * q)) for q in np.linspace(0, 1, 24)]
                if k % 2:
                    pts = pts[::-1]
                E_arrow(ctx, pts, seg((u + k * 0.4) % 2.6, 0, 1.6), WHITE, 7)
            pill(ctx, 'Rali panjang', W * 0.75, 1195, t, c(2) + 0.8, CREAM, BRAND, 34)
            pill(ctx, 'Ubah strategi', W * 0.75, 1258, t, c(2) + 3.8, GREEN, INK, 32)
        txt(ctx, NAME_A, W * 0.25, 300, 40, CREAM)
        txt(ctx, NAME_B, W * 0.75, 300, 40, CREAM)
        sign(ctx, ['Pemain', 'AGRESIF?'], W * 0.25, 430, t, c(0) + 0.2, 'white', 46, big=1)
        sign(ctx, ['Pemain', 'BERTAHAN?'], W * 0.75, 430, t, c(0) + 0.4, 'white', 46, big=1)
        if t < c(1):
            a, s = appear(t, c(0) + 0.6)
            ctx.save(); ctx.translate(W / 2, 640); ctx.scale(s, s)
            ctx.arc(0, 8, 80, 0, 6.283); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
            ctx.arc(0, 0, 80, 0, 6.283); ctx.set_source_rgba(*YELLOW, a); ctx.fill()
            txt(ctx, 'VS', 0, 0, 70, INK, alpha=a)
            ctx.restore()
        if t < c(1) - 0.2 or t >= c(3):
            sign(ctx, ['Siapa lebih', 'UNTUNG?'], W / 2, 980, t, (c(3) if t >= c(3) else c(0)) + 0.1, 'yellow', 64, big=1,
                 out=c(1) - 0.45 if t < c(1) else None)
        if t >= c(3):
            pill(ctx, 'Jawapan sebenar di gelanggang', W / 2, 1225, t, c(3) + 1.0, INK, WHITE, 36)
        txt(ctx, '*Analisis, bukan fakta saintifik', W / 2, 1312, 26, WHITE, 'c', BODY, alpha=0.85)
        wipe(ctx, t, -0.18, YELLOW)

# ------------------------------------------------------------------ S7
class F7(SC.S7):
    def render(self, ctx, t):
        c = self.c
        st = self.dur - self.loop
        if t >= st:
            rt = 0.95 - (self.dur - t) * 0.4
            hook_frame(ctx, rt, t)
            wipe(ctx, t, st - 0.18, YELLOW)
            return
        frozen = t >= self.freeze_t
        rt = min(t, self.freeze_t)
        lanes_bg(ctx, t, SKY, 90, density=0.5)
        T = Top(W / 2, 1010, 64)
        court_top(ctx, T)
        sp = rally_top(ctx, T, self.r, rt)
        sca = 1 - seg(t, self.freeze_t, self.freeze_t + 0.3)
        score_card(ctx, W / 2, 330, 14, 13, alpha=sca, scale=0.8)
        pill(ctx, 'SET 3 • MATA KEMENANGAN', W / 2, 500, t, 0.2, RED, WHITE, 36, out=self.freeze_t)
        if frozen:
            u = t - self.freeze_t
            subtle_dim(ctx, 0.6 * seg(u, 0, 0.3))
            px, py = T.p(sp[0], sp[2], sp[1])
            ctx.set_source_rgba(*YELLOW, 1 - (u * 1.2 % 1)); ctx.set_line_width(7)
            ctx.arc(px, py, 30 + 70 * (u * 1.2 % 1), 0, 6.283); ctx.stroke()
            a, s = appear(t, self.freeze_t + 0.2)
            for i, (num, col, fg) in enumerate((('21', CREAM, INK), ('15', YELLOW, INK))):
                ctx.save(); ctx.translate(W / 2 + (i * 2 - 1) * 250, 720); ctx.scale(s, s)
                rrect(ctx, -170, -150 + 12, 340, 300, 34); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
                rrect(ctx, -170, -150, 340, 300, 34); ctx.set_source_rgba(*col, a); ctx.fill()
                txt(ctx, num, 0, -15, 170, fg, alpha=a)
                txt(ctx, 'MATA', 0, 105, 40, fg, alpha=a)
                ctx.restore()
            ctx.save(); ctx.translate(W / 2, 720); ctx.scale(s, s)
            ctx.arc(0, 0, 70, 0, 6.283); ctx.set_source_rgba(*RED, a); ctx.fill()
            txt(ctx, 'VS', 0, 0, 56, WHITE, alpha=a)
            ctx.restore()
            sign(ctx, ['Mana lebih', 'MENARIK?'], W / 2, 400, t, c(0) + 3.0, 'yellow', 66, big=1)
            if t >= c(1):
                a, s = appear(t, c(1) + 0.3)
                ctx.save(); ctx.translate(W / 2, 990); ctx.scale(s, s)
                rrect(ctx, -380, -70 + 8, 760, 140, 70); ctx.set_source_rgba(0, 0, 0.05, 0.3 * a); ctx.fill()
                rrect(ctx, -380, -70, 760, 140, 70); ctx.set_source_rgba(*CREAM, a); ctx.fill()
                ctx.set_source_rgba(*BRAND, a); rrect(ctx, -330, -38, 80, 60, 14); ctx.fill()
                ctx.move_to(-310, 20); ctx.line_to(-322, 42); ctx.line_to(-290, 20); ctx.fill()
                txt(ctx, 'Komen: 15 atau 21?', 40, 0, 50, INK, alpha=a)
                ctx.restore()
        a = seg(t, 0.5, 1.0)
        brand_pill(ctx, a, y=1150)
        txt(ctx, 'Sumber: BWF / Badminton Australia', W / 2, 1230, 30, WHITE, 'c', BODY, alpha=a)
        wipe(ctx, t, -0.18, YELLOW)

SCENES = [F1, F2, F3, F4, F5, F6, F7]
