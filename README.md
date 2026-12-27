# DFDC frame extractor

Turn labelled MP4s into reproducible PNG samples using Python or C++17. Both backends use OpenCV and share the same metadata reader, worker pool and on-disk cache. Labels come from the input metadata. The tool does not infer whether a video is real.

## Try it locally

~~~sh
python -m pip install -r requirements.txt
python demo.py
~~~

Open the [interactive sampler](http://127.0.0.1:8785/) and change the stride. The server generates a 48-frame video and runs the Python extractor. At stride 10 the preview shows frames 0, 10, 20, 30 and 40. The optional local video preview stays in the browser and approximates timestamps at 24 fps.

## Extract a batch

Use Python 3.12. Put your MP4 files and a UTF-8 metadata.json in the same folder. Example metadata for two clips follows.

~~~json
{
  "a.mp4": {"label": "REAL"},
  "b.mp4": {"label": "FAKE", "original": "a.mp4"}
}
~~~

~~~sh
python frameFilter.py clips frames --workers 4 --stride 10 --limit 3000
python audit.py clips frames
~~~

~~~mermaid
flowchart LR
    A[MP4 files] --> C[Match labels]
    B[metadata.json] --> C
    C --> D[Sort and limit]
    D --> E{Cache valid?}
    E -->|Yes| F[Skip]
    E -->|No| G[Python or C++ sampler]
    G --> H[PNG files and manifest]
    H --> I[Archive audit]
~~~

- **Selection** · Only files labelled REAL or FAKE count toward the limit. Unlabelled files no longer displace eligible clips.
- **Sampling** · Start at frame zero and write up to ten frames per clip. A 24-frame video at stride 10 yields indices 0, 10 and 20.
- **Recovery** · Each clip has a directory such as frames/REAL/a.mp4/ with a complete.json manifest. Reruns check source size, modification time, engine, sampling settings and PNG sizes. Missing or truncated files trigger re-extraction. Same-size corruption requires a separate integrity check.
- **Failures** · The batch continues past broken clips, reports counts as JSON and returns a nonzero exit code if any selected clip failed.
- **Audit** · Check counts, empty files, duplicate indices and label mismatches without printing filenames. Pass multiple roots to include legacy real_frames and fake_frames folders alongside newer output, e.g. python audit.py clips archive frames. The audit checks names and sizes without decoding the images.

## Native backend and benchmark

The [C++ module](frameFilter.cpp) releases the Python GIL during decoding and PNG encoding. Use the native image to keep both engines on the same OpenCV build. Run the following in a POSIX shell with Docker.

~~~sh
docker build -t dfdc-native -f Dockerfile.native .
docker run --rm --network none -v "$PWD/clips:/clips:ro" dfdc-native benchmark.py /clips --limit 8 --workers 2 --rounds 4 --stride 10
~~~

The benchmark alternates engine order and uses fresh output directories every round. It times extraction including PNG writes, then checks the relative paths and every decoded pixel outside the timed section. Any mismatch fails the run.

### Local comparison

With OpenCV 4.6.0 in Docker Desktop, both engines produced **identical pixels in all 320 frame comparisons**. Each round sampled the same eight labelled videos, with ten PNGs per clip and two workers.

| Backend | Round 1 | Round 2 | Round 3 | Round 4 | Median |
| --- | ---: | ---: | ---: | ---: | ---: |
| Python | 5.57 s | 4.96 s | 3.90 s | 4.32 s | 4.64 s |
| C++17 | 5.20 s | 4.49 s | 4.34 s | 4.28 s | 4.42 s |

The timing ranges overlap. Both engines use OpenCV for decoding and encoding, and disk caching affects repeated reads. Choose Python for the simplest installation. Benchmark your own footage before choosing C++ for speed.

### Save extracted frames

To keep the output, mount a directory writable by the container user (UID 10001).

~~~sh
docker run --rm --network none -v "$PWD/clips:/clips:ro" -v "$PWD/frames:/frames" dfdc-native frameFilter.py /clips /frames --engine cpp --workers 2
~~~

On Debian Bookworm, the packages listed in [Dockerfile.native](Dockerfile.native) also support a local build with sh build-native.sh and the system Python interpreter.

## Existing checks

~~~sh
python -m unittest -v
docker build -t frames .
docker run --rm frames
~~~

## License

[MIT](LICENSE) for the author’s original contributions only. This permission applies only to original material owned by Vagif Ismayilov. It does not cover other contributors' work, third-party code, competition frameworks, datasets, models, artwork or external services. Their respective terms continue to apply.
