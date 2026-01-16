"""OTIO adapter for GES launch timeline description format.

This adapter allows reading and writing timelines in the ges-launch-1.0
command-line format used by GStreamer Editing Services.

Example format:
    +clip /path/to/media.mp4 start=0 duration=10.0 inpoint=5.0
    +clip /path/to/other.mp4 layer=1
    +title "Hello World" duration=3.0
"""

import os
import opentimelineio as otio

# Import native Rust module
from otio_ges_adapter import _native


def read_from_string(input_str: str) -> otio.schema.Timeline:
    """Read a GES launch format string and return an OTIO Timeline.

    Args:
        input_str: GES launch format timeline description

    Returns:
        OTIO Timeline object
    """
    # Parse GES format in Rust, get OTIO JSON back
    otio_json = _native.read_from_string(input_str)
    # Deserialize JSON to OTIO object
    return otio.adapters.read_from_string(otio_json, "otio_json")


def read_from_file(filepath: str) -> otio.schema.Timeline:
    """Read a GES launch format file and return an OTIO Timeline.

    Args:
        filepath: Path to .ges file

    Returns:
        OTIO Timeline object
    """
    with open(filepath, "r", encoding="utf-8") as f:
        return read_from_string(f.read())


def write_to_string(input_otio: otio.schema.Timeline) -> str:
    """Write an OTIO Timeline to GES launch format string.

    Args:
        input_otio: OTIO Timeline object

    Returns:
        GES launch format string
    """
    # Serialize OTIO to JSON
    otio_json = otio.adapters.write_to_string(input_otio, "otio_json")
    # Convert to GES format in Rust
    return _native.write_to_string(otio_json)


def write_to_file(input_otio: otio.schema.Timeline, filepath: str) -> None:
    """Write an OTIO Timeline to a GES launch format file.

    Args:
        input_otio: OTIO Timeline object
        filepath: Output file path
    """
    ges_str = write_to_string(input_otio)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(ges_str)


# Plugin manifest path for OTIO discovery
def plugin_manifest():
    """Return path to plugin manifest for OTIO discovery."""
    return os.path.join(os.path.dirname(__file__), "plugin_manifest.json")
