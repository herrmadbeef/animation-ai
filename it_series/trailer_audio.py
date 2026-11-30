"""Render the season trailer's narration + music bed with MiniMax H3 (the video part is thrown away).

  D:\\Comfy-Desktop\\ComfyUI-Installs\\ComfyUI\\standalone-env\\python.exe trailer_audio.py [--seed N]

H3 renders audio together with video, so this asks for a 15 s character-free landscape clip with the
trailer voiceover and the series music, at low resolution to keep it fast. Each run writes
output/trailer/audio_takes/take_<seed>.mp4; make_trailer.py uses the take named with --audio.
"""
import argparse
import random
import sys
from pathlib import Path

from generar_episodio import OUTPUT, HERE

sys.path.insert(0, str(HERE.parent / "hhsVbartlett"))
from generar_h3 import build_graph, frame_count, render  # noqa: E402

SECONDS = 15
VO_1 = "Ten IT basics, explained as stories you'll actually remember."
VO_2 = "IT in 30 Seconds. Starts January 5."

PROMPT = (
    "A slow gentle drift across a hand-painted storybook countryside at golden sunset: rolling green "
    "hills, a small village of cottages with red roofs, warm soft light. Only landscape and houses, the "
    "only movement is the slow drift and swaying grass. Hand-drawn 2D anime look, soft pastel colors.\n"
    "Audio: soft acoustic piano and gentle strings play from the very first second to the last, "
    "building gently and swelling to a warm uplifting lift in the final three seconds. "
    f'A calm, warm, friendly male narrator speaks two sentences, each exactly once, never repeated: at '
    f'about one second he says "{VO_1}" Then a short musical pause. At about eight seconds he says '
    f'"{VO_2}" After that only the music, swelling to its lift.\n'
    "No on-screen text, no subtitles, no letters or numbers anywhere in the image."
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--server", default="http://127.0.0.1:8188")
    p.add_argument("--seed", type=int)
    args = p.parse_args()
    seed = args.seed if args.seed is not None else random.randrange(2**48)
    out_dir = OUTPUT / "trailer" / "audio_takes"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"trailer audio: {SECONDS}s, seed {seed}")
    graph = build_graph(PROMPT, [], 384, 672, frame_count(SECONDS), seed, 6, True, "video/trailer_audio")
    dest = out_dir / f"take_{seed}.mp4"
    dest.write_bytes(render(args.server, graph).read_bytes())
    print(f"  -> {dest}")


if __name__ == "__main__":
    main()
