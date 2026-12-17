import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from plugins import media


CLIP = Path(__file__).resolve().parents[1] / "static/examples/clip.mp4"


def probe(path):
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height:format=duration",
                "-of",
                "json",
                str(path),
            ]
        )
    )


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "需要 FFmpeg")
class MediaTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def convert(self, tool, *paths, **params):
        folder = Path(tempfile.mkdtemp(dir=self.root))
        results = media.run("media_" + tool, list(paths) or [CLIP], params, folder)
        self.assertEqual(set(results), set(folder.iterdir()))
        self.assertTrue(all(item.stat().st_size for item in results))
        return results[0] if len(results) == 1 else results

    def test_transcode_and_mute_preserve_video(self):
        mkv = self.convert("transcode", fmt="mkv", size="854", quality="28")
        streams = probe(mkv)["streams"]
        self.assertEqual([s["codec_name"] for s in streams], ["h264", "aac"])
        self.assertEqual(streams[0]["width"], 854)
        self.assertEqual(streams[0]["height"] % 2, 0)
        self.assertEqual(probe(self.convert("mute", mkv))["streams"], streams[:1])

    def test_batch_audio_and_audio_only_trim(self):
        copy = self.root / "-转录 %s.MP4"
        shutil.copyfile(CLIP, copy)
        wav, wav2 = self.convert("audio", copy, CLIP, fmt="wav")
        self.assertNotEqual(wav, wav2)
        self.assertEqual(copy.read_bytes(), CLIP.read_bytes())
        self.assertEqual(
            probe(wav)["streams"], [{"codec_name": "pcm_s16le", "codec_type": "audio"}]
        )
        sound = probe(self.convert("trim", wav, start=1, duration=2))
        self.assertEqual(sound["streams"][0]["codec_name"], "mp3")
        self.assertAlmostEqual(float(sound["format"]["duration"]), 2, delta=0.1)

    def test_time_and_speed(self):
        trimmed = self.convert("trim", start=1.2, duration=2.5)
        self.assertAlmostEqual(float(probe(trimmed)["format"]["duration"]), 2.5, delta=0.1)
        fast = probe(self.convert("speed", trimmed, rate="2"))
        self.assertEqual([s["codec_type"] for s in fast["streams"]], ["video", "audio"])
        self.assertAlmostEqual(float(fast["format"]["duration"]), 1.25, delta=0.12)

    def test_gif_and_frame(self):
        with Image.open(self.convert("gif", start=1, duration=1, fps=6, size="320")) as im:
            self.assertEqual(im.size, (320, 180))
            self.assertEqual(im.info["loop"], 0)
            self.assertEqual(im.n_frames, 6)
        with Image.open(self.convert("frame", start=2, fmt="png")) as im:
            self.assertEqual(im.size, (960, 540))
            self.assertEqual(im.format, "PNG")

    def test_subtitles_and_errors(self):
        srt = self.convert("subtitles").read_text(encoding="utf-8")
        self.assertIn("一叶白帆", srt)
        self.assertIn("00:00:02,000", srt)
        self.assertTrue(self.convert("subtitles", fmt="vtt").read_bytes().startswith(b"WEBVTT"))
        with self.assertRaisesRegex(ValueError, "字幕轨"):
            self.convert("subtitles", track=2)
        with self.assertRaisesRegex(ValueError, "音轨"):
            self.convert("audio", track=2)
        with self.assertRaisesRegex(ValueError, "超出"):
            self.convert("frame", start=6)

    def test_no_automatic_demuxing_or_external_protocols(self):
        for binary in ("ffmpeg", "ffprobe"):
            args = media._input(binary, "mov")
            self.assertIn(args[args.index("-protocol_whitelist") + 1], ("fd", "cache,pipe"))
            self.assertEqual(args[args.index("-format_whitelist") + 1], "mov")
            self.assertEqual(args[args.index("-enable_drefs") + 1], "0")
        path = self.root / "fake.mp4"
        for text in (
            f"ffconcat version 1.0\nfile '{CLIP}'\n",
            "#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nhttps://example.invalid/sample.ts\n",
        ):
            path.write_text(text)
            with self.assertRaises(ValueError):
                self.convert("frame", path)
        link = self.root / "link.mp4"
        link.symlink_to(CLIP)
        with self.assertRaises(ValueError):
            self.convert("frame", link)
        with self.assertRaises(ValueError):
            self.convert("gif", size="300,movie=sample.mp4")
        with self.assertRaises(ValueError):
            self.convert("frame", fmt="../out")

    def test_output_size_limit(self):
        with patch.object(media, "_MAX_BYTES", 32000), self.assertRaisesRegex(ValueError, "超过"):
            self.convert("audio", fmt="wav")

    def test_older_ffmpeg_seekable_pipe(self):
        # Remux without faststart, placing the index after the media data.
        path = self.root / "tail-index.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(CLIP), "-c", "copy", str(path)], check=True
        )
        media._input_protocol.cache_clear()
        self.addCleanup(media._input_protocol.cache_clear)
        with patch.object(media, "_execute", return_value=b"Input:\n cache\n pipe\nOutput:\n"):
            for binary in ("ffmpeg", "ffprobe"):
                self.assertEqual(media._input_protocol(binary)[1], "cache:pipe:0")
        with Image.open(self.convert("frame", path, start=4)) as im:
            self.assertEqual(im.format, "JPEG")
