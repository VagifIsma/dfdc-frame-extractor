import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import cv2
import numpy as np
from frameFilter import process_video


class FrameTests(unittest.TestCase):
    def test_sampling_recovery_and_cache(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / 'clip.v1.mp4'
            labels = {video.name: {'label': 'FAKE'}}
            writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*'mp4v'), 12, (64, 48))
            self.assertTrue(writer.isOpened())
            for n in range(24):
                writer.write(np.full((48, 64, 3), n*10, np.uint8))
            writer.release()
            out = root / 'out'
            self.assertEqual(process_video(video, {}, out), 'unlabelled')
            self.assertFalse(out.exists())
            self.assertEqual(process_video(video, labels, out), 'extracted')
            frames = sorted(out.rglob('*.png'))
            self.assertEqual(len(frames), 3)
            self.assertEqual(process_video(video, labels, out), 'cached')
            frames[1].unlink()
            self.assertEqual(process_video(video, labels, out), 'extracted')
            self.assertTrue(frames[1].exists())
            process_video(video, labels, out, 1)
            self.assertEqual(len(list(out.rglob('*.png'))), 10)

    def test_corrupt_video(self):
        with TemporaryDirectory() as directory:
            video = Path(directory) / 'bad.mp4'
            video.write_bytes(b'corrupt')
            with self.assertRaises(ValueError):
                process_video(video, {video.name: {'label':'REAL'}}, video.parent)
            self.assertFalse(list(video.parent.rglob('complete.json')))
