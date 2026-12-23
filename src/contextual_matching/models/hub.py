"""Load Hugging Face models from the project's own folder, downloading only what is missing."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from huggingface_hub import snapshot_download

from ..config import HUB_CACHE_DIR

T = TypeVar("T")

# Copies of the weights for other frameworks.
UNUSED_FILES = ["*.h5", "*.msgpack", "*.ot", "*.onnx", "onnx/*", "openvino/*"]


def load_from_hub(load: Callable[[str], T], name: str) -> T:
    """Call ``load`` with the local folder of model ``name``, downloading the model if needed.

    Loading by name instead would contact Hugging Face every time and, without a connection, retry
    each file for a long time before using the local copy.
    """
    try:
        return load(snapshot_download(name, cache_dir=HUB_CACHE_DIR, local_files_only=True))
    except (OSError, ValueError):  # not downloaded yet, or an interrupted download
        return load(snapshot_download(name, cache_dir=HUB_CACHE_DIR, ignore_patterns=UNUSED_FILES))
