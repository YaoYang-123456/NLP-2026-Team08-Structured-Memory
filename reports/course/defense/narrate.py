"""Local Chinese narration for the recorded replay, using the Huayan pinyin model."""

import argparse
import json
import re
import wave
from pathlib import Path

import numpy as np
import onnxruntime as ort
from pypinyin import Style, lazy_pinyin, load_phrases_dict

# Fix the readings of polyphonic words in the presentation.
load_phrases_dict(
    {
        "长对话": [["cháng"], ["duì"], ["huà"]],
        "切换": [["qiē"], ["huàn"]],
        "切回": [["qiē"], ["huí"]],
        "成行": [["chéng"], ["xíng"]],
        "都得": [["dōu"], ["děi"]],
    }
)


def phonemes(line, vocab):
    # Huayan pads between whole syllables, not between the initial, final and tone.
    ids = list(vocab["^"])
    for syllable in lazy_pinyin(
        line, style=Style.TONE3, neutral_tone_with_five=True, tone_sandhi=True
    ):
        match = re.fullmatch(
            r"(zh|ch|sh|[bpmfdtnlgkhjqxrzcsyw])?([a-zv]+)([1-5])", syllable
        )
        if match:
            initial, final, tone = match.groups()
            parts = [initial or "Ø", final, tone]
        else:
            parts = list(syllable)
        for part in parts + ["_"]:
            ids.extend(vocab[part])
    return ids + vocab["$"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--script", type=Path, help="One spoken sentence per line")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    config = json.loads(Path(str(args.model) + ".json").read_bytes())
    if config["phoneme_type"] != "pinyin":
        raise ValueError("Expected the Huayan pinyin voice")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    voice = ort.InferenceSession(
        str(args.model), options, providers=["CPUExecutionProvider"]
    )
    if args.script:
        lines = args.script.read_text().strip().splitlines()
        scenes = [[lines[i : i + 3]] for i in range(0, len(lines), 3)]
    else:
        scenes = json.loads(Path(__file__).with_name("scenes.json").read_bytes())
    for i, scene in enumerate(scenes):
        for j, line in enumerate(scene[-1]):
            ids = phonemes(line, config["phoneme_id_map"])
            data = {
                "input": np.array([ids], np.int64),
                "input_lengths": np.array([len(ids)], np.int64),
                "scales": np.array([0.5, 0.96, 0.333], np.float32),
            }
            audio = voice.run(None, data)[0].reshape(-1)
            peak = np.max(np.abs(audio))
            if not (0 < peak < float("inf")):
                raise ValueError("Silent or invalid voice output")
            with wave.open(str(args.out / f"{3 * i + j:02}.wav"), "wb") as target:
                target.setparams((1, 2, config["audio"]["sample_rate"], 0, "NONE", ""))
                target.writeframes((audio * (28500 / peak)).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
