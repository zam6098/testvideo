"""Original synthesized soundtrack: music bed, crowd ambience, SFX from scene events, VO placement + ducking.
All sounds are generated here from scratch (no samples)."""
import json, os, subprocess, math
import numpy as np
from scipy import signal
import scenes as SC

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
SR = 48000
TIM = json.load(open(os.path.join(HERE, 'timing.json'), encoding='utf-8'))
TOTAL = TIM['total']
N = int(TOTAL * SR)
rng = np.random.default_rng(42)

def tvec(d):
    return np.arange(int(d * SR)) / SR

def env(d, a=0.002, r=None, curve=6.0):
    t = tvec(d)
    e = np.minimum(1, t / max(a, 1e-4))
    if r is None:
        e *= np.exp(-curve * t / d)
    return e

def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], 'bandpass', fs=SR, output='sos')
    return signal.sosfilt(sos, x)

def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'lowpass', fs=SR, output='sos'), x)

def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'highpass', fs=SR, output='sos'), x)

def noise(d):
    return rng.normal(0, 1, int(d * SR))

def sweep(f0, f1, d, kind='exp'):
    t = tvec(d)
    if kind == 'exp':
        f = f0 * (f1 / f0) ** (t / d)
    else:
        f = f0 + (f1 - f0) * t / d
    return np.sin(2 * np.pi * np.cumsum(f) / SR)

def norm(x, peak=1.0):
    m = np.max(np.abs(x)) or 1
    return x / m * peak

# ------------------------------------------------------------------ SFX library
def sfx_hit():
    d = 0.09
    x = bp(noise(d), 1500, 7000) * env(d, 0.0005, curve=40) * 0.8
    x += np.sin(2 * np.pi * 950 * tvec(d)) * env(d, 0.0005, curve=50) * 0.6
    x[:60] += np.linspace(1, 0, 60)
    return norm(x, 0.7)

def sfx_smash():
    d = 0.35
    x = np.zeros(int(d * SR))
    h = sfx_hit(); x[:len(h)] += h * 1.3
    x += np.sin(2 * np.pi * 110 * tvec(d)) * env(d, 0.001, curve=14) * 0.7
    x += lp(noise(d), 900) * env(d, 0.001, curve=20) * 0.6
    return norm(x, 0.95)

def sfx_squeak():
    d = 0.14
    t = tvec(d)
    f = 2300 + 900 * np.sin(np.pi * t / d) + 120 * np.sin(2 * np.pi * 55 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) * np.sin(np.pi * t / d) ** 0.7
    x *= 0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 70 * t))
    return norm(hp(x, 1200), 0.35)

def sfx_land():
    d = 0.12
    x = lp(noise(d), 1200) * env(d, 0.001, curve=30) + np.sin(2 * np.pi * 180 * tvec(d)) * env(d, 0.001, curve=35)
    return norm(x, 0.5)

def crowd_texture(d, seed=0):
    r = np.random.default_rng(seed)
    x = np.zeros(int(d * SR))
    # many 'voices': band-limited noise bursts with formant-ish centres
    for i in range(70):
        st = r.uniform(0, d * 0.4)
        L = r.uniform(0.4, d - st)
        n = int(L * SR)
        c = r.uniform(350, 1400)
        v = bp(r.normal(0, 1, n), c * 0.8, c * 1.25)
        e = np.sin(np.pi * np.linspace(0, 1, n)) ** 0.6
        a = int(st * SR)
        x[a:a + n] += v * e * r.uniform(0.3, 1)
    x += bp(r.normal(0, 1, len(x)), 250, 4000) * 0.6
    return x

def sfx_cheer():
    d = 2.4
    x = crowd_texture(d, 3)
    t = tvec(d)
    e = np.minimum(1, t / 0.15) * np.exp(-1.3 * np.maximum(0, t - 0.3))
    return norm(x * e, 0.6)

def sfx_groan():
    d = 1.6
    x = crowd_texture(d, 4)
    x = lp(x, 700)
    t = tvec(d)
    e = np.sin(np.pi * np.minimum(1, t / d)) ** 0.8
    return norm(x * e, 0.45)

