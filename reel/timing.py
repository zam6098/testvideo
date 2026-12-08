"""Builds timing.json: scene starts/durations and sentence cues in global seconds,
from the voice-over clips (vo/sN.mp3 + vo/sN.srt) after a tempo change."""
import json, re, subprocess, os

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPO = 1.06                 # speech sped up 6% (pitch preserved) so 7 clips + breathing room = 180 s
TOTAL = 180.0
LEAD = [0.05, 0.35, 0.35, 0.35, 0.35, 0.35, 0.35]   # silence before the VO in each scene
IDS = ['s1', 's2', 's3', 's4', 's5', 's6', 's7']

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', p]).decode())

def ts(s):
    h, m, rest = s.split(':')
    sec, ms = rest.split(',')
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000

def srt(p):
    blocks = open(p, encoding='utf-8-sig').read().strip().split('\n\n')
    out = []
    for b in blocks:
        lines = b.strip().splitlines()
        a, e = [ts(x.strip()) for x in lines[1].split('-->')]
        out.append([a, e, ' '.join(lines[2:]).strip()])
    return out

def build():
    vo = [dur(os.path.join(HERE, 'vo', i + '.mp3')) / TEMPO for i in IDS]
    base = [l + v for l, v in zip(LEAD, vo)]
    spare = TOTAL - sum(base)
    assert spare > 0, spare
    # tail padding weights per scene (hook gets least)
    w = [0.4, 1.0, 1.0, 1.0, 1.0, 1.0, 1.6]
    pads = [spare * x / sum(w) for x in w]
    scenes, t = [], 0.0
    for i, sid in enumerate(IDS):
        d = base[i] + pads[i]
        cues = []
        for a, e, txt in srt(os.path.join(HERE, 'vo', sid + '.srt')):
            cues.append([round(LEAD[i] + a / TEMPO, 3), round(LEAD[i] + e / TEMPO, 3), txt])
        scenes.append(dict(id=sid, start=round(t, 4), dur=round(d, 4), vo_at=LEAD[i], cues=cues))
        t += d
    scenes[-1]['dur'] = round(TOTAL - scenes[-1]['start'], 4)
    json.dump(dict(tempo=TEMPO, total=TOTAL, scenes=scenes), open(os.path.join(HERE, 'timing.json'), 'w'),
              indent=1, ensure_ascii=False)
    for s in scenes:
        print(s['id'], s['start'], s['dur'], [c[0] for c in s['cues']])

if __name__ == '__main__':
    build()
