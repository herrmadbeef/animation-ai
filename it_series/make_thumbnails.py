"""Season 1 thumbnails: one 1080x1920 PNG per episode, built from a frame of the episode's own render.

  D:\\Comfy-Desktop\\ComfyUI-Installs\\ComfyUI\\standalone-env\\python.exe make_thumbnails.py [--only 1,7]

Writes to output/thumbnails/:
  thumb_epNN_<slug>.png         the thumbnail
  source/thumb_epNN_<slug>.svg  editable layered version (background image, shade, badge, text as text)
  source/bg_epNN_<slug>.png     the cropped episode frame the SVG links to
All text sits inside the centre 1080x1350 (4:5) area and above the frame's middle, where LinkedIn
draws its play button. Frames come from output/epNN/shots/shotNN.mp4 (no captions burned in).
"""
import argparse
import html
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from generar_episodio import HERE, OUTPUT

W, H = 1080, 1920
SAFE_TOP = (H - 1350) // 2          # 285: the 4:5 crop keeps y 285..1635
NAVY, CYAN, WHITE = (11, 31, 58), (0, 212, 255), (255, 255, 255)
FONT = HERE / "fonts" / "Inter.ttf"

# ep, slug, hook, shot, time (s into the raw shot), face position x/y and crop width in raw 576x1024 pixels
THUMBS = [
    (1, "ip-address", "HOME ADDRESS", 5, 1.0, 470, 290, 460),
    (2, "dns", "INTERNET CONTACTS", 4, 5.0, 220, 432, 440),
    (3, "router", "ASK FOR DIRECTIONS", 4, 6.0, 288, 590, 380),
    (4, "switch", "THE MAILROOM", 5, 2.5, 302, 302, 460),
    (5, "ports", "MANY DOORS", 2, 3.0, 274, 418, 460),
    (6, "dhcp", "FRONT DESK KEYS", 4, 3.0, 190, 440, 420),
    (7, "tcp-handshake", "3 HANDSHAKES", 3, 0.5, 280, 390, 480),
    (8, "firewall", "THE BOUNCER", 5, 3.0, 280, 274, 500),
    (9, "load-balancer", "SHORTEST LINE", 2, 3.5, 230, 620, 440),
    (10, "vpn", "SECRET TUNNEL", 3, 1.5, 274, 605, 480),
]
FACE_Y = 1150   # where the face lands in the thumbnail: below the text, past the play-button centre


def font(size, weight):
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_name(weight)
    return f


def grab(ep, shot, t):
    with av.open(str(OUTPUT / f"ep{ep:02d}" / "shots" / f"shot{shot:02d}.mp4")) as c:
        for fr in c.decode(video=0):
            if fr.time >= t - 1e-6:
                return fr.to_image().convert("RGB")
    raise ValueError(f"ep{ep} shot{shot} is shorter than {t}s")


def crop_frame(img, fx, fy, cw):
    """9:16 window of width cw around the face at (fx, fy), scaled to 1080x1920 with the face at FACE_Y.

    When the face sits too high in the render for that, the window is moved up past the frame's top
    edge and the gap is filled with a blurred stretch of the frame (it is under the navy shade).
    """
    ch = cw * 16 / 9
    s = H / ch
    x0 = min(max(fx - cw / 2, 0), img.width - cw)
    y0 = min(fy - FACE_Y / s, img.height - ch)
    if y0 >= 0:
        out = img.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((W, H), Image.LANCZOS)
    else:
        dy = round(-y0 * s)
        part = img.crop((round(x0), 0, round(x0 + cw), round(ch + y0))).resize((W, H - dy), Image.LANCZOS)
        out = part.resize((W, H)).filter(ImageFilter.GaussianBlur(40))
        fade = Image.new("L", (W, H - dy), 255)
        fd = ImageDraw.Draw(fade)
        for y in range(120):
            fd.line([(0, y), (W, y)], fill=round(255 * y / 120))
        out.paste(part, (0, dy), fade)
    return out.filter(ImageFilter.UnsharpMask(radius=2.2, percent=70, threshold=2))


def shade():
    """Navy gradient over the top half so the white text reads on any frame."""
    layer = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(layer)
    end = 1000
    for y in range(end):
        a = round(200 * (1 - y / end) ** 1.6)
        d.line([(0, y), (W, y)], fill=NAVY + (a,))
    return layer


def fit_hook(text, max_w=960):
    """Hook on one line if it fits at >=112 px, otherwise on two lines at <=128 px."""
    words = text.split()
    for size in range(150, 111, -4):
        f = font(size, "Black")
        if f.getlength(text) + 24 <= max_w:
            return f, size, [text]
    for size in range(128, 59, -4):
        f = font(size, "Black")
        for i in range(1, len(words)):
            lines = [" ".join(words[:i]), " ".join(words[i:])]
            if all(f.getlength(line) + 24 <= max_w for line in lines):
                return f, size, lines
    raise ValueError(text)