def sfx_click():
    d = 0.05
    t = tvec(d)
    x = np.sign(np.sin(2 * np.pi * 1800 * t)) * env(d, 0.0003, curve=60) * 0.5
    x += np.sin(2 * np.pi * 3600 * t) * env(d, 0.0003, curve=80)
    return norm(lp(x, 8000), 0.45)

def sfx_tick():
    return sfx_click() * 0.6

def sfx_boom():
    d = 1.6
    x = sweep(90, 32, d) * env(d, 0.003, curve=3.2)
    x += lp(noise(d), 300) * env(d, 0.001, curve=9) * 0.8
    x += bp(noise(d), 2000, 9000) * env(d, 0.0005, curve=40) * 0.4
    return norm(x, 0.95)

def sfx_whoosh():
    d = 0.6
    t = tvec(d)
    n = noise(d)
    out = np.zeros_like(n)
    # moving band via chunked filters
    chunks = 12
    for i in range(chunks):
        a, b = i * len(n) // chunks, (i + 1) * len(n) // chunks
        fc = 500 * (12 ** (i / chunks))
        out[a:b] = bp(n, fc * 0.7, min(fc * 1.5, 20000))[a:b]
    e = np.sin(np.pi * t / d) ** 2
    return norm(out * e, 0.45)

def sfx_riser():
    d = 1.6
    t = tvec(d)
    x = sweep(200, 1800, d) * 0.3 + hp(noise(d), 3000) * 0.5 * (t / d)
    return norm(x * (t / d) ** 2, 0.4)

def sfx_shimmer():
    d = 1.4
    t = tvec(d)
    x = np.zeros_like(t)
    for f in (1760, 2217, 2637, 3520, 4434):
        x += np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * rng.uniform(2, 4)) * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(5, 9) * t))
    return norm(x, 0.25)

def sfx_stamp():
    d = 0.3
    x = lp(noise(d), 500) * env(d, 0.001, curve=25) + np.sin(2 * np.pi * 70 * tvec(d)) * env(d, 0.001, curve=12)
    x[:len(sfx_click())] += sfx_click()
    return norm(x, 0.8)

def sfx_ding():
    d = 1.2
    t = tvec(d)
    x = np.sin(2 * np.pi * 1318 * t) * np.exp(-4 * t) + 0.5 * np.sin(2 * np.pi * 2637 * t) * np.exp(-6 * t) + 0.25 * np.sin(2 * np.pi * 3951 * t) * np.exp(-8 * t)
    return norm(x, 0.4)

def sfx_win():
    d = 1.1
    t = tvec(d)
    x = np.zeros_like(t)
    for i, f in enumerate((523.3, 659.3, 784.0, 1046.5)):
        st = i * 0.07
        tt = np.maximum(0, t - st)
        x += (t >= st) * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-3 * tt)
    return norm(x, 0.5)

def sfx_freeze():
    d = 0.7
    t = tvec(d)
    x = sweep(900, 80, d) * np.exp(-2 * t) * 0.6 + lp(noise(d), 2000) * (1 - t / d) * 0.3
    return norm(x, 0.55)

def sfx_heart():
    d = 0.45
    x = np.zeros(int(d * SR))
    for st in (0.0, 0.17):
        a = int(st * SR)
        dd = 0.15
        y = np.sin(2 * np.pi * 55 * tvec(dd)) * env(dd, 0.003, curve=10)
        x[a:a + len(y)] += y
    return norm(x, 0.8)

def sfx_net():
    d = 0.25
    x = bp(noise(d), 300, 3000) * env(d, 0.001, curve=14) + np.sin(2 * np.pi * 140 * tvec(d)) * env(d, 0.001, curve=20) * 0.5
    return norm(x, 0.5)

def sfx_buzz():
    d = 0.45
    t = tvec(d)
    x = signal.sawtooth(2 * np.pi * 120 * t) + signal.sawtooth(2 * np.pi * 127 * t)
    x = lp(x, 1500) * np.minimum(1, (d - t) / 0.05) * np.minimum(1, t / 0.01)
    return norm(x, 0.35)

