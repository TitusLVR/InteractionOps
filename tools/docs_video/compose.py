"""python compose.py <frames folder> <out folder> <name>: frames + track.json -> mp4, poster, steps.json.

Draws what a screenshot does not hold: the mouse pointer, click rings and the pressed keys."""
import json
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFont

SS = 4                                  # supersampling of the drawn parts
CAP_BG, CAP_EDGE, CAP_TEXT = (56, 62, 72), (110, 118, 134), (240, 240, 240)     # docs/stylesheets/extra.css
GREEN = (0, 255, 179)
FADE = 5
FONT = os.environ.get("IOPS_VIDEO_FONT", r"C:\Windows\Fonts\seguisb.ttf")
MOUSE_KEYS = {"LMB": "left", "LMB drag": "left", "Wheel": "wheel", "RMB": "right"}


def pointer():
    pts = [(0, 0), (0, 17), (4, 13.2), (6.8, 19.6), (9.6, 18.4), (6.9, 12.2), (12.2, 12.2)]
    k = 2.0 * SS
    im = Image.new("RGBA", (int(16 * k), int(24 * k)))
    d = ImageDraw.Draw(im)
    pts = [(x * k + 1.5 * k, y * k + 1.5 * k) for x, y in pts]
    d.polygon(pts, fill=(255, 255, 255, 255))
    d.line(pts + pts[:2], fill=(20, 22, 26, 255), width=int(1.5 * k), joint="curve")
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


def mouse_icon(d, x, y, h, part):
    w = h * 0.66
    box = (x, y, x + w, y + h)
    lw = int(2.5 * SS)
    if part in ("left", "right"):
        half = Image.new("L", d.im.size, 0)
        hd = ImageDraw.Draw(half)
        hd.rounded_rectangle(box, radius=w / 2, fill=255)
        mid = x + w / 2
        if part == "left":
            hd.rectangle((mid, y, x + w, y + h), fill=0)
        else:
            hd.rectangle((x, y, mid, y + h), fill=0)
        hd.rectangle((x, y + h * 0.45, x + w, y + h), fill=0)
        d.bitmap((0, 0), half, fill=GREEN + (255,))
    d.rounded_rectangle(box, radius=w / 2, outline=CAP_TEXT + (255,), width=lw)
    d.line((x + w / 2, y, x + w / 2, y + h * 0.45), fill=CAP_TEXT + (255,), width=lw)
    d.line((x, y + h * 0.45, x + w, y + h * 0.45), fill=CAP_TEXT + (255,), width=lw)
    if part == "wheel":
        d.rounded_rectangle((x + w * 0.36, y + h * 0.12, x + w * 0.64, y + h * 0.42), radius=w * 0.14,
                            fill=GREEN + (255,))


def keycaps(label):
    """'Ctrl + Wheel' -> a row of key caps, mouse parts with an icon."""
    font = ImageFont.truetype(FONT, 34 * SS)
    plain = "›" in label                        # a menu path, one wide cap
    parts = [label] if plain else label.split(" + ")
    h, pad, gap = 68 * SS, 22 * SS, 14 * SS
    sizes = []
    for p in parts:
        icon = 42 * SS if p in MOUSE_KEYS else 0
        text_w = font.getlength(p)
        sizes.append((max(h, int(text_w + 2 * pad + (icon and icon * 0.66 + 12 * SS))), icon, text_w))
    plus = int(font.getlength("+"))
    total = sum(s[0] for s in sizes) + (len(parts) - 1) * (plus + 2 * gap)
    im = Image.new("RGBA", (total + 8 * SS, h + 8 * SS))
    d = ImageDraw.Draw(im)
    x = 4 * SS
    for i, (p, (w, icon, text_w)) in enumerate(zip(parts, sizes)):
        d.rounded_rectangle((x, 4 * SS, x + w, 4 * SS + h), radius=12 * SS, fill=CAP_BG + (245,),
                            outline=CAP_EDGE + (255,), width=2 * SS)
        d.line((x + 12 * SS, h + 1 * SS, x + w - 12 * SS, h + 1 * SS), fill=(30, 33, 39, 255), width=4 * SS)
        inner = text_w + (icon * 0.66 + 12 * SS if icon else 0)
        tx = x + (w - inner) / 2
        if icon:
            mouse_icon(d, tx, 4 * SS + (h - icon) / 2, icon, MOUSE_KEYS[p])
            tx += icon * 0.66 + 12 * SS
        d.text((tx, 4 * SS + h / 2), p, font=font, fill=CAP_TEXT + (255,), anchor="lm")
        x += w + gap
        if i < len(parts) - 1:
            d.text((x, 4 * SS + h / 2), "+", font=font, fill=CAP_TEXT + (220,), anchor="lm")
            x += plus + gap
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


