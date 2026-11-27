"""Streamlit Community Cloud entrypoint for AcousticBench.

The research dataset is intentionally not committed to Git.  On the first
cloud start this entrypoint downloads the public CC BY 4.0 dataset from the
pinned Zenodo record, verifies its SHA-256 digest, and then launches the normal
dashboard.  Local development continues to use ``app/dashboard.py`` directly.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
for path in (ROOT, SRC):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from scripts.fetch_data import DATA_SHA256, DATA_URL, download, sha256_of  # noqa: E402


@st.cache_resource(show_spinner="Downloading and verifying the research dataset…")
def ensure_dataset() -> Path:
    """Return a verified local dataset, downloading it on a cold cloud start."""
    destination = ROOT / "Data.mat"
    if not destination.is_file():
        download(DATA_URL, destination)

    digest = sha256_of(destination)
    if digest != DATA_SHA256:
        destination.unlink(missing_ok=True)
        raise RuntimeError(
            "Dataset verification failed: "
            f"expected SHA-256 {DATA_SHA256}, received {digest}."
        )
    return destination


try:
    ensure_dataset()
except Exception as exc:  # noqa: BLE001 - render a useful cloud startup error
    st.error("AcousticBench could not prepare the published research dataset.")
    st.code(str(exc))
    st.markdown(
        "Dataset source: [Denk, Hackenberg & Husstedt (2026)]"
        "(https://doi.org/10.5281/zenodo.20023285), CC BY 4.0."
    )
    st.stop()

from app.dashboard import main  # noqa: E402

main()
