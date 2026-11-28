import os
import subprocess
from pathlib import Path

PIN = "66ad8099e12188ece0d3fe45e661dbc01880813b"


def root():
    base = Path(os.environ.get("APPWORLD_ROOT", "~/.local/share/simbench/appworld")).expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    if base.is_relative_to(repo):
        raise ValueError("APPWORLD_ROOT must be outside the benchmark repository")
    os.environ["APPWORLD_ROOT"] = str(base)
    import appworld

    source = Path(appworld.__file__).resolve().parents[2]
    revision = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    if revision != PIN or (base / "data/version.txt").read_text().strip() != "0.1.0":
        raise ValueError("Expected pinned editable AppWorld checkout and data version 0.1.0")
    return base