def ring(radius, alpha):
    s = int(radius * 2 + 12) * SS
    im = Image.new("RGBA", (s, s))
    c, r = s / 2, radius * SS
    ImageDraw.Draw(im).ellipse((c - r, c - r, c + r, c + r), outline=GREEN + (int(255 * alpha),), width=5 * SS)
    return im.resize((s // SS, s // SS), Image.LANCZOS)


def faded(im, alpha):
    if alpha >= 1:
        return im
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    return out


def main():
    frames_dir, out_dir, name = sys.argv[1:4]
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(frames_dir, "track.json"), encoding="utf-8") as f:
        track = json.load(f)
    W, H = track["size"]
    fps, (ox, oy) = track["fps"], track["offset"]
    arrow = pointer()
    caps = {c[0]: keycaps(c[0]) for c in track["chips"]}
    chips = track["chips"]
    for i, c in enumerate(chips):           # a new key replaces the previous one
        if i + 1 < len(chips):
            c[2] = min(c[2], chips[i + 1][1] - 1)

    def xy(m):
        return ox + m[0], H - (oy + m[1])

    def frame(i):
        im = Image.open(os.path.join(frames_dir, f"f{i:05d}.png")).convert("RGB")
        for label, a, b in chips:
            if a <= i <= b:
                cut = any(c[1] == b + 1 for c in chips)
                alpha = min(1.0, (i - a + 2) / FADE, 1.0 if cut else (b - i + 1) / FADE)
                cap = faded(caps[label], alpha)
                im.paste(cap, ((W - cap.width) // 2, H - cap.height - 44), cap)
        for f, mx, my in track["clicks"]:
            age = i - f
            if 0 <= age < 14:
                k = age / 14
                r = ring(14 + 38 * math.sqrt(k), 1 - k)
                x, y = xy((mx, my))
                im.paste(r, (round(x - r.width / 2), round(y - r.height / 2)), r)
        x, y = xy(track["frames"][i]["m"])
        im.paste(arrow, (round(x) - 3, round(y) - 3), arrow)
        return im

    n = len(track["frames"])
    mp4 = os.path.join(out_dir, name + ".mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                            "-crf", "23", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p",
                            "-g", str(fps // 2), "-movflags", "+faststart", mp4], stdin=subprocess.PIPE)
    with ThreadPoolExecutor(8) as pool:
        for start in range(0, n, 32):
            for im in pool.map(frame, range(start, min(n, start + 32))):
                enc.stdin.write(im.tobytes())
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")
    frame(int(track.get("poster", 0.62) * (n - 1))).save(os.path.join(out_dir, name + ".jpg"), quality=88)
    steps = [{**s, "t": round(s["t"] / fps, 3)} for s in track["steps"]]
    with open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8") as f:
        json.dump({"op": track["op"], "title": track["title"], "duration": round(n / fps, 3), "steps": steps}, f,
                  indent=1)
    print(f"{mp4}: {n / fps:.1f}s, {os.path.getsize(mp4) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
