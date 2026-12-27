# DFDC frame extractor

This preprocessing stage of a deepfake detection project converts labelled clips to PNG frames in parallel. The training data and classifier are outside this repository.

## Interactive demo

After installing the requirements run `python demo.py` and open [the sampler](http://127.0.0.1:8785/). Adjust the stride to run the OpenCV extractor on a generated 48-frame video. An optional local clip is previewed entirely in the browser using approximate timestamps at a nominal 24 fps. The preview never uploads the clip or classifies its contents.

```mermaid
flowchart LR
    MP4 --> Decoder[OpenCV] --> Samples --> Label{Metadata} --> REAL & FAKE
```

## Run with Python 3.12

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python frameFilter.py clips frames --stride 10 --workers 4
```

Place MP4 files and `metadata.json` in `clips/`. A minimal entry is `{"a.mp4":{"label":"REAL"}}`. The first 3,000 videos in filename order are considered. Sampling starts at frame zero and stops after ten images per clip. A 24-frame test clip produces frames 0, 10 and 20.

Each completed folder has a manifest. Rerunning skips intact samples and regenerates missing images. Run the synthetic tests in Docker with `docker build -t frames . && docker run --rm frames`.

## License

[MIT](LICENSE) for the author’s original contributions only. This permission applies only to original material owned by Vagif Ismayilov. It does not cover other contributors' work, third-party code, competition frameworks, datasets, models, artwork or external services. Their respective terms continue to apply.
