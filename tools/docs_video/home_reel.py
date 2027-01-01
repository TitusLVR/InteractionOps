"""python home_reel.py: the video on the home page of the docs, cut from the recordings in out/.

CLIPS: recording, first second, last second, width, x and y of the 4:3 crop (it leaves out the HUD on the right and
the key labels). The start times it prints go into data-t in docs/index.md."""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SITE = os.path.join(HERE, "..", "..", "docs", "video", "home")
CLIPS = [
    ("radial_array_fan", 0.5, 4.3, (1160, 210, 60)),
    ("inset", 6.0, 9.2, (1120, 210, 120)),
    ("easy_mod_array_caps", 6.3, 10.2, (1180, 165, 80)),
    ("falloff_twist", 9.3, 13.4, (1120, 360, 110)),
    ("hinge", 9.9, 14.0, (1120, 170, 90)),
]
FADE = 0.3


def main():
    os.makedirs(SITE, exist_ok=True)
    args, parts, start = [], [], 0.0
    for i, (name, a, b, (w, x, y)) in enumerate(CLIPS):
        args += ["-ss", str(a), "-t", str(b - a), "-i", os.path.join(OUT, name + ".mp4")]
        parts.append(f"[{i}:v]crop={w}:{w * 3 // 4}:{x}:{y},scale=1120:840,setsar=1,fps=60,settb=AVTB[c{i}]")
        if i:
            last = f"[x{i - 1}]" if i > 1 else "[c0]"
            parts.append(f"{last}[c{i}]xfade=transition=fade:duration={FADE}:offset={start:.3f}[x{i}]")
        print(f"{name}: {start + (FADE / 2 if i else 0):.2f}")
        start += b - a - FADE
    dst = os.path.join(SITE, "reel")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex", ";".join(parts),
                    "-map", f"[x{len(CLIPS) - 1}]", "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-g", "60",
                    "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", dst + ".mp4"], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "3", "-i", dst + ".mp4", "-frames:v", "1", "-q:v", "4",
                    dst + ".jpg"], check=True)
    print(f"{os.path.getsize(dst + '.mp4') / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
