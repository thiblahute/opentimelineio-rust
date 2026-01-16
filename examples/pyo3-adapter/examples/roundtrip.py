#!/usr/bin/env python3
"""Example: Round-trip test - GES -> OTIO -> GES."""

import sys
from pathlib import Path

# Add parent directory for local development
sys.path.insert(0, str(Path(__file__).parent.parent))

from otio_ges_adapter import read_from_string, write_to_string


def main():
    # Original GES input
    original_ges = """+clip /videos/shot_001.mov duration=10.0 layer=0
+clip /videos/shot_002.mov inpoint=5.0 duration=15.0 layer=0
+clip /videos/background.mp4 duration=25.0 layer=1
+title "Scene 1" duration=3.0 layer=2
+test-clip smpte duration=5.0 layer=0"""

    print("=== Original GES ===")
    print(original_ges)
    print()

    # Convert GES -> OTIO
    timeline = read_from_string(original_ges)

    print("=== OTIO Timeline ===")
    print(f"Name: {timeline.name}")
    for i, track in enumerate(timeline.tracks):
        print(f"Track {i}: {track.name}")
        for child in track:
            if hasattr(child, "name"):
                print(f"  - {child.name}")
    print()

    # Convert OTIO -> GES
    roundtrip_ges = write_to_string(timeline)

    print("=== Round-trip GES ===")
    print(roundtrip_ges)

    # Compare
    print("=== Comparison ===")
    original_lines = set(original_ges.strip().split("\n"))
    roundtrip_lines = set(roundtrip_ges.strip().split("\n"))

    # Note: Order and exact formatting may differ, but content should match
    print(f"Original lines: {len(original_lines)}")
    print(f"Roundtrip lines: {len(roundtrip_lines)}")


if __name__ == "__main__":
    main()