def sfx_down():
    d = 0.9
    t = tvec(d)
    x = np.zeros_like(t)
    for i, f in enumerate((660, 520, 392)):
        st = i * 0.22
        tt = np.maximum(0, t - st)
        x += (t >= st) * np.sin(2 * np.pi * f * tt) * np.exp(-6 * tt)
    return norm(x, 0.35)

def sfx_pop():
    d = 0.09
    return norm(sweep(500, 1100, d) * env(d, 0.001, curve=25), 0.35)

def sfx_shatter():
    d = 0.8
    x = np.zeros(int(d * SR))
    for i in range(40):
        a = int(rng.uniform(0, d * 0.7) * SR)
        y = hp(noise(0.03), 3000) * env(0.03, 0.0003, curve=30) * rng.uniform(0.2, 1)
        x[a:a + len(y)] += y
    return norm(x, 0.45)

LIB = {k[4:]: v() for k, v in list(globals().items()) if k.startswith('sfx_')}

# ------------------------------------------------------------------ music (original)
BPM = 118
BEAT = 60 / BPM

def kick():
    d = 0.35
    return sweep(150, 45, d) * env(d, 0.001, curve=9)

def snare():
    d = 0.22
    return (bp(noise(d), 1200, 8000) * 0.8 + np.sin(2 * np.pi * 190 * tvec(d)) * 0.5) * env(d, 0.001, curve=16)

def hat(open_=False):
    d = 0.18 if open_ else 0.05
    return hp(noise(d), 7000) * env(d, 0.0005, curve=10 if open_ else 40) * 0.5

def saw(f, d, det=0.0):
    t = tvec(d)
    return signal.sawtooth(2 * np.pi * f * (1 + det) * t)

def note(m):
    return 440 * 2 ** ((m - 69) / 12)

# Am - F - C - G progression (A minor), 1 chord per bar
CHORDS = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]
BASS = [45, 41, 36, 43]

def intensity_at(t):
    """music energy per section, 0..1"""
    for s in TIM['scenes']:
        if s['start'] <= t < s['start'] + s['dur']:
            return {'s1': 1.0, 's2': 0.7, 's3': 0.95, 's4': 0.8, 's5': 0.65, 's6': 0.75, 's7': 0.9}[s['id']]
    return 0.9

def music():
    out = np.zeros(N + SR * 2)
    bars = int(TOTAL / (BEAT * 4)) + 2
    K, S, Hc, Ho = kick(), snare(), hat(), hat(True)
    def put(x, t, g=1.0):
        a = int(t * SR)
        if a >= len(out):
            return
        b = min(len(out), a + len(x))
        out[a:b] += x[:b - a] * g
    for bar in range(bars):
        t0 = bar * BEAT * 4
        if t0 > TOTAL:
            break
        I = intensity_at(t0)
        ch = CHORDS[bar % 4]
        # pad (detuned saws, low-passed)
        pad = sum(saw(note(m), BEAT * 4, d) for m in ch for d in (-0.004, 0.004))
        pad = lp(pad, 1400 + 1200 * I) * 0.05
        pad *= np.minimum(1, tvec(BEAT * 4) / 0.3) * np.minimum(1, (BEAT * 4 - tvec(BEAT * 4)) / 0.2)
        put(pad, t0)
        for b8 in range(8):
            tb = t0 + b8 * BEAT / 2
            # bass on 8ths
            bn = BASS[bar % 4] + (12 if b8 in (3, 7) else 0)
            bs = lp(saw(note(bn), BEAT / 2 * 0.9), 500 + 500 * I) * env(BEAT / 2 * 0.9, 0.004, curve=3) * 0.22
            put(bs, tb)
            # arp pluck
            if I > 0.6:
                m = ch[(b8 * 2 + bar) % 3] + 12 * (1 + (b8 % 4 == 3))
                pl = (saw(note(m), 0.25) * 0.5 + np.sin(2 * np.pi * note(m) * tvec(0.25))) * env(0.25, 0.002, curve=12)
                put(lp(pl, 3500), tb, 0.07 * I)
            put(Hc, tb + (0 if b8 % 2 == 0 else 0.0), 0.12 * I if b8 % 2 else 0.07 * I)
            if b8 % 2 == 1 and I > 0.85:
                put(Ho, tb, 0.05)
        for beat in range(4):
            tb = t0 + beat * BEAT
            put(K, tb, 0.55 * (0.6 + 0.4 * I))
            if beat in (1, 3) and I > 0.5:
                put(S, tb, 0.3 * I)
    out = out[:N]
    # sidechain-style pump from kick
    t = np.arange(N) / SR
    ph = (t % BEAT) / BEAT
    out *= 0.75 + 0.25 * np.minimum(1, ph / 0.35)
    return out

