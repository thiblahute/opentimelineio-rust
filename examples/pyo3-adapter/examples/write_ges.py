#!/usr/bin/env python3
"""Example: Create an OTIO timeline and export to GES launch format."""

import sys
from pathlib import Path

import opentimelineio as otio

# Add parent directory for local development
sys.path.insert(0, str(Path(__file__).parent.parent))

from otio_ges_adapter import write_to_string, write_to_file


def main():
    # Create a timeline programmatically
    timeline = otio.schema.Timeline(name="My Project")

    # Create a video track
    video_track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)

    # Add some clips
    clip1 = otio.schema.Clip(
        name="intro.mp4",
        source_range=otio.opentime.TimeRange(
            start_time=otio.opentime.RationalTime(0, 24),
            duration=otio.opentime.RationalTime(120, 24),  # 5 seconds
        ),
        media_reference=otio.schema.ExternalReference(
            target_url="/path/to/intro.mp4"
        ),
    )
    # Store URI in metadata for GES round-trip
    clip1.metadata["ges-uri"] = "/path/to/intro.mp4"

    clip2 = otio.schema.Clip(
        name="main.mp4",
        source_range=otio.opentime.TimeRange(
            start_time=otio.opentime.RationalTime(240, 24),  # inpoint=10s
            duration=otio.opentime.RationalTime(720, 24),  # 30 seconds
        ),
        media_reference=otio.schema.ExternalReference(
            target_url="/path/to/main.mp4"
        ),
    )
    clip2.metadata["ges-uri"] = "/path/to/main.mp4"

    # Add a title clip
    title_clip = otio.schema.Clip(
        name="The End",
        source_range=otio.opentime.TimeRange(
            start_time=otio.opentime.RationalTime(0, 24),
            duration=otio.opentime.RationalTime(72, 24),  # 3 seconds
        ),
        media_reference=otio.schema.GeneratorReference(
            name="TextOverlay",
            generator_kind="TextOverlay",
        ),
    )
    title_clip.metadata["ges-type"] = "title"
    title_clip.metadata["ges-title-text"] = "The End"

    # Add clips to track
    video_track.extend([clip1, clip2, title_clip])

    # Add track to timeline
    timeline.tracks.append(video_track)

    print("=== OTIO Timeline ===")
    print(f"Name: {timeline.name}")
    print(f"Tracks: {len(timeline.tracks)}")
    for i, track in enumerate(timeline.tracks):
        print(f"  Track {i}: {track.name}")
        for j, child in enumerate(track):
            print(f"    [{j}] {child.name}")
    print()

    # Convert to GES format
    ges_output = write_to_string(timeline)

    print("=== GES Output ===")
    print(ges_output)

    # Write to file
    output_path = Path(__file__).parent / "output.ges"
    write_to_file(timeline, str(output_path))
    print(f"Written to: {output_path}")


if __name__ == "__main__":
    main()
