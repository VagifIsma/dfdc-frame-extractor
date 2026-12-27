"""Summarize DFDC inputs and archived or current PNG outputs without publishing names."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re


def audit(source, output, limit=3000, extra=()):
    meta = json.loads((source / "metadata.json").read_text(encoding="utf-8-sig"))
    clips = sorted(p.name for p in source.glob("*.mp4") if p.is_file())
    known = {name: meta[name]["label"] for name in clips
             if isinstance(meta.get(name), dict) and meta[name].get("label") in ("FAKE", "REAL")}
    labelled = Counter(known.values())
    good = defaultdict(set)
    problems = Counter()
    for label in ("REAL", "FAKE"):
        for folder in (root / sub for root in (output, *extra)
                       for sub in (label.lower() + "_frames", label)):
            for f in folder.glob("**/*.png"):
                m = re.fullmatch(r"(?:(.+)_)?frame_([0-9]+)\.png", f.name)
                if not m:
                    problems["unrecognized"] += 1
                    continue
                video = m[1]+".mp4" if m[1] else f.parent.name
                if video not in known:
                    problems["unmapped"] += 1
                elif known[video] != label:
                    problems["wrong_label"] += 1
                elif not f.stat().st_size:
                    problems["empty"] += 1
                elif int(m[2]) in good[video]:
                    problems["duplicate_index"] += 1
                else:
                    good[video].add(int(m[2]))
    total = sum(len(nums) for nums in good.values())
    paired = {meta[k].get("original") for k in known if known[k] == "FAKE"}
    return {
        "mp4": len(clips), "unlabelled": len(clips)-len(known),
        "labelled": dict(labelled),
        "with_frames": dict(Counter(known[k] for k in good)),
        "frames": {label: sum(len(v) for k, v in good.items() if known[k] == label)
                   for label in labelled},
        "valid_frame_names": total,
        "samples_per_clip": dict(Counter(map(len, good.values()))),
        "linked_originals": sum(known.get(k) == "REAL" for k in paired),
        "eligible_before_fix": sum(c in known for c in clips[:limit]),
        "eligible_after_fix": min(len(known), limit),
        "problems": dict(problems)
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("extra", nargs="*", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.source, args.output, extra=args.extra), indent=2))
