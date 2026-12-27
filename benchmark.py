"""Compare both engines on the same input without reusing extracted frames."""
import argparse
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import cv2
import numpy as np

from frameFilter import run_batch, select_clips


def compare(left, right):
    def names(root):
        return {p.relative_to(root) for p in root.rglob("*.png")}

    files = names(left)
    if not files or files != names(right):
        raise ValueError("Engines did not produce the same file set")
    for path in sorted(files):
        a = cv2.imread(str(left / path), cv2.IMREAD_UNCHANGED)
        b = cv2.imread(str(right / path), cv2.IMREAD_UNCHANGED)
        if a is None or b is None or not np.array_equal(a, b):
            raise ValueError("Decoded pixels differ")
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--stride", type=int, default=10)
    args = parser.parse_args()
    if min(args.limit, args.rounds, args.workers, args.stride) < 1:
        parser.error("Use positive integers")
    import _frames
    if cv2.__version__ != _frames.opencv_version:
        parser.error("Use matching OpenCV versions for a fair comparison")
    metadata, clips, _ = select_clips(args.source, args.limit)
    cv2.setNumThreads(1)
    times = {"python": [], "cpp": []}
    for i in range(args.rounds):
        with TemporaryDirectory() as tmp:
            for engine in (list(times) if i % 2 == 0 else list(reversed(times))):
                start = perf_counter()
                stats = run_batch(clips, metadata, Path(tmp)/engine, args.stride,
                                  args.workers, engine)
                elapsed = perf_counter() - start
                if stats["extracted"] != len(clips):
                    raise ValueError("A clip failed to decode")
                times[engine].append(round(elapsed, 4))
            count = compare(Path(tmp)/"python", Path(tmp)/"cpp")
    print(json.dumps(dict(opencv=cv2.__version__, clips=len(clips),
                          frames_per_engine_per_round=count,
                          workers=args.workers, stride=args.stride,
                          rounds=args.rounds, pixel_match=True, seconds=times,
                          median_seconds={k:round(median(v),4) for k,v in times.items()}),
                     indent=2))


if __name__ == "__main__":
    main()