def layout(ep, hook):
    """Positions of every element, shared by the PNG and the SVG."""
    hook_font, hook_size, lines = fit_hook(hook)
    y_label = SAFE_TOP + 40
    badge = (W // 2 - 180, y_label + 72, W // 2 + 180, y_label + 72 + 130)
    y_hook = badge[3] + 40
    line_h = round(hook_size * 1.08)
    y_rule = y_hook + line_h * len(lines) + 18
    return dict(label=("IT in 30 Seconds", y_label), badge=badge, badge_text=f"EP. {ep:02d}",
                hook_font=hook_font, hook_size=hook_size, lines=lines, y_hook=y_hook, line_h=line_h,
                rule=(W // 2 - 150, y_rule, W // 2 + 150, y_rule + 10))


def draw_text(img, L):
    d = ImageDraw.Draw(img)
    lab = font(52, "Bold")
    d.text((W // 2, L["label"][1]), L["label"][0], font=lab, fill=WHITE, anchor="mt",
           stroke_width=4, stroke_fill=NAVY)
    d.rounded_rectangle(L["badge"], radius=32, fill=CYAN, outline=NAVY, width=6)
    bx = (L["badge"][0] + L["badge"][2]) / 2
    by = (L["badge"][1] + L["badge"][3]) / 2
    d.text((bx, by), L["badge_text"], font=font(92, "Black"), fill=NAVY, anchor="mm")
    for i, line in enumerate(L["lines"]):
        d.text((W // 2, L["y_hook"] + i * L["line_h"]), line, font=L["hook_font"], fill=WHITE, anchor="mt",
               stroke_width=12, stroke_fill=NAVY)
    d.rounded_rectangle(L["rule"], radius=5, fill=CYAN)


def svg(L, bg_name):
    e = html.escape
    bx = (L["badge"][0] + L["badge"][2]) / 2
    by = (L["badge"][1] + L["badge"][3]) / 2
    hook = "\n".join(
        f'    <text x="{W // 2}" y="{L["y_hook"] + i * L["line_h"] + round(L["hook_size"] * 0.78)}" '
        f'font-size="{L["hook_size"]}">{e(line)}</text>' for i, line in enumerate(L["lines"]))
    b, r = L["badge"], L["rule"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  <defs>
    <linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0B1F3A" stop-opacity="0.78"/>
      <stop offset="0.52" stop-color="#0B1F3A" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <g id="background"><image width="{W}" height="{H}" xlink:href="{bg_name}" href="{bg_name}"/></g>
  <g id="shade"><rect width="{W}" height="{H}" fill="url(#shade)"/></g>
  <g id="series-label" font-family="Inter" font-weight="700" text-anchor="middle" fill="#FFFFFF" stroke="#0B1F3A" stroke-width="8" paint-order="stroke">
    <text x="{W // 2}" y="{L["label"][1] + 40}" font-size="52">{e(L["label"][0])}</text>
  </g>
  <g id="episode-badge">
    <rect x="{b[0]}" y="{b[1]}" width="{b[2] - b[0]}" height="{b[3] - b[1]}" rx="32" fill="#00D4FF" stroke="#0B1F3A" stroke-width="6"/>
    <text x="{bx}" y="{by + 34}" font-family="Inter" font-weight="900" font-size="92" text-anchor="middle" fill="#0B1F3A">{e(L["badge_text"])}</text>
  </g>
  <g id="hook" font-family="Inter" font-weight="900" text-anchor="middle" fill="#FFFFFF" stroke="#0B1F3A" stroke-width="24" stroke-linejoin="round" paint-order="stroke">
{hook}
  </g>
  <g id="signature-line"><rect x="{r[0]}" y="{r[1]}" width="{r[2] - r[0]}" height="{r[3] - r[1]}" rx="5" fill="#00D4FF"/></g>
</svg>
'''


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--only", help="comma-separated episode numbers")
    args = p.parse_args()
    only = {int(n) for n in args.only.split(",")} if args.only else None
    out = OUTPUT / "thumbnails"
    src = out / "source"
    src.mkdir(parents=True, exist_ok=True)
    for ep, slug, hook, shot, t, cx, cy, cw in THUMBS:
        if only and ep not in only:
            continue
        bg = crop_frame(grab(ep, shot, t), cx, cy, cw)
        bg_name = f"bg_ep{ep:02d}_{slug}.png"
        bg.save(src / bg_name)
        L = layout(ep, hook)
        img = Image.alpha_composite(bg.convert("RGBA"), shade()).convert("RGB")
        draw_text(img, L)
        img.save(out / f"thumb_ep{ep:02d}_{slug}.png")
        (src / f"thumb_ep{ep:02d}_{slug}.svg").write_text(svg(L, bg_name), encoding="utf-8")
        bottom = L["rule"][3]
        assert bottom < H // 2 - 60, f"ep{ep}: text reaches y={bottom}, too close to the centre"
        print(f"ep{ep:02d}: {' / '.join(L['lines'])} at {L['hook_size']}px, text spans y {L['label'][1]}-{bottom}")


if __name__ == "__main__":
    main()
