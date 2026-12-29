#!/usr/bin/env python3
"""find_moments.py - pencari kandidat momen klip, buatan sendiri.

Input: file transkrip .srt/.vtt/.json (hasil faster-whisper/Whisper), atau
file video/audio langsung (ditranskrip lokal pakai faster-whisper kalau
terpasang). Output: clip_plan.json berisi kandidat momen terurut skor,
plus segments.txt siap pakai untuk build_split_clip.sh.

Skor momen dari tiga sinyal:
1. Kata pemicu (Indonesia + Inggris): tawa, kaget, seruan, kata viral.
2. Kepadatan omongan: kata per detik di atas rata-rata = lagi seru.
3. Tanda seru / huruf kapital di transkrip = volume naik.

Tidak ada data yang dikirim keluar. Semua lokal.
"""
import argparse
import json
import re
import sys
from pathlib import Path

TRIGGER_WORDS = {
    # tawa / reaksi
    "haha": 3, "wkwk": 3, "ngakak": 3, "lucu": 2, "gila": 2, "anjir": 2,
    "anjing": 2, "buset": 2, "astaga": 2, "ya ampun": 2, "kaget": 2,
    "wow": 2, "what": 1, "omg": 2, "oh my god": 3, "no way": 3,
    "hahaha": 3, "lol": 2, "insane": 2, "crazy": 2, "bro": 1,
    # momen penentu
    "menang": 2, "kalah": 2, "mati": 2, "dead": 2, "win": 2, "lose": 2,
    "akhirnya": 2, "finally": 2, "pertama kali": 2, "first time": 2,
    "rahasia": 2, "secret": 2, "jangan": 1, "stop": 1, "tunggu": 1,
    "wait": 1, "lihat": 1, "look": 1, "dengerin": 2, "listen": 2,
}


def parse_srt(text):
    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        timing = next((l for l in lines if "-->" in l), None)
        if not timing:
            continue
        start_s, end_s = [t.strip() for t in timing.split("-->")]

        def to_sec(t):
            t = t.replace(",", ".")
            parts = t.split(":")
            sec = float(parts[-1])
            if len(parts) >= 2:
                sec += int(parts[-2]) * 60
            if len(parts) >= 3:
                sec += int(parts[-3]) * 3600
            return sec

        body = " ".join(l for l in lines if "-->" not in l and not l.isdigit())
        body = re.sub(r"<[^>]+>", "", body)
        if body:
            cues.append({"start": to_sec(start_s), "end": to_sec(end_s), "text": body})
    return cues


def load_cues(path):
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".srt", ".vtt"):
        return parse_srt(p.read_text(encoding="utf-8", errors="ignore"))
    if suffix == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        segments = data.get("segments", data if isinstance(data, list) else [])
        return [
            {"start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip()}
            for s in segments
            if s.get("text", "").strip()
        ]
    # video/audio: transkrip lokal
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit(
            "faster-whisper belum terpasang. Pasang di venv, atau kasih "
            "file transkrip .srt/.vtt/.json sebagai input."
        )
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _info = model.transcribe(str(p), vad_filter=True)
    return [
        {"start": s.start, "end": s.end, "text": s.text.strip()}
        for s in segments
        if s.text.strip()
    ]


def score_cue(cue, avg_wps):
    text = cue["text"]
    low = text.lower()
    score = 0.0
    hits = []
    for word, weight in TRIGGER_WORDS.items():
        if word in low:
            score += weight
            hits.append(word)
    score += text.count("!") * 1.5
    caps = sum(1 for w in text.split() if len(w) > 2 and w.isupper())
    score += caps * 1.0
    duration = max(cue["end"] - cue["start"], 0.1)
    wps = len(text.split()) / duration
    if avg_wps and wps > avg_wps * 1.4:
        score += 1.5
        hits.append("omongan_cepat")
    return score, hits


def find_moments(cues, min_dur=20, max_dur=60, top=15):
    if not cues:
        return []
    total_words = sum(len(c["text"].split()) for c in cues)
    total_time = max(cues[-1]["end"] - cues[0]["start"], 1)
    avg_wps = total_words / total_time
    scored = []
    for cue in cues:
        s, hits = score_cue(cue, avg_wps)
        scored.append({**cue, "score": s, "hits": hits})

    # Jendela geser: mulai dari cue berskor, lebarkan sampai min_dur,
    # jangan lewat max_dur. Skor jendela = jumlah skor cue di dalamnya.
    windows = []
    for i, cue in enumerate(scored):
        if cue["score"] <= 0:
            continue
        start = max(cue["start"] - 3, 0)  # konteks 3 detik sebelum hook
        end = cue["end"]
        total = cue["score"]
        hits = list(cue["hits"])
        j = i + 1
        while (
            j < len(scored)
            and end - start < min_dur
            and scored[j]["end"] - start <= max_dur
            and scored[j]["start"] - end <= 5  # jangan lompat jeda sunyi panjang
        ):
            end = scored[j]["end"]
            total += scored[j]["score"]
            hits += scored[j]["hits"]
            j += 1
        if end - start >= min(min_dur, 8):
            windows.append(
                {
                    "start": round(start, 2),
                    "end": round(end, 2),
                    "duration": round(end - start, 2),
                    "score": round(total, 2),
                    "hits": sorted(set(hits)),
                    "hook": cue["text"][:120],
                    "transcript": " ".join(
                        c["text"] for c in scored[i:j]
                    )[:600],
                }
            )

    windows.sort(key=lambda w: -w["score"])
    picked = []
    for w in windows:
        overlap = any(
            not (w["end"] <= p["start"] or w["start"] >= p["end"]) for p in picked
        )
        if not overlap:
            picked.append(w)
        if len(picked) >= top:
            break
    picked.sort(key=lambda w: w["start"])
    return picked


def main():
    ap = argparse.ArgumentParser(description="Cari kandidat momen klip dari transkrip/video.")
    ap.add_argument("input", help="file .srt/.vtt/.json atau video/audio")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--min-duration", type=float, default=20)
    ap.add_argument("--max-duration", type=float, default=60)
    ap.add_argument("--out", default="clip_plan.json")
    args = ap.parse_args()

    cues = load_cues(args.input)
    moments = find_moments(cues, args.min_duration, args.max_duration, args.top)
    Path(args.out).write_text(
        json.dumps({"source": args.input, "moments": moments}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    seg_path = Path(args.out).with_name("segments.txt")
    seg_path.write_text(
        "\n".join(f"{m['start']} {m['duration']}" for m in moments) + "\n",
        encoding="utf-8",
    )
    print(f"{len(cues)} cue dibaca, {len(moments)} kandidat momen -> {args.out}, {seg_path}")
    for m in moments:
        print(f"  {m['start']:7.1f}s  dur {m['duration']:5.1f}s  skor {m['score']:5.1f}  {m['hook']}")


if __name__ == "__main__":
    main()
