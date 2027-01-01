"""Operate the local UI, capture Chromium frames, and pace them to the narration."""

import argparse
import json
import os
import subprocess
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
HZ = 22050
LINES = (HERE / "walkthrough.txt").read_text().strip().splitlines()
# Screenshots normally omit the OS pointer. Follow real pointer events in the recorded tab.
CURSOR = """document.addEventListener('DOMContentLoaded', () => {
 const c = document.createElement('div');
 c.style.cssText = 'position:fixed;z-index:500;pointer-events:none;display:none;';
 c.innerHTML = '<svg width="68" height="68" viewBox="0 0 68 68"><circle cx="34" cy="34" r="23" fill="#2374db" fill-opacity=".14"/><path d="M33 32L34 58L41 52L47 64L53 61L46 49L56 48Z" fill="#09243d" stroke="#fff" stroke-width="2.1" stroke-linejoin="round"/></svg>';
 document.body.appendChild(c);
 document.addEventListener('mousemove',e=>{c.style.display='block';c.style.left=(e.clientX-34)+'px';c.style.top=(e.clientY-34)+'px'});
 document.addEventListener('mousedown',()=>{c.querySelector('circle').setAttribute('fill-opacity','.43')});
 document.addEventListener('mouseup',()=>{c.querySelector('circle').setAttribute('fill-opacity','.14')});
})"""


class Capture:
    def __init__(self, page, out):
        self.page, self.out = page, out
        self.frames = []
        self.pos = (760, 80)
        self.timeline = [[] for _ in LINES]
        self.errors = []
        page.on("pageerror", lambda err: self.errors.append(str(err)))

    def frame(self, seconds=0.06):
        file = f"frame{len(self.frames):04}.png"
        self.page.screenshot(path=self.out / file)
        self.frames.append(file)
        self.timeline[self.part].append([file, seconds])

    def point(self, x, y, steps=10):
        x0, y0 = self.pos
        for j in range(1, steps + 1):
            u = j / steps
            v = u * u * (3 - 2 * u)
            self.page.mouse.move(x0 + (x - x0) * v, y0 + (y - y0) * v)
            self.frame(0.048)
        self.pos = (x, y)

    def click(self, sel, rx=0.48, ry=0.5):
        item = self.page.locator(sel)
        item.wait_for(state="visible")
        box = item.bounding_box()
        self.point(box["x"] + box["width"] * rx, box["y"] + box["height"] * ry)
        self.page.mouse.down()
        self.frame(0.12)
        self.page.mouse.up()
        self.frame(0.18)

    def type(self, s, delay):
        for char in s:
            self.page.keyboard.type(char)
            self.frame(delay)

    def ready(self, count, tokens):
        self.page.locator(".answer").wait_for()
        assert self.page.locator(".summary strong").nth(1).inner_text() == str(count)
        assert self.page.locator(".summary strong").nth(2).inner_text() == f"{tokens:,}"
        self.frame()

    def search(self, term):
        self.click("#filter")
        self.type(term, 0.115)

    def scene(self, i):
        self.part = i
        p = self.page
        self.frame(0.38)
        if i == 0:
            self.point(197, 226)
        if i == 1:
            self.click('button[data-id="conv-44"]')
        if i == 2:
            question = p.locator("#suggest").inner_text()
            self.click("#query", 0.055)
            self.type(question, 0.073)
        if i == 3:
            self.click("#run")
            self.ready(40, 2327)
        if i == 4:
            self.point(639, 282)
        if i == 5:
            self.point(495, 569)
        if i == 6:
            self.search("camping")
            assert p.locator(".item").count() == 0
        if i == 7:
            self.point(988, 483)
        if i == 8:
            self.click('[data-mode="4k"]')
            self.ready(83, 4416)
            assert p.locator(".item").count() == 1
        if i == 9:
            self.point(495, 555)
        if i == 10:
            self.click('.item[data-index="18"]')
            assert "D14:1" in p.locator(".source").inner_text()
        if i == 11:
            self.point(902, 571)
        if i == 12:
            self.point(1100, 447)
        if i == 13:
            self.click('button[data-id="conv-49"]')
        if i == 14:
            self.click("#examples")
            self.timeline[i][-1][1] = 1.2
            self.click("#picker button:first-child")
            self.ready(86, 4410)
        if i == 15:
            self.point(426, 403)
        if i == 16:
            self.search("E41")
            self.click('.item[data-index="40"]')
            assert "D14:2" in p.locator(".source").inner_text()
        if i == 17:
            self.point(1203, 592)
            p.mouse.wheel(0, 160)
            p.wait_for_timeout(200)
            self.frame()
        if i == 18:
            self.click("#back")
            self.click("#filter")
            p.keyboard.press("Control+a")
            p.keyboard.press("Backspace")
            self.frame(0.54)
            self.click('[data-mode="mix"]')
            self.ready(36, 4368)
        if i == 19:
            self.search("keys")
        if i == 20:
            self.click('.item[data-index="0"]')
            assert "D6:13" in p.locator(".source").first.inner_text()
        if i == 21:
            self.point(1190, 624)
            for _ in range(10):
                p.mouse.wheel(0, 24)
                p.wait_for_timeout(28)
                self.frame(0.07)
        if i == 22:
            self.click('[data-mode="4k"]')
            self.ready(86, 4410)
            assert p.locator(".item").count() == 0
        if i == 23:
            self.click("#query", 0.34)
            p.keyboard.press("Control+a")
            self.frame(0.24)
            self.type("What does Evan often lose?", 0.12)
            self.click("#run")
            p.locator(".answer").wait_for()
            assert p.locator(".tag").inner_text() == "本地检索"
            self.frame()
        if i == 24:
            self.search("keys")
            assert p.locator(".item").count() == 3
        if i == 25:
            self.click('.item[data-index="53"]')
            assert "D6:13" in p.locator(".source").inner_text()
            self.point(1315, 510)
            p.mouse.wheel(0, 135)
            p.wait_for_timeout(250)
            self.frame()
        if self.errors:
            raise RuntimeError(self.errors)
        print(i, len(self.frames), flush=True)


