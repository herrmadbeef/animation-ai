"""Word-timed transcript of a clip's narration with Whisper, to check what H3 actually said.

Needs torch + transformers, so run it with the ComfyUI venv Python (not the standalone one):
  D:\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI\.venv\Scripts\python.exe transcribe.py clip.mp4 [...]
The first run downloads openai/whisper-small.en (~1 GB) to the Hugging Face cache.
"""
import sys

import av
import numpy as np
from transformers import pipeline


def load(path):
    r = av.AudioResampler(format="flt", layout="mono", rate=16000)
    with av.open(path) as c:
        return np.concatenate([rf.to_ndarray()[0] for f in c.decode(audio=0) for rf in r.resample(f)])


def main():
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small.en", device=-1)
    for path in sys.argv[1:]:
        out = asr({"raw": load(path), "sampling_rate": 16000}, return_timestamps="word")
        print(f"== {path}\n{out['text'].strip()}")
        print("  " + " ".join(f"{c['text'].strip()}@{c['timestamp'][0]:.2f}-{c['timestamp'][1]:.2f}"
                              for c in out["chunks"]))


if __name__ == "__main__":
    main()
