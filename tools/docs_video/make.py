"""python make.py <story>: record a story in Blender, compose the video and a sheet of its frames.
python make.py <story> --draft 20: only the sheet, about 15 s. How to write a story: README.md.

Everything runs in throw-away user folders, so the real Blender setup is never touched."""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("IOPS_BLENDER", r"V:\SteamLibrary\steamapps\common\Blender\blender.exe")


def draft_sheet(frames, path):
    """Storyboard: every kept frame with its time, the last key and the pointer (a magenta dot)."""
    from PIL import Image, ImageDraw
    with open(os.path.join(frames, "track.json"), encoding="utf-8") as f:
        track = json.load(f)
    cells = []
    for file in sorted(glob.glob(os.path.join(frames, "f*.png"))):
        i = int(os.path.basename(file)[1:6])
        im = Image.open(file).convert("RGB")
        x, y = track["frames"][i]["m"]
        x, y = track["offset"][0] + x, im.height - track["offset"][1] - y
        ImageDraw.Draw(im).ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, 0, 255))
        im = im.resize((640, 360))
        keys = [c[0] for c in track["chips"] if c[1] <= i <= c[2]][-1:]
        step = [s["title"] for s in track["steps"] if s["t"] <= i][-1:]
        ImageDraw.Draw(im).text((8, 340), f"{i / track['fps']:.1f}s {step} {keys}".encode("ascii", "replace").decode(),
                                fill=(255, 255, 0))
        cells.append(im)
    sheet = Image.new("RGB", (640 * 3, 360 * ((len(cells) + 2) // 3)))
    for k, im in enumerate(cells):
        sheet.paste(im, (k % 3 * 640, k // 3 * 360))
    sheet.save(path, quality=88)
    print(f"{len(track['frames']) / track['fps']:.1f} s, storyboard: {path}")


def video_sheet(mp4, seconds, path):
    """12 frames of the finished video."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf",
                    f"fps=12/{seconds},scale=640:-2,tile=3x4", "-frames:v", "1", path], check=True)
    print("check sheet:", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--work", help="folder for frames (default: a temp folder)")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--draft", type=int, default=0, metavar="N",
                    help="storyboard only: keep every Nth frame, no video (about 15 s)")
    ap.add_argument("--keep-frames", action="store_true", help="a video takes about 1 GB of them")
    args = ap.parse_args()
    work = args.work or os.path.join(tempfile.gettempdir(), "iops_docs_video")
    frames = os.path.join(work, args.story)
    shutil.rmtree(frames, ignore_errors=True)
    os.makedirs(frames)
    user = tempfile.mkdtemp(prefix="iops_video_user_")
    env = dict(os.environ, BLENDER_USER_RESOURCES=user, IOPS_VIDEO_DRAFT=str(args.draft))
    for name in ("BLENDER_USER_SCRIPTS", "BLENDER_USER_EXTENSIONS", "BLENDER_USER_CONFIG"):
        env.pop(name, None)
    try:
        subprocess.run([BLENDER, "--factory-startup", "--enable-event-simulate", "--no-window-focus",
                        "-p", "60", "60", "1920", "1080", "--python", os.path.join(HERE, "recorder.py"),
                        "--", args.story, frames], env=env, check=True, timeout=540)
    finally:
        shutil.rmtree(user, ignore_errors=True)
    sheet = os.path.join(work, args.story + ".jpg")
    if args.draft:
        draft_sheet(frames, sheet)
    else:
        subprocess.run([sys.executable, os.path.join(HERE, "compose.py"), frames, args.out, args.story], check=True)
        with open(os.path.join(args.out, args.story + ".json"), encoding="utf-8") as f:
            seconds = json.load(f)["duration"]
        video_sheet(os.path.join(args.out, args.story + ".mp4"), seconds, sheet)
    if not args.keep_frames:
        shutil.rmtree(frames, ignore_errors=True)


if __name__ == "__main__":
    main()
