# OTIO GES Adapter

An OpenTimelineIO adapter for the GES (GStreamer Editing Services) launch timeline
description format.

This adapter demonstrates how to write OTIO adapters in Rust using PyO3, enabling
high-performance format conversion while integrating with standard OTIO tools.

## GES Launch Format

The GES launch format is a text-based timeline description used with `ges-launch-1.0`:

```bash
# Basic clip
+clip /path/to/media.mp4

# Clip with timing options
+clip /path/to/media.mp4 start=0 duration=10.0 inpoint=5.0 layer=0

# Multiple clips on different layers
+clip /path/to/media1.mp4 layer=0 +clip /path/to/media2.mp4 layer=1

# Title card
+title "Hello World" duration=3.0

# Test pattern
+test-clip smpte duration=5.0
```

## Building

### Prerequisites

- Rust toolchain (1.70+)
- Python 3.8+
- maturin (`pip install maturin`)
- OpenTimelineIO (`pip install opentimelineio`)

### Development Build

```bash
cd examples/pyo3-adapter
maturin develop
```

### Release Build

```bash
maturin build --release
pip install target/wheels/*.whl
```

## Usage

### With otioconvert

```bash
# Convert GES to OTIO
otioconvert -i timeline.ges -o timeline.otio

# Convert OTIO to GES
otioconvert -i timeline.otio -o timeline.ges
```

### Python API

```python
import opentimelineio as otio

# Read GES format
timeline = otio.adapters.read_from_file("timeline.ges")

# Write GES format
otio.adapters.write_to_file(timeline, "output.ges")
```

### Direct Rust Module Usage

```python
from otio_ges_adapter import _native

# Parse GES string to OTIO JSON
otio_json = _native.read_from_string("+clip /path/to/media.mp4 duration=10.0")

# Convert OTIO JSON to GES string
ges_string = _native.write_to_string(otio_json)
```

## Supported Features

### Reading (GES → OTIO)

- `+clip <uri>` with options: `start`, `duration`, `inpoint`, `layer`, `name`
- `+title <text>` with options: `start`, `duration`, `layer`
- `+test-clip <pattern>` with options: `start`, `duration`, `layer`

### Writing (OTIO → GES)

- Clips with external references
- Title clips (via metadata)
- Test clips (via metadata)
- Layer mapping from video tracks

### Not Yet Supported

- `+effect` - GStreamer effects
- `+track` - Explicit track creation
- `+keyframes` - Keyframe animation
- `set-<property>` - Property setters
- Transitions

## Architecture

This adapter uses a hybrid Rust/Python architecture:

```
GES Format String
      ↓
[Rust] Parse to OTIO Timeline
      ↓
[Rust] Serialize to OTIO JSON
      ↓
[Python] Deserialize JSON to OTIO object
      ↓
OTIO Python object
```

The Rust code handles:
- GES format parsing (fast, memory-safe)
- Timeline construction using otio-rs
- JSON serialization

The Python wrapper:
- Integrates with OTIO's plugin system
- Provides file I/O
- Handles OTIO object conversion

## Testing

### Run the test suite

```bash
pytest
```

### Manual testing with otioconvert

```bash
# Convert GES to OTIO
otioconvert -i examples/sample.ges -o output.otio

# Convert OTIO back to GES
otioconvert -i output.otio -o roundtrip.ges

# Compare
cat roundtrip.ges
```

## License

MIT OR Apache-2.0
