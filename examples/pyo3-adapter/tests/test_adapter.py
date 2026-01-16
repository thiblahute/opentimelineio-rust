"""Tests for the GES OTIO adapter."""

import json
import pytest
import opentimelineio as otio

from otio_ges_adapter import read_from_string, write_to_string


class TestReadFromString:
    """Tests for parsing GES format."""

    def test_single_clip(self):
        """Parse a single clip."""
        ges = "+clip /path/to/media.mp4 duration=10.0"
        timeline = read_from_string(ges)

        assert timeline.name == "GES Timeline"
        assert len(timeline.tracks) == 1
        assert len(timeline.tracks[0]) == 1

        clip = timeline.tracks[0][0]
        assert clip.name == "media.mp4"
        assert clip.source_range.duration.to_seconds() == pytest.approx(10.0)

    def test_clip_with_inpoint(self):
        """Parse a clip with inpoint."""
        ges = "+clip /path/to/media.mp4 inpoint=5.0 duration=10.0"
        timeline = read_from_string(ges)

        clip = timeline.tracks[0][0]
        assert clip.source_range.start_time.to_seconds() == pytest.approx(5.0)
        assert clip.source_range.duration.to_seconds() == pytest.approx(10.0)

    def test_multiple_clips(self):
        """Parse multiple clips on the same layer."""
        ges = "+clip /path/a.mp4 duration=5.0 layer=0 \\\n+clip /path/b.mp4 duration=10.0 layer=0"
        timeline = read_from_string(ges)

        assert len(timeline.tracks) == 1
        assert len(timeline.tracks[0]) == 2

        assert timeline.tracks[0][0].name == "a.mp4"
        assert timeline.tracks[0][1].name == "b.mp4"

    def test_multiple_layers(self):
        """Parse clips on different layers."""
        ges = "+clip /path/a.mp4 duration=5.0 layer=0 \\\n+clip /path/b.mp4 duration=10.0 layer=1"
        timeline = read_from_string(ges)

        assert len(timeline.tracks) == 2
        assert timeline.tracks[0].name == "Layer 0"
        assert timeline.tracks[1].name == "Layer 1"

    def test_title_clip(self):
        """Parse a title element."""
        ges = '+title "Hello World" duration=3.0'
        timeline = read_from_string(ges)

        clip = timeline.tracks[0][0]
        assert clip.name == "Hello World"
        assert clip.source_range.duration.to_seconds() == pytest.approx(3.0)
        assert clip.metadata.get("ges-type") == "title"

    def test_test_clip(self):
        """Parse a test-clip element."""
        ges = "+test-clip smpte duration=5.0"
        timeline = read_from_string(ges)

        clip = timeline.tracks[0][0]
        assert "smpte" in clip.name
        assert clip.source_range.duration.to_seconds() == pytest.approx(5.0)
        assert clip.metadata.get("ges-type") == "test-clip"
        assert clip.metadata.get("ges-test-pattern") == "smpte"

    def test_backslash_continuation(self):
        """Parse with backslash line continuations."""
        ges = """+clip /path/a.mp4 duration=5.0 \\
+clip /path/b.mp4 duration=10.0 \\
+clip /path/c.mp4 duration=15.0"""
        timeline = read_from_string(ges)

        assert len(timeline.tracks[0]) == 3

    def test_complex_timeline(self):
        """Parse a complex multi-layer timeline."""
        ges = """+clip /path/intro.mp4 duration=5.0 layer=0 \\
+clip /path/main.mp4 inpoint=10.0 duration=60.0 layer=0 \\
+clip /path/overlay.png duration=65.0 layer=1 \\
+title "The End" duration=3.0 layer=0 \\
+test-clip smpte duration=2.0 layer=2"""
        timeline = read_from_string(ges)

        assert len(timeline.tracks) == 3

        # Layer 0: intro, main, title
        layer0 = [c for c in timeline.tracks[0] if hasattr(c, "name")]
        assert len(layer0) == 3

        # Layer 1: overlay
        layer1 = [c for c in timeline.tracks[1] if hasattr(c, "name")]
        assert len(layer1) == 1

        # Layer 2: test clip
        layer2 = [c for c in timeline.tracks[2] if hasattr(c, "name")]
        assert len(layer2) == 1


