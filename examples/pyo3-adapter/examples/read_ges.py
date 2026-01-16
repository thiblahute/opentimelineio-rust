#!/usr/bin/env python3
"""Example: Read a GES launch format file and convert to OTIO."""

import sys
from pathlib import Path

import opentimelineio as otio

# Add parent directory for local development
sys.path.insert(0, str(Path(__file__).parent.parent))

from otio_ges_adapter import read_from_string, read_from_file


def main():
    # Example 1: Read from string
    ges_string = """
+clip /path/to/intro.mp4 duration=5.0 layer=0
+clip /path/to/main.mp4 inpoint=10.0 duration=30.0 layer=0
+clip /path/to/overlay.png duration=35.0 layer=1
+title "The End" duration=3.0 layer=0
+test-clip smpte duration=2.0 layer=0
"""

    print("=== GES Input ===")
    print(ges_string.strip())
    print()

    # Parse GES to OTIO
    timeline = read_from_string(ges_string)

    print("=== OTIO Timeline ===")
    print(f"Name: {timeline.name}")
    print(f"Tracks: {len(timeline.tracks)}")
    print()

    for i, track in enumerate(timeline.tracks):
        print(f"Track {i}: {track.name} ({track.kind})")
        for j, child in enumerate(track):
            if hasattr(child, "name"):
                print(f"  [{j}] {type(child).__name__}: {child.name}")
                if hasattr(child, "source_range") and child.source_range:
                    sr = child.source_range
                    print(f"       source_range: {sr.start_time.value}/{sr.start_time.rate} + {sr.duration.value}/{sr.duration.rate}")
        print()

    # Write to OTIO file
    output_path = Path(__file__).parent / "output.otio"
    otio.adapters.write_to_file(timeline, str(output_path))
    print(f"Written to: {output_path}")


if __name__ == "__main__":
    main()
