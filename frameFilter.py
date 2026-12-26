"""Extract labelled DFDC frames in parallel. Labels come from metadata.json."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import cv2

MAX_FRAMES_PER_VIDEO = 10
NUM_THREADS = 8
MAX_VIDEOS = 3000


def process_video(video_path, metadata, output, stride=10):
    label = metadata.get(video_path.name, {}).get("label")
    if label not in {"REAL", "FAKE"}:
        return "unlabelled"
    target = output / label / video_path.name
    marker = target / "complete.json"
    stat = video_path.stat()
    key = [stat.st_size, stat.st_mtime_ns, stride, MAX_FRAMES_PER_VIDEO]
    if marker.is_file():
        cached = json.loads(marker.read_text())
        if cached["key"] == key and all((target / f).is_file() for f in cached["files"]):
            return "cached"
    if target.exists() and not marker.exists():
        raise FileExistsError(f"Refusing to overwrite unmanaged folder {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        frame_dir = Path(temp)
        cap = cv2.VideoCapture(str(video_path))
        try:
            expected = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            count = 0
            extracted_frames = 0
            while cap.isOpened() and extracted_frames < MAX_FRAMES_PER_VIDEO:
                ret, frame = cap.read()
                if not ret:
                    break
                if count % stride == 0:
                    frame_path = frame_dir / f"frame_{count:04d}.png"
                    if not cv2.imwrite(str(frame_path), frame):
                        raise OSError(f"Cannot write {frame_path}")
                    extracted_frames += 1
                count += 1
        finally:
            cap.release()
        if not extracted_frames or (extracted_frames < MAX_FRAMES_PER_VIDEO and count < expected):
            raise ValueError(f"Cannot fully decode {video_path.name}")
        names = sorted(f.name for f in frame_dir.glob("*.png"))
        manifest = json.dumps({"key": key, "files": names})
        (frame_dir / "complete.json").write_text(manifest)
        if not target.exists():
            frame_dir.rename(target)
        else:
            for name in names:
                (frame_dir / name).replace(target / name)
            for name in set(cached["files"]) - set(names):
                if Path(name).name == name and name.startswith("frame_") and name.endswith(".png"):
                    (target / name).unlink(missing_ok=True)
            (frame_dir / "complete.json").replace(marker)
    return "extracted"


def main():
    from collections import Counter
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stride", type=int, default=10)
    parser.add_argument("--workers", type=int, default=NUM_THREADS)
    args = parser.parse_args()
    if min(args.stride, args.workers) < 1:
        parser.error("stride and workers must be positive")
    metadata = json.loads((args.source / "metadata.json").read_text(encoding="utf-8"))
    videos = sorted(args.source.glob("*.mp4"))[:MAX_VIDEOS]
    if not videos:
        parser.error("No .mp4 files found")
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        print(dict(Counter(executor.map(
            lambda v: process_video(v, metadata, args.output, args.stride), videos))))


if __name__ == "__main__":
    main()
