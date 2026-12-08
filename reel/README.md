# NetworkSukan – BWF 3×15 scoring explainer (3-minute vertical Reel)

1080×1920, 30 fps, 180 s, Bahasa Melayu Malaysia. Everything is generated from code: no stock footage, samples or third-party logos.

- `vo/` – narration (Microsoft neural voice `ms-MY-OsmanNeural`, rate −4%) and sentence timings (`.srt`).
- `timing.py` – speeds narration 6% (`atempo`) and lays out the 7 scenes so the total is exactly 180 s → `timing.json`.
- `engine.py` – small 3D-projection renderer on pycairo: arena, crowd, BWF-dimension court and net, athletes, shuttle and rally physics, HUD helpers.
- `scenes.py` – the 7 scenes, plus the SFX events for each one.
- `audio.py` – original synthesized music, crowd ambience and SFX, VO ducking, loudness −14 LUFS.
- `render.py` – parallel frame render → H.264, burned-in subtitles, `subtitles_ms.srt`.

```
pip install pycairo numpy scipy pillow
python3 timing.py && python3 audio.py && python3 render.py --jobs 4
ffmpeg -i out/video_noaudio.mp4 -i out/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart out/reel_3x15_ms.mp4
```
