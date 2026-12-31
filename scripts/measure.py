"""Time one configuration under the same Forth harness. Run serially."""
import argparse
import csv
import hashlib
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
work = root / ".work"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("label", choices=["base", *map(str, range(8))])
parser.add_argument("output", type=Path)
parser.add_argument("--frames", type=int, default=600)
args = parser.parse_args()
if args.frames < 1:
    parser.error("frames must be positive")
baseline = args.label == "base"
cwd = work / ("base" if baseline else "current")
for path in ("emu/6502/bus.fs", "emu/z80/z80.fs", "emu/z80/cpu.fs",
             "include/zx-spectrum-audio.fs", "include/zx-ay-levels.fs",
             "emu/zx/48.rom", "emu/zx/128-0.rom", "emu/zx/128-1.rom"):
    if (work / "base" / path).read_bytes() != (work / "current" / path).read_bytes():
        raise SystemExit(f"Different input: {path}")
harness = (root / "bench/games.fs").read_bytes()
(cwd / "timing.fs").write_bytes(harness)
select = "" if baseline else f"{args.label} TO FAST-OPTIONS "
with args.output.open("x", newline="", encoding="utf-8") as out:
    writer = csv.writer(out)
    writer.writerow(["config", "model", "name", "frames", "total1", "total2", "total3",
                     "total4", "total5", "median_us", "source_sha256", "harness_sha256"])
    source = hashlib.sha256((cwd / "emu/zx/zx.fs").read_bytes()).hexdigest()
    for model, word, count in [(48, "ALL-GAMES", 6), (128, "ALL-128", 8)]:
        result = subprocess.run(["sigma", "timing.fs", "-e", f"{select}{args.frames} {word} BYE"],
                                cwd=cwd, check=True, text=True, stdout=subprocess.PIPE)
        lines = result.stdout.strip().splitlines()
        if len(lines) != count:
            raise ValueError(result.stdout)
        for line in lines:
            match = re.fullmatch(r"(\w+) total-us ((?:\d+ ){5})us/picture (\d+)", line.strip())
            if not match:
                raise ValueError(line)
            name, raw, median = match.groups()
            totals = list(map(int, raw.split()))
            if sorted(totals)[2] // args.frames != int(median):
                raise ValueError("Unexpected median")
            writer.writerow([args.label, model, name, args.frames, *totals, median, source,
                             hashlib.sha256(harness).hexdigest()])
            print(model, line, flush=True)
        out.flush()