def stamp(t):
    seconds, ms = divmod(round(t * 1000), 1000)
    return f"00:{seconds // 60:02}:{seconds % 60:02},{ms:03}"


def render(folder):
    timeline = json.loads((folder / "timeline.json").read_bytes())
    listing = ["ffconcat version 1.0"]
    captions = []
    burn_in = [
        """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans CJK SC,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,30,30,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
    ]
    t = 0
    with wave.open(str(folder / "voice.wav"), "wb") as output:
        output.setparams((1, 2, HZ, 0, "NONE", ""))
        for i, (line, sequence) in enumerate(zip(LINES, timeline, strict=True)):
            with wave.open(str(folder / f"{i:02}.wav"), "rb") as w:
                if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (HZ, 1, 2):
                    raise ValueError("Expected 22050 Hz mono PCM16")
                n = w.getnframes()
                output.writeframes(w.readframes(n))
            silence = int((1.15 if i == len(LINES) - 1 else 0.39) * HZ)
            output.writeframes(b"\0\0" * silence)
            duration = (n + silence) / HZ
            parts = [line]
            if len(line) > 32:
                mid = min(
                    [
                        k + 1
                        for k, c in enumerate(line)
                        if c in "。，？" and 8 < k < len(line) - 8
                    ]
                    or [len(line) // 2],
                    key=lambda k: abs(k - len(line) / 2),
                )
                parts = [line[:mid], line[mid:]]
            captions.extend(
                [str(i + 1), f"{stamp(t)} --> {stamp(t + duration - 0.04)}", *parts, ""]
            )
            start = stamp(t).replace(",", ".")[1:-1]
            end = stamp(t + duration - 0.04).replace(",", ".")[1:-1]
            burn_in.append(
                f"Dialogue: 0,{start},{end},Default,,0,0,0,,"
                + r"{\pos(960,1020)}"
                + r"\N".join(parts)
            )
            # Retain a reading pause on the final browser frame of each sentence.
            scale = min(1, (duration - 0.5) / sum(x[1] for x in sequence))
            spent = 0
            for j, (file, hold) in enumerate(sequence):
                length = hold * scale if j + 1 < len(sequence) else duration - spent
                listing += [f"file '{file}'", f"duration {length:.7f}"]
                spent += length
            t += duration
    (folder / "frames.ffconcat").write_text("\n".join(listing + [listing[-2]]) + "\n")
    (folder / "demo.srt").write_text("\n".join(captions) + "\n")
    (folder / "burn.ass").write_text("\n".join(burn_in) + "\n")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            "frames.ffconcat",
            "-i",
            "voice.wav",
            "-vf",
            "fps=25,pad=1920:1080:0:0:color=0x122A45,ass=burn.ass,format=yuv420p",
            "-c:v",
            "libx264",
            "-threads",
            "6",
            "-preset",
            "veryfast",
            "-crf",
            "16",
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
    print(f"{t:.2f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--port", type=int, default=8726)
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()
    if not args.render_only:
        with sync_playwright() as pl:
            browser = pl.chromium.launch(
                executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
            )
            page = browser.new_page(
                viewport={"width": 1440, "height": 720}, device_scale_factor=4 / 3
            )
            page.add_init_script(CURSOR)
            cap = Capture(page, args.out)
            page.goto(f"http://127.0.0.1:{args.port}/")
            page.locator("#suggest").wait_for()
            for i in range(len(LINES)):
                cap.scene(i)
            (args.out / "timeline.json").write_text(json.dumps(cap.timeline))
            browser.close()
    render(args.out)
