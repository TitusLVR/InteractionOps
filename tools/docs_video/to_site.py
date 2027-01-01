"""python to_site.py [story ...]: compress the videos in out/ and put them where the docs site looks for them.

With no names it takes every story in out/. The pages show them with docs/javascripts/demo.js."""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SITE = os.path.join(HERE, "..", "..", "docs", "video", "ops")


# Left edge of the tile on the home page, in pixels of the video; 210 for the others.
# The same number is in data-x in docs/index.md, for the video that plays in the tile.
THUMB_X = {"align_between_two": 370, "drop_it": 540, "uv_pipe": 350, "hidden_faces_overlay": 330,
           "zfight_overlay": 330, "nonplanar_overlay": 310, "fill_select": 300, "select_booleans": 285,
           "object_color": 80}


def thumb(dst):
    """The tile: 1200 x 900 of the video, 40 from the top. docs/stylesheets/home.css shows the same part."""
    x = THUMB_X.get(os.path.basename(dst), 210)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", dst + ".jpg", "-vf", f"crop=1200:900:{x}:40,scale=480:360",
                    "-quality", "82", dst + ".webp"], check=True)


def put(name):
    src, dst = os.path.join(OUT, name), os.path.join(SITE, name)
    # A key frame every half second, so that a jump to a step is quick.
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src + ".mp4", "-c:v", "libx264", "-preset", "slow",
                    "-crf", "28", "-g", "30", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", dst + ".mp4"],
                   check=True)
    shutil.copyfile(src + ".jpg", dst + ".jpg")
    thumb(dst)
    with open(src + ".json", encoding="utf-8") as f:
        data = json.load(f)
    with open(dst + ".json", "w", encoding="utf-8", newline="\n") as f:
        json.dump({"duration": data["duration"], "steps": data["steps"]}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return f"{name}: {os.path.getsize(src + '.mp4') / 1e6:.1f} -> {os.path.getsize(dst + '.mp4') / 1e6:.1f} MB"


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(f[:-4] for f in os.listdir(OUT) if f.endswith(".mp4"))
    os.makedirs(SITE, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        print(*pool.map(put, names), sep="\n")
