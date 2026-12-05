#!/usr/bin/env python3
"""Local-only speech-to-text for M1/Ls5. No upload to public cloud or GitHub.
Requires: pip install faster-whisper
Model downloaded on first run; select language ru.
Example:
 python transcribe_ls5.py --video "G:\\1\\FATHER_CODEX\\docs\\school\\media\\cybered\\m1\\ls5\\M1_Ls5_full.mp4" --model small
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
from datetime import timedelta

def stamp(seconds: float, srt: bool = False) -> str:
    ms = round(seconds * 1000)
    hh, ms = divmod(ms, 3600000)
    mm, ms = divmod(ms, 60000)
    ss, ms = divmod(ms, 1000)
    sep = "," if srt else "."
    return f"{hh:02}:{mm:02}:{ss:02}{sep}{ms:03}"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    parser = argparse.ArgumentParser(description="Transcribe authorized local lecture")
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--model", default="small", help="small or medium recommended")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda", "auto"])
    parser.add_argument("--compute-type", default="int8")
    args = parser.parse_args()
    video = args.video.resolve(strict=True)
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)
    segments, info = model.transcribe(str(video), language="ru", vad_filter=True, beam_size=5)
    segments = list(segments)
    output = video.parent
    transcript = output / "M1_Ls5_TRANSCRIPT_MACHINE_UNVERIFIED.txt"
    subtitles = output / "M1_Ls5_SUBTITLES_MACHINE_UNVERIFIED.srt"
    manifest = output / "M1_Ls5_ASR_PROVENANCE.txt"
    transcript.write_text("\n".join(f"[{stamp(s.start)}–{stamp(s.end)}] {s.text.strip()}" for s in segments), encoding="utf-8")
    subtitles.write_text("\n\n".join(f"{i}\n{stamp(s.start,True)} --> {stamp(s.end,True)}\n{s.text.strip()}" for i,s in enumerate(segments,1)), encoding="utf-8")
    manifest.write_text(f"source={video.name}\nsha256={sha256_file(video)}\nmodel={args.model}\ndevice={args.device}\nlanguage={info.language}\nstatus=ASR_UNVERIFIED\n", encoding="utf-8")
    print("Transcription needs human review. Outputs:", transcript, subtitles, manifest, sep="\n")

if __name__ == "__main__":
    main()
