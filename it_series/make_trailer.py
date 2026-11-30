"""Season 1 trailer (15 s, 1080x1920, 24 fps) cut from the episode renders, plus a caption-free version.

  D:\\Comfy-Desktop\\ComfyUI-Installs\\ComfyUI\\standalone-env\\python.exe make_trailer.py --audio take_<seed>.mp4

Video comes from output/epNN/shots/shotNN.mp4 (no characters are re-rendered); audio (narration +
music) from output/trailer/audio_takes/<take>, made with trailer_audio.py. The planned 2 s cuts are
moved to the nearest strong music onset within +-0.3 s. Writes output/trailer/trailer_v1_9x16.mp4
(titles, end card and narration captions) and trailer_v1_9x16_nocaptions.mp4 (the same cut, no text).
All text stays inside the centre 1080x1350 (4:5) area.
"""
import argparse
from fractions import Fraction

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from generar_episodio import HERE, OUTPUT, RATE, _clip_audio

W, H, FPS, LENGTH = 1080, 1920, 24, 15.0
SAFE_TOP, SAFE_BOTTOM = 285, 1635
NAVY, CYAN, WHITE = (11, 31, 58), (0, 212, 255), (255, 255, 255)
FONT = HERE / "fonts" / "Inter.ttf"

# planned start of each clip; (episode, shot, source start, source seconds or None = real time, shift down px)
PLAN = [
    (0.0, (1, 1, 3.0, None, 0)),     # Bit on the hilltop at sunrise with the envelope
    (2.0, (8, 3, 2.4, None, 0)),     # Bruno turns the raccoon away
    (4.0, (7, 3, 0.0, 1.45, 0)),     # Alex and Sam shake hands (slowed to fill the slot)
    (6.0, (3, 4, 2.0, None, 0)),     # Bit at the glowing lantern signposts at dusk
    (8.0, (6, 4, 1.0, None, 0)),     # Mrs. Hana hands out a glowing key
    (10.0, (10, 3, 0.6, None, 0)),   # Alex's car into the ivy tunnel
    (12.0, (10, 5, 1.0, None, 170)),  # the whole cast waving (shifted down to clear the end card)
]
TITLES = [(0.0, 2.0, "10 IT basics"), (10.0, 12.0, "Explained as stories")]
END_CARD = 12.0
# narration captions, timed to the audio take with transcribe.py (none on the end card, it says the same)
CAPTIONS = [(3.2, 4.4, "Ten IT basics,"), (4.4, 5.9, "explained as stories"),
            (5.9, 7.8, "you'll actually remember."), (9.8, 12.0, "IT in 30 Seconds.")]


def font(size, weight):
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_name(weight)
    return f


def onset_cuts(audio):
    """Snap each planned cut (not 0) to the strongest onset of the music within +-0.3 s."""
    mono = audio.mean(0)
    hop = RATE // 100
    env = np.array([np.sqrt((mono[i:i + hop * 2] ** 2).mean()) for i in range(0, len(mono) - hop * 2, hop)])
    flux = np.maximum(np.diff(np.log(env + 1e-6)), 0)
    starts = []
    for t, _ in PLAN:
        if t == 0:
            starts.append(0.0)
            continue
        lo, hi = int((t - 0.3) * 100), int((t + 0.3) * 100)
        best = lo + int(np.argmax(flux[lo:hi]))
        starts.append(round(best / 100 * FPS) / FPS)
    return starts


def frames_of(ep, shot):
    with av.open(str(OUTPUT / f"ep{ep:02d}" / "shots" / f"shot{shot:02d}.mp4")) as c:
        return [(f.time, f.to_image().convert("RGB")) for f in c.decode(video=0)]


def place(img, shift):
    """Scale a render to 1080x1920; optionally push it down `shift` px, blurred fill above."""
    big = img.resize((W, H), Image.LANCZOS)
    if not shift:
        return big
    out = big.filter(ImageFilter.GaussianBlur(40))
    part = big.crop((0, 0, W, H - shift))
    fade = Image.new("L", part.size, 255)
    d = ImageDraw.Draw(fade)
    for y in range(100):
        d.line([(0, y), (W, y)], fill=round(255 * y / 100))
    out.paste(part, (0, shift), fade)
    return out


