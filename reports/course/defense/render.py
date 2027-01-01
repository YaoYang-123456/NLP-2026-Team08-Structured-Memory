"""Render an offline evidence walkthrough and captions, with no live model calls."""

import csv
import json
import subprocess
import sys
import wave
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
SCENES = json.loads((ROOT / "scenes.json").read_bytes())
BLUE, NAVY, TEAL, GRAY = "#165d9e", "#112f4e", "#007665", "#4e677f"
ARMS = ["guide-base4096", "guide-alone2048", "guide-alone4096"]
W, H, RATE = 1920, 1080, 22050


def csvdata(file):
    with (ROOT.parent / "results" / file).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


results = {r["arm"]: r for r in csvdata("summary.csv")}
items = {(r["arm"], r["sample_id"], int(r["qa_index"])): r for r in csvdata("fresh.csv")}
camp = [items[a, "conv-44", 22] for a in ARMS]
keys = [items[a, "conv-49", 32] for a in ARMS[1:] + ARMS[:1]]


def text(x, y, s, size=36, color=NAVY, bold=False, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(s)}</text>'


def rect(x, y, w, h, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'


def split(line):
    if len(line) <= 38:
        return [line]
    breaks = [k + 1 for k, c in enumerate(line) if c in "。？，" and max(k + 1, len(line) - k - 1) <= 40]
    mid = min(breaks, key=lambda k: abs(k - len(line) / 2)) if breaks else len(line) // 2
    return [line[:mid], line[mid:]]


def frame(i, active):
    label, title, *body, lines = SCENES[i]
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="Noto Sans CJK SC">',
        rect(0, 0, W, H, "white"),
        rect(0, 0, W, 10, "#e1eaf2"),
        rect(0, 0, 64 * (3 * i + active + 1), 10, TEAL),
        text(100, 91, "08   /   结构化事件记忆", 32, BLUE, True),
        text(1820, 91, f"实验记录回放     ·     合成旁白      {i + 1:02} / 10", 29, GRAY, False, "end"),
        text(100, 185, label, 34, TEAL, True),
        text(100, 280, title, 66, NAVY, True),
    ]
    if i in (3, 5, 6, 7, 8):
        values = {
            3: [int(r["events"]) for r in camp],
            5: [int(r["events"]) for r in keys],
            6: [int(r["prompt_tokens"]) for r in keys],
            7: [int(results[a]["prompt_tokens"]) for a in ARMS],
            8: [362, 181, 362],
        }[i]
        cap = {
            3: "直接选入的事件数",
            5: "直接选入的事件数",
            6: "单题实际输入 token",
            7: "100 题实际输入 token",
            8: "各阶段或方案的调用次数",
        }[i]
        svg.append(text(1812, 350, "条形长度  /  " + cap, 26, GRAY, False, "end"))
        for j, (name, lead, desc) in enumerate(body):
            y = 380 + 152 * j
            color = TEAL if active == j else BLUE
            if j == active:
                svg += [rect(96, y, 1728, 136, "#ebf7f4"), rect(96, y, 8, 136, TEAL)]
            svg += [
                text(138, y + 60, name, 36, color, True),
                text(530, y + 60, lead, 41, NAVY, True),
                text(530, y + 111, desc, 31, GRAY),
                rect(1230, y + 58, 500, 20, "#dce7ee"),
                rect(1230, y + 58, int(500 * values[j] / max(values)), 20, color),
            ]
    else:
        svg += [rect(174, 433, 1550, 4, "#ccdce9")]
        for j, (name, lead, desc) in enumerate(body):
            x = 123 + j * 577
            color = TEAL if active == j else BLUE
            if j == active:
                svg += [rect(x - 24, 498, 550, 282, "#edf8f5"), rect(x - 24, 498, 550, 7, TEAL)]
            svg += [
                f'<circle cx="{x + 50}" cy="434" r="43" fill="{color}"/>',
                text(x + 50, 448, str(j + 1), 38, "white", True, "middle"),
                text(x, 578, name, 34, color, True),
                text(x, 666, lead, 40, NAVY, True),
                text(x, 732, desc, 30, GRAY),
            ]
    if i in (3, 5, 6):
        row = (camp if i == 3 else keys)[active]
        hint = (
            f"已用证据   {int(row['proxy']):,} token      /      直接命中来源   {row['event_hits']} 份      /      实际输入   {int(row['prompt_tokens']):,}      /      判分   "
            + ("正确" if row["correct"] == "True" else "错误")
        )
        svg.append(text(100, 845, hint, 26, GRAY))
    if i == 4:
        svg.append(
            text(
                100,
                837,
                "原始记录    2023-08-04   11:05      /      conv-44   D14:1      /      模型输入第 19 条证据",
                27,
                GRAY,
            )
        )
    svg += [rect(100, 867, 1720, 2, "#dfe8ee")]
    subs = split(lines[active])
    for n, t in enumerate(subs):
        svg.append(text(960, 979 - 29 * (len(subs) - 1) + n * 61, t, 41, NAVY, False, "middle"))
    return "".join(svg) + "</svg>"


def stamp(samples):
    s, ms = divmod(round(samples * 1000 / RATE), 1000)
    return f"{s // 3600:02}:{s // 60 % 60:02}:{s % 60:02},{ms:03}"


def main(folder):
    if [int(r["events"]) for r in camp + keys] != [32, 40, 83, 42, 86, 36]:
        raise ValueError("Case data changed. Update the narration.")
    if [(int(results[a]["correct"]), int(results[a]["prompt_tokens"])) for a in ARMS] != [
        (70, 435679),
        (68, 230997),
        (70, 439824),
    ]:
        raise ValueError("Summary changed. Update the narration.")
    total = 0
    captions = []
    pictures = ["ffconcat version 1.0"]
    with wave.open(str(folder / "narration.wav"), "wb") as track:
        track.setparams((1, 2, RATE, 0, "NONE", ""))
        for i, scene in enumerate(SCENES):
            for j, line in enumerate(scene[-1]):
                idx = i * 3 + j
                svg = folder / f"{idx:02}.svg"
                svg.write_text(frame(i, j))
                subprocess.run(
                    ["rsvg-convert", str(svg), "-o", str(svg.with_suffix(".png"))], check=True
                )
                with wave.open(str(svg.with_suffix(".wav")), "rb") as segment:
                    if (segment.getframerate(), segment.getsampwidth(), segment.getnchannels()) != (
                        RATE,
                        2,
                        1,
                    ):
                        raise ValueError("Expected 22050 Hz mono PCM16")
                    frames = segment.getnframes()
                    track.writeframes(segment.readframes(frames))
                end = total + frames
                captions += [str(idx + 1), f"{stamp(total)} --> {stamp(end)}", *split(line), ""]
                pause = round(RATE * (0.58 if j == 2 else 0.24))
                track.writeframes(b"\0\0" * pause)
                total = end + pause
                pictures += [f"file '{idx:02}.png'", f"duration {(frames + pause) / RATE:.7f}"]
    (folder / "demo.srt").write_text("\n".join(captions) + "\n", encoding="utf-8")
    (folder / "frames.ffconcat").write_text("\n".join(pictures + [pictures[-2]]) + "\n")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            "frames.ffconcat",
            "-i",
            "narration.wav",
            "-vf",
            "fps=25,format=yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-threads",
            "6",
            "-preset",
            "veryfast",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=10",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            "-shortest",
            "demo.mp4",
        ],
        cwd=folder,
        check=True,
    )
    print(f"10 scenes, {total / RATE:.2f}s")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