class TestWriteToString:
    """Tests for serializing to GES format."""

    def test_single_clip(self):
        """Serialize a single clip."""
        timeline = otio.schema.Timeline(name="Test")
        track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
        clip = otio.schema.Clip(
            name="test.mp4",
            source_range=otio.opentime.TimeRange(
                start_time=otio.opentime.RationalTime(0, 24),
                duration=otio.opentime.RationalTime(240, 24),
            ),
        )
        clip.metadata["ges-uri"] = "/path/to/test.mp4"
        track.append(clip)
        timeline.tracks.append(track)

        ges = write_to_string(timeline)

        assert "+clip" in ges
        assert "/path/to/test.mp4" in ges
        assert "duration=" in ges

    def test_title_clip(self):
        """Serialize a title clip."""
        timeline = otio.schema.Timeline(name="Test")
        track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
        clip = otio.schema.Clip(
            name="My Title",
            source_range=otio.opentime.TimeRange(
                start_time=otio.opentime.RationalTime(0, 24),
                duration=otio.opentime.RationalTime(72, 24),
            ),
        )
        clip.metadata["ges-type"] = "title"
        clip.metadata["ges-title-text"] = "My Title"
        track.append(clip)
        timeline.tracks.append(track)

        ges = write_to_string(timeline)

        assert '+title "My Title"' in ges
        assert "duration=3.000" in ges

    def test_backslash_continuation_output(self):
        """Verify output uses backslash continuations."""
        timeline = otio.schema.Timeline(name="Test")
        track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)

        for i in range(3):
            clip = otio.schema.Clip(
                name=f"clip{i}.mp4",
                source_range=otio.opentime.TimeRange(
                    start_time=otio.opentime.RationalTime(0, 24),
                    duration=otio.opentime.RationalTime(120, 24),
                ),
            )
            clip.metadata["ges-uri"] = f"/path/clip{i}.mp4"
            track.append(clip)

        timeline.tracks.append(track)

        ges = write_to_string(timeline)

        # Should have backslash continuations between elements
        assert " \\\n" in ges

    def test_layer_preservation(self):
        """Verify layer numbers are preserved."""
        timeline = otio.schema.Timeline(name="Test")

        for layer_idx in range(3):
            track = otio.schema.Track(
                name=f"Layer {layer_idx}", kind=otio.schema.TrackKind.Video
            )
            clip = otio.schema.Clip(
                name=f"clip{layer_idx}.mp4",
                source_range=otio.opentime.TimeRange(
                    start_time=otio.opentime.RationalTime(0, 24),
                    duration=otio.opentime.RationalTime(120, 24),
                ),
            )
            clip.metadata["ges-uri"] = f"/path/clip{layer_idx}.mp4"
            track.append(clip)
            timeline.tracks.append(track)

        ges = write_to_string(timeline)

        assert "layer=0" in ges
        assert "layer=1" in ges
        assert "layer=2" in ges


class TestRoundtrip:
    """Tests for round-trip conversion."""

    def test_simple_roundtrip(self):
        """Test GES -> OTIO -> GES preserves content."""
        original = "+clip /path/to/media.mp4 duration=10.0 layer=0"

        timeline = read_from_string(original)
        result = write_to_string(timeline)

        assert "/path/to/media.mp4" in result
        assert "duration=10.000" in result
        assert "layer=0" in result

    def test_complex_roundtrip(self):
        """Test complex timeline round-trip."""
        original = """+clip /path/intro.mp4 duration=5.0 layer=0 \\
+clip /path/main.mp4 inpoint=10.0 duration=60.0 layer=0 \\
+clip /path/overlay.mp4 duration=65.0 layer=1 \\
+title "Credits" duration=3.0 layer=2 \\
+test-clip smpte duration=2.0 layer=0"""

        timeline = read_from_string(original)
        result = write_to_string(timeline)

        # Verify all content is preserved
        assert "/path/intro.mp4" in result
        assert "/path/main.mp4" in result
        assert "/path/overlay.mp4" in result
        assert '"Credits"' in result
        assert "smpte" in result

        # Verify layers
        assert "layer=0" in result
        assert "layer=1" in result
        assert "layer=2" in result

    def test_roundtrip_preserves_inpoint(self):
        """Verify inpoint is preserved in round-trip."""
        original = "+clip /path/media.mp4 inpoint=5.0 duration=10.0"

        timeline = read_from_string(original)
        result = write_to_string(timeline)

        assert "inpoint=5.000" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
