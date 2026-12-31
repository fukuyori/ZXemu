"""Compare two prepared roots using independent Sigma processes, no system ROMs.

python -B tests/perf_compare.py .work/base .work/current --options 0 1 2 4 7
Omit --options to compare the defaults. Temporary instrumentation is never timed.
"""
import argparse
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from compare_zx import image, keys

TESTS = Path(__file__).resolve().parent


def cases():
    for model in (48, 128):
        # First OUT at a non-sample boundary. Exercise compaction and repeated colors.
        yield model, "stripes", bytes.fromhex("3C E6 07 D3 FE 18 F9"), 3
        yield model, "beep", bytes.fromhex("EE 10 D3 FE 18 FA"), 3
        if model == 128:  # same OUT addresses both ULA and AY
            yield model, "overlap", bytes.fromhex("01 FC BF 3C ED 79 18 FB"), 3
        for seed in range(8):
            yield model, f"seed-{seed}", None, 34 if seed == 0 else 5


def prepare(root, work, options, fault):
    # Copy only code. Do not follow repository links to the user's ROMs.
    for name in ("emu/6502/bus.fs", "emu/z80/z80.fs", "emu/z80/cpu.fs",
                 "include/zx-ay-levels.fs", "include/zx-spectrum-audio.fs"):
        dest = work / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, dest)
    zx = work / "emu/zx"
    (zx / "tests").mkdir(parents=True)
    shutil.copyfile(TESTS / "replay.fs", zx / "tests/replay.fs")
    source = (root / "emu/zx/zx.fs").read_text(encoding="utf-8")
    marker = "ALSO Z80 ALSO SPECTRUM DEFINITIONS"
    if source.count(marker) != 1 or "ZX-OUT-EVENT!" not in source:
        raise ValueError("Cannot locate ZX audio event instrumentation points")
    hook = (TESTS / "perf-events.fs").read_text(encoding="utf-8")
    source = source.replace("ZX-OUT-EVENT!", "PERF-OUT").replace(marker, marker + "\n" + hook)
    (zx / "zx.fs").write_text(source, encoding="utf-8")
    driver = (TESTS / "perf.fs").read_text(encoding="utf-8")
    lines = [driver]
    if fault:
        lines.append("1 PERF-FAULT !" if fault == "events" else "2 PERF-FAULT !")
    if options is not None:
        lines.append(f"{options} TO FAST-OPTIONS")
    labels = []
    for n, (model, name, code, frames) in enumerate(cases()):
        rng = random.Random(451200 + n)
        data = bytearray(image(rng, model))
        if code:
            data[:len(code)] = code
        # Non-uniform VRAM and attributes make missed writes and FLASH changes visible.
        data[0x4000:0x5B00] = rng.randbytes(6912)
        if model == 128:
            pages = {0: data[49152:], 2: data[32768:49152], 5: data[16384:32768]}
            data = data[:16384] * 2 + b"".join(pages.get(i) or rng.randbytes(16384) for i in range(8))
        (work / f"{n}.img").write_bytes(data)
        lines.append(f'S" {n}.img" ' + ("IMAGE" if model == 48 else "IMAGE-128"))
        for frame in range(frames):
            lines.append(" ".join(map(str, keys(rng))) + " KEYS PERF-FRAME")
            labels.append((model, name, frame))
        if fault:
            break
    lines.append("OUT-CLOSE PERF-LOG @ CLOSE-FILE THROW BYE")
    (work / "run.fs").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return labels


def records(sigma, root, work, options=None, fault=None):
    labels = prepare(root, work, options, fault)
    proc = subprocess.run([sigma, "run.fs"], cwd=work, capture_output=True, text=True, timeout=120)
    if proc.returncode or len(proc.stdout.splitlines()) != len(labels):
        raise RuntimeError(f"Sigma exit {proc.returncode}: {proc.stderr[-800:]} {proc.stdout[-200:]}")
    with (work / "frames.bin").open("rb") as states, (work / "events.bin").open("rb") as events:
        for label, line in zip(labels, proc.stdout.splitlines()):
            inputs, header = line.split("=")
            count, samples, cpu, audio, pending = map(int, header.split())
            record = {"IN": inputs.split()}
            for field, size in (("events", 24 * count), ("pixels", 76800), ("PCM", 2 * samples),
                                ("CPU", cpu), ("RAM", 49152 if label[0] == 48 else 131072),
                                ("audio", audio + 16 + 22 * 8), ("pending", 24 * pending)):
                block = (events if field == "events" else states).read(size)
                if len(block) != size:
                    raise ValueError(f"{label}: truncated {field}")
                record[field] = block
            yield label, record
        if states.read(1) or events.read(1):
            raise ValueError("Trailing bytes in trace")


def compare(reference, candidate):
    for (label, old), (actual, new) in zip(reference, candidate, strict=True):
        if label != actual:
            raise ValueError(f"Different cases: {label}, {actual}")
        for field in old:
            a, b = old[field], new[field]
            if a != b:
                offset = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                raise AssertionError(field, label, offset, a[offset:offset+8], b[offset:offset+8])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--sigma", default="sigma")
    parser.add_argument("--options", nargs="+", type=int, choices=range(8), default=[None])
    args = parser.parse_args()
    sigma = shutil.which(args.sigma)
    if not sigma:
        parser.error("Sigma executable not found")
    with tempfile.TemporaryDirectory(dir=args.base.parent) as tmp:
        path = Path(tmp)
        reference = list(records(sigma, args.base, path / "base"))
        # Disturb only the first 48K stripes run. Check the exact frame, field and byte.
        first_run = reference[:next(cases())[3]]
        for field, offset in (("pixels", 0), ("events", 16)):
            try:
                compare(first_run, records(sigma, args.base, path / field, fault=field))
            except AssertionError as exc:
                if exc.args[:3] != (field, (48, "stripes", 0), offset):
                    raise
            else:
                raise AssertionError(f"Fault went undetected: {field}")
        print("Detected pixel + event-time faults")
        events = sum(len(row["events"]) // 24 for _, row in reference)
        pending = sum(len(row["pending"]) // 24 for _, row in reference)
        for n, options in enumerate(args.options):
            compare(reference, records(sigma, args.candidate, path / str(n), options))
            label = "default" if options is None else options
            print(f"FAST-OPTIONS={label}: {len(reference)} frames, {events} events, {pending} pending identical")


if __name__ == "__main__":
    main()
