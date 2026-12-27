"""Parallel DFDC extraction. Python owns the metadata, cache and worker pool."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import cv2

MAX_FRAMES_PER_VIDEO = 10
NUM_THREADS = 8
MAX_VIDEOS = 3000


def select_clips(source, limit):
    metadata = json.loads((source / "metadata.json").read_text(encoding="utf-8-sig"))
    if not isinstance(metadata, dict):
        raise ValueError("metadata.json must be an object keyed by filename")
    clips = sorted(v for v in source.glob("*.mp4") if v.is_file())
    labelled = [v for v in clips if isinstance(metadata.get(v.name), dict)
                and metadata[v.name].get("label") in ("REAL", "FAKE")]
    if not labelled:
        raise ValueError("No matching labelled .mp4 files")
    return metadata, labelled[:limit], len(clips) - len(labelled)


def sample_frames(path, stride, limit):
    cap = cv2.VideoCapture(str(path))
    try:
        index = 0
        expected = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        while index < stride * (limit - 1) + 1:
            ok, frame = cap.read()
            if not ok:
                if index == 0 or index < expected:
                    raise ValueError(f"Cannot fully decode {path.name}")
                break
            if index % stride == 0:
                yield index, frame
            index += 1
    finally:
        cap.release()


def extract_python(video, folder, stride, limit):
    for index, frame in sample_frames(video, stride, limit):
        path = folder / f"frame_{index:04d}.png"
        if not cv2.imwrite(str(path), frame):
            raise OSError(f"Cannot write {path}")


def process_video(video_path, metadata, output, stride=10, engine="python"):
    label = metadata.get(video_path.name, {}).get("label")
    if label not in {"REAL", "FAKE"}:
        return "unlabelled"
    target = output / label / video_path.name
    marker = target / "complete.json"
    stat = video_path.stat()
    key = [stat.st_size, stat.st_mtime_ns, stride, MAX_FRAMES_PER_VIDEO, engine]
    previous = set()
    if target.exists():
        if target.is_symlink() or not marker.is_file() or marker.is_symlink():
            raise FileExistsError(f"Refusing to overwrite unmanaged folder {target}")
        try:
            cached = json.loads(marker.read_text(encoding="utf8"))
        except (ValueError, UnicodeError):
            cached = {}
        if not isinstance(cached, dict):
            cached = {}
        files = cached.get("files")
        if isinstance(files, list) and files and all(
                isinstance(f, str) and re.fullmatch(r"frame_[0-9]{4,}\.png", f) for f in files):
            previous = set(files)
            if (cached.get("key") == key and cached.get("sizes") == [
                    (target/f).stat().st_size if (target/f).is_file() else -1 for f in files]
                    and all(size > 0 for size in cached["sizes"])):
                return "cached"
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        folder = Path(temp)
        if engine == "cpp":
            from _frames import extract
            extract(str(video_path), str(folder), stride, MAX_FRAMES_PER_VIDEO)
        else:
            extract_python(video_path, folder, stride, MAX_FRAMES_PER_VIDEO)
        names = sorted(f.name for f in folder.glob("*.png"))
        if not names:
            raise ValueError(f"No samples for {video_path.name}")
        record = dict(key=key, files=names, sizes=[(folder/f).stat().st_size for f in names])
        (folder / "complete.json").write_text(json.dumps(record), encoding="utf8")
        if not target.exists():
            folder.rename(target)
        else:
            marker.write_text("{}", encoding="utf8")
            for name in names:
                (folder / name).replace(target / name)
            for name in previous.difference(names):
                (target / name).unlink(missing_ok=True)
            (folder / "complete.json").replace(marker)
    return "extracted"


def run_batch(clips, metadata, output, stride, workers, engine):
    if engine == "cpp":
        try:
            import _frames
        except ImportError as exc:
            raise ValueError("Build the C++ backend first with sh build-native.sh") from exc

    def work(path):
        try:
            return process_video(path, metadata, output, stride, engine)
        except (OSError, ValueError, RuntimeError, cv2.error) as exc:
            print(f"{path.name}: {exc}", file=sys.stderr)
            return "failed"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return Counter(pool.map(work, clips))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stride", type=int, default=10)
    parser.add_argument("--workers", type=int, default=NUM_THREADS)
    parser.add_argument("--limit", type=int, default=MAX_VIDEOS)
    parser.add_argument("--engine", choices=["python", "cpp"], default="python")
    args = parser.parse_args()
    if min(args.stride, args.workers, args.limit) < 1:
        parser.error("stride, workers and limit must be positive")
    try:
        metadata, clips, skipped = select_clips(args.source, args.limit)
        counts = run_batch(clips, metadata, args.output, args.stride, args.workers, args.engine)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(selected=len(clips), unlabelled=skipped, **counts)))
    return int(bool(counts["failed"]))


if __name__ == "__main__":
    sys.exit(main())
