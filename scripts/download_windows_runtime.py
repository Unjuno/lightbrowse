"""Install the pinned Windows CPU runtime in a local Lightbrowse model store."""
import argparse
import hashlib
from pathlib import Path
import tempfile
import urllib.request
import zipfile

URL = "https://github.com/ggml-org/llama.cpp/releases/download/b12651/llama-b12651-bin-win-cpu-x64.zip"
DIGEST = "b2d794fa7587aba29f654d717ff9b73e31caeabf50a7766692903008bbe0855d"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, type=Path)
    root = parser.parse_args().model_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = root / "llama-runtime-b12651"
    marker = "lightbrowse-archive-sha256.txt"
    if target.exists():
        stamp = target / marker
        if (
            (target / "llama-server.exe").is_file()
            and stamp.is_file()
            and stamp.read_text(encoding="ascii").strip() == DIGEST
        ):
            print(f"Runtime already installed in {target}")
            return
        parser.exit(1, f"Existing runtime directory has no matching installer record: {target}\n")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        archive = Path(tmp) / "runtime.zip"
        urllib.request.urlretrieve(URL, archive)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
                raise ValueError("Runtime archive failed SHA-256 verification")
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(Path(tmp) / "unpacked")
        server, = (Path(tmp) / "unpacked").rglob("llama-server.exe")
        (server.parent / marker).write_text(DIGEST + "\n", encoding="ascii")
        server.parent.rename(target)
    print(target)


if __name__ == "__main__":
    main()