# ------------------------------------------------------------------ crowd ambience
def ambience():
    x = bp(rng.normal(0, 1, N), 250, 3500) * 0.05
    t = np.arange(N) / SR
    lvl = np.ones(N) * 0.5
    for s in TIM['scenes']:
        a, b = int(s['start'] * SR), int((s['start'] + s['dur']) * SR)
        lvl[a:b] = {'s1': 1.0, 's2': 0.35, 's3': 0.9, 's4': 0.6, 's5': 0.25, 's6': 0.3, 's7': 0.9}[s['id']]
    lvl = lp(lvl, 1.0, 1)
    return x * lvl * (0.8 + 0.2 * np.sin(2 * np.pi * 0.13 * t))

# ------------------------------------------------------------------ VO
def load_vo():
    vo = np.zeros(N)
    for s in TIM['scenes']:
        src = os.path.join(HERE, 'vo', s['id'] + '.mp3')
        raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', src, '-af', f"atempo={TIM['tempo']},highpass=f=70",
                                       '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'])
        y = np.frombuffer(raw, np.float32).astype(float)
        a = int((s['start'] + s['vo_at']) * SR)
        b = min(N, a + len(y))
        vo[a:b] += y[:b - a]
    return vo

def build():
    os.makedirs(OUT, exist_ok=True)
    vo = load_vo()
    vo = vo / (np.sqrt(np.mean(vo[np.abs(vo) > 0.01] ** 2)) + 1e-9) * 0.12   # VO RMS reference
    sfx = np.zeros(N + SR * 3)
    objs = [cls(info) for cls, info in zip(SC.SCENES, TIM['scenes'])]
    count = 0
    for o, info in zip(objs, TIM['scenes']):
        for t, kind, g in o.events():
            if t < -0.01 or t > info['dur'] + 0.01:
                continue
            x = LIB[kind]
            a = int((info['start'] + t) * SR)
            if a < 0:
                continue
            sfx[a:a + len(x)] += x * g
            count += 1
    sfx = sfx[:N]
    mus = music()
    amb = ambience()
    # ducking envelope from VO
    e = np.abs(vo)
    e = lp(e, 4, 1)
    e = np.clip(e / (np.percentile(e[e > 1e-4], 60) + 1e-9), 0, 1)
    duck = 1 - 0.55 * e
    mix = vo * 1.0 + mus * 0.4 * duck + amb * 0.9 * (1 - 0.35 * e) + sfx * 0.28 * (1 - 0.3 * e)
    # loop-friendly: tiny fade in/out
    f = int(0.02 * SR)
    mix[:f] *= np.linspace(0, 1, f); mix[-f:] *= np.linspace(1, 0, f)
    st = np.stack([mix, mix], 1)
    # slight stereo width for music/amb
    st[:, 0] += (mus * 0.4 * duck) * 0.08
    st[:, 1] -= (mus * 0.4 * duck) * 0.08
    st = st / (np.max(np.abs(st)) + 1e-9) * 0.89
    raw = os.path.join(OUT, 'mix_raw.wav')
    import wave
    with wave.open(raw, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    print('sfx events', count)
    subprocess.check_call(['ffmpeg', '-y', '-v', 'error', '-i', raw, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                           '-ar', str(SR), os.path.join(OUT, 'mix.wav')])
    print('wrote mix.wav')

if __name__ == '__main__':
    build()
