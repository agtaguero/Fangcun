"""Exercise stdin PNG recognition with the bundled engine and language data."""
import argparse
import io
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

DISTRIBUTIONS = ("debian:12-slim", "ubuntu:22.04", "ubuntu:24.04")


def sample(text, font):
    image = Image.new("RGB", (980, 160), "white")
    ImageDraw.Draw(image).text((34, 20), text, font=font, fill="black")
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def run(command, env, cwd, data=b""):
    result = subprocess.run(
        command, cwd=cwd, env=env, input=data, capture_output=True, timeout=30
    )
    if result.returncode or b"Error in " in result.stderr:
        raise RuntimeError(result.stderr.decode("utf-8", "replace"))
    return result.stdout.decode("utf-8").strip()


def check(command, cwd, env=None):
    languages = run([*command, "--list-langs"], env, cwd)
    if not {"eng", "chi_sim"}.issubset(languages.splitlines()):
        raise RuntimeError(languages)
    english = ImageFont.truetype("DejaVuSans.ttf", 64)
    chinese = ImageFont.truetype("NotoSansCJK-Regular.ttc", 64, index=2)
    for language, text, font in [
        ("eng", "INVOICE 45678", english),
        ("chi_sim", "方寸办公工具箱", chinese),
        ("chi_sim+eng", "办公文件 2026", chinese),
    ]:
        actual = run(
            [*command, "stdin", "stdout", "-l", language, "--psm", "7"],
            env,
            cwd,
            sample(text, font),
        )
        if "".join(text.split()) != "".join(actual.split()):
            raise RuntimeError(f"{language}: expected {text!r}, got {actual!r}")
        print(f"{language}  {actual}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path, nargs="?", default=Path("/tmp/fc-ocr"))
    parser.add_argument(
        "models", type=Path, nargs="?", default=Path(__file__).resolve().parents[2] / "tessdata"
    )
    parser.add_argument("--containers", action="store_true", help="Also use local Docker images")
    options = parser.parse_args()
    models = options.models.resolve()
    binaries = options.stage.resolve() / "bin"
    with tempfile.TemporaryDirectory() as tmp:
        env = {"HOME": tmp, "PATH": str(binaries), "TESSDATA_PREFIX": str(models)}
        check(["tesseract"], tmp, env)
        if not options.containers:
            return

        # Bind only public OCR dependencies, with no access to project documents.
        folder = Path(tmp) / "ocr"
        folder.mkdir(mode=0o755)
        folder.chmod(0o755)
        for path in [binaries / "tesseract", models / "eng.traineddata", models / "chi_sim.traineddata"]:
            target = folder / path.name
            shutil.copyfile(path, target)
            target.chmod(0o755 if path.name == "tesseract" else 0o644)
        for distro in DISTRIBUTIONS:
            print(distro, flush=True)
            command = [
                "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
                "--mount", f"type=bind,src={folder},dst=/ocr,readonly",
                "--env", "TESSDATA_PREFIX=/ocr", "-i", distro, "/ocr/tesseract",
            ]
            check(command, tmp)


if __name__ == "__main__":
    main()