def text_block(draw, y, text, size, weight="Black", fill=WHITE, stroke=10):
    draw.text((W // 2, y), text, font=font(size, weight), fill=fill, anchor="mt", stroke_width=stroke,
              stroke_fill=NAVY)


def title_layer(text):
    layer = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(layer)
    size = 104
    while font(size, "Black").getlength(text) + 40 > 940:     # 20 px stroke + margin inside 960
        size -= 2
    text_block(d, SAFE_TOP + 60, text, size)
    d.rounded_rectangle((W // 2 - 130, SAFE_TOP + 196, W // 2 + 130, SAFE_TOP + 206), radius=5, fill=CYAN)
    return layer


def caption_layer(text):
    layer = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(layer)
    f = font(60, "Bold")
    w = f.getlength(text)
    y = SAFE_BOTTOM - 150
    d.rounded_rectangle((W / 2 - w / 2 - 34, y - 18, W / 2 + w / 2 + 34, y + 90), radius=28, fill=NAVY + (215,))
    d.text((W // 2, y), text, font=f, fill=WHITE, anchor="mt")
    return layer


def end_card_layer():
    layer = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(layer)
    top = SAFE_TOP + 20
    d.rounded_rectangle((70, top, W - 70, top + 360), radius=44, fill=NAVY + (225,), outline=CYAN, width=6)
    text_block(d, top + 44, "IT in 30 Seconds", 108, stroke=0)
    text_block(d, top + 186, "Starts Jan 5", 76, fill=CYAN, stroke=0)
    text_block(d, top + 278, "Tue & Thu", 56, weight="Bold", stroke=0)
    return layer


def overlay_at(t, captions):
    layers = []
    if not captions:
        return layers
    for a, b, text in TITLES:
        if a <= t < b:
            layers.append(("title", text))
    for a, b, text in CAPTIONS:
        if a <= t < b:
            layers.append(("caption", text))
    if t >= END_CARD:
        layers.append(("end", None))
    return layers


def encode(dest, frames, audio, captions):
    cache = {}
    fade_end = round(0.25 * FPS)       # the end card fades in over its first quarter second
    with av.open(str(dest), "w") as out:
        vs = out.add_stream("libx264", rate=Fraction(FPS))
        vs.width, vs.height, vs.pix_fmt = W, H, "yuv420p"
        vs.options = {"crf": "17", "profile": "high", "movflags": "+faststart"}
        as_ = out.add_stream("aac", rate=RATE, layout="stereo")
        as_.bit_rate = 192000
        end_start = round(END_CARD * FPS)
        for n, img in enumerate(frames):
            t = n / FPS
            img = img.copy()
            for kind, text in overlay_at(t, captions):
                key = (kind, text)
                if key not in cache:
                    cache[key] = {"title": title_layer, "caption": caption_layer}.get(kind, lambda _: end_card_layer())(text)
                layer = cache[key]
                if kind == "end" and n - end_start < fade_end:
                    a = (n - end_start + 1) / (fade_end + 1)
                    layer = layer.copy()
                    layer.putalpha(layer.getchannel("A").point(lambda v: round(v * a)))
                img.paste(layer, (0, 0), layer)
            f = av.VideoFrame.from_image(img).reformat(format="yuv420p")
            f.pts, f.time_base = n, Fraction(1, FPS)
            out.mux(vs.encode(f))
        out.mux(vs.encode())
        for s0 in range(0, audio.shape[1], 1024):
            chunk = np.ascontiguousarray(audio[:, s0:s0 + 1024])
            af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
            af.sample_rate, af.pts, af.time_base = RATE, s0, Fraction(1, RATE)
            out.mux(as_.encode(af))
        out.mux(as_.encode())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audio", required=True, help="file in output/trailer/audio_takes/")
    args = p.parse_args()
    out_dir = OUTPUT / "trailer"
    audio = _clip_audio(out_dir / "audio_takes" / args.audio)
    n_samples = int(LENGTH * RATE)
    audio = np.pad(audio, ((0, 0), (0, max(0, n_samples - audio.shape[1]))))[:, :n_samples]
    fade = round(0.3 * RATE)
    audio[:, -fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    audio[:, :round(0.05 * RATE)] *= np.linspace(0, 1, round(0.05 * RATE), dtype=np.float32)

    starts = onset_cuts(audio) + [LENGTH]
    print("cuts at", ", ".join(f"{s:.2f}s" for s in starts[1:-1]))
    # titles and the end card follow the snapped cuts
    global END_CARD
    END_CARD = starts[6]
    TITLES[:] = [(0.0, starts[1], TITLES[0][2]), (starts[5], starts[6], TITLES[1][2])]
    CAPTIONS[-1] = (CAPTIONS[-1][0], END_CARD, CAPTIONS[-1][2])
    frames = []
    for k, (_, (ep, shot, src0, src_len, shift)) in enumerate(PLAN):
        n = round(starts[k + 1] * FPS) - round(starts[k] * FPS)
        src = frames_of(ep, shot)
        span = src_len if src_len else n / FPS
        for i in range(n):
            t = src0 + span * i / n
            j = min(range(len(src)), key=lambda m: abs(src[m][0] - t))
            frames.append(place(src[j][1], shift))
        print(f"  clip {k + 1}: ep{ep:02d} shot {shot} {src0:.2f}-{src0 + span:.2f}s -> {n} frames")
    assert len(frames) == round(LENGTH * FPS)
    encode(out_dir / "trailer_v1_9x16.mp4", frames, audio, captions=True)
    encode(out_dir / "trailer_v1_9x16_nocaptions.mp4", frames, audio, captions=False)
    print("wrote", out_dir / "trailer_v1_9x16.mp4", "and", out_dir / "trailer_v1_9x16_nocaptions.mp4")


if __name__ == "__main__":
    main()
