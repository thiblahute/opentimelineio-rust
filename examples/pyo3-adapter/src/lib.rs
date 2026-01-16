//! GES Launch Timeline Description Format Adapter
//!
//! Parses and serializes the ges-launch-1.0 command-line timeline format.
//!
//! Example format:
//! ```text
//! +clip /path/to/media.mp4 start=0 duration=10.0 inpoint=5.0 layer=0
//! +clip /path/to/other.mp4 layer=1
//! +title "Hello World" duration=3.0
//! ```

use otio_rs::{
    Clip, Composable, ExternalReference, Gap, GeneratorReference, HasMetadata, RationalTime,
    TimeRange, Timeline,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::collections::HashMap;

/// Default frame rate for parsing
const DEFAULT_RATE: f64 = 24.0;

// =============================================================================
// GES Format Parser
// =============================================================================

#[derive(Debug, Clone)]
enum GesElement {
    Clip {
        uri: String,
        start: Option<f64>,
        duration: Option<f64>,
        inpoint: Option<f64>,
        layer: Option<i32>,
        name: Option<String>,
    },
    Title {
        text: String,
        start: Option<f64>,
        duration: Option<f64>,
        layer: Option<i32>,
    },
    TestClip {
        pattern: String,
        start: Option<f64>,
        duration: Option<f64>,
        layer: Option<i32>,
    },
}

/// Normalize GES input by removing backslash-newline continuations
fn normalize_ges_input(input: &str) -> String {
    // Replace backslash-newline with space (line continuation)
    input
        .replace("\\\n", " ")
        .replace("\\\r\n", " ")
}

/// Parse a GES launch format string into a list of elements
fn parse_ges_string(input: &str) -> Result<Vec<GesElement>, String> {
    let mut elements = Vec::new();

    // Normalize: remove backslash continuations, making it one line
    let input = normalize_ges_input(input);
    let input = input.trim();

    let mut current_pos = 0;

    while current_pos < input.len() {
        let remaining = &input[current_pos..];

        // Skip whitespace
        let trimmed = remaining.trim_start();
        current_pos += remaining.len() - trimmed.len();
        if trimmed.is_empty() {
            break;
        }

        // Find the next element
        if let Some(rest) = trimmed.strip_prefix("+clip") {
            let (element, consumed) = parse_clip_element(rest)?;
            elements.push(element);
            current_pos += "+clip".len() + consumed;
        } else if let Some(rest) = trimmed.strip_prefix("+title") {
            let (element, consumed) = parse_title_element(rest)?;
            elements.push(element);
            current_pos += "+title".len() + consumed;
        } else if let Some(rest) = trimmed.strip_prefix("+test-clip") {
            let (element, consumed) = parse_test_clip_element(rest)?;
            elements.push(element);
            current_pos += "+test-clip".len() + consumed;
        } else {
            // Skip unknown tokens until next + or end
            let next_plus = trimmed.find(" +").unwrap_or(trimmed.len());
            current_pos += next_plus;
        }
    }

    Ok(elements)
}

/// Parse a +clip element and return bytes consumed
fn parse_clip_element(input: &str) -> Result<(GesElement, usize), String> {
    let input = input.trim_start();

    // Find the extent of this element (until next +element or end)
    let end = find_next_element(input);
    let element_str = &input[..end];

    // Parse the URI (first non-option token)
    let (uri, rest) = parse_first_value(element_str)?;

    // Parse options
    let options = parse_options(rest);

    Ok((
        GesElement::Clip {
            uri,
            start: options.get("start").or(options.get("s")).copied(),
            duration: options.get("duration").or(options.get("d")).copied(),
            inpoint: options.get("inpoint").or(options.get("i")).copied(),
            layer: options
                .get("layer")
                .or(options.get("l"))
                .map(|v| *v as i32),
            name: None, // Could parse name=X if needed
        },
        end,
    ))
}

/// Parse a +title element
fn parse_title_element(input: &str) -> Result<(GesElement, usize), String> {
    let input = input.trim_start();
    let end = find_next_element(input);
    let element_str = &input[..end];

    let (text, rest) = parse_first_value(element_str)?;
    let options = parse_options(rest);

    Ok((
        GesElement::Title {
            text,
            start: options.get("start").or(options.get("s")).copied(),
            duration: options.get("duration").or(options.get("d")).copied(),
            layer: options
                .get("layer")
                .or(options.get("l"))
                .map(|v| *v as i32),
        },
        end,
    ))
}

/// Parse a +test-clip element
fn parse_test_clip_element(input: &str) -> Result<(GesElement, usize), String> {
    let input = input.trim_start();
    let end = find_next_element(input);
    let element_str = &input[..end];

    let (pattern, rest) = parse_first_value(element_str)?;
    let options = parse_options(rest);

    Ok((
        GesElement::TestClip {
            pattern,
            start: options.get("start").or(options.get("s")).copied(),
            duration: options.get("duration").or(options.get("d")).copied(),
            layer: options
                .get("layer")
                .or(options.get("l"))
                .map(|v| *v as i32),
        },
        end,
    ))
}

/// Find the position of the next element (+clip, +title, etc.)
fn find_next_element(input: &str) -> usize {
    let mut min_pos = input.len();

    for pattern in [" +clip", " +title", " +test-clip", " +effect", " +track"] {
        if let Some(pos) = input.find(pattern) {
            min_pos = min_pos.min(pos);
        }
    }

    min_pos
}

/// Parse the first value (URI, text, or pattern) from input
fn parse_first_value(input: &str) -> Result<(String, &str), String> {
    let input = input.trim_start();

    if input.starts_with('"') {
        // Quoted string
        let end = input[1..]
            .find('"')
            .ok_or_else(|| "Unterminated quoted string".to_string())?;
        let value = input[1..=end].to_string();
        Ok((value, &input[end + 2..]))
    } else {
        // Unquoted value - read until whitespace or =
        let end = input
            .find(|c: char| c.is_whitespace())
            .unwrap_or(input.len());
        if end == 0 {
            return Err("Expected value".to_string());
        }
        let value = input[..end].to_string();
        Ok((value, &input[end..]))
    }
}

/// Parse key=value options from remaining string
fn parse_options(input: &str) -> HashMap<String, f64> {
    let mut options = HashMap::new();

    for part in input.split_whitespace() {
        if let Some((key, value)) = part.split_once('=') {
            if let Ok(v) = value.parse::<f64>() {
                options.insert(key.to_string(), v);
            }
        }
    }

    options
}

/// Convert parsed GES elements into an OTIO Timeline
fn build_timeline(elements: Vec<GesElement>) -> Result<Timeline, String> {
    let mut timeline = Timeline::new("GES Timeline");

    // Group elements by layer, tracking auto_start per layer
    let mut layers: HashMap<i32, Vec<(f64, GesElement)>> = HashMap::new();
    let mut layer_auto_start: HashMap<i32, f64> = HashMap::new();

    for element in elements {
        let layer = match &element {
            GesElement::Clip { layer, .. } => layer.unwrap_or(0),
            GesElement::Title { layer, .. } => layer.unwrap_or(0),
            GesElement::TestClip { layer, .. } => layer.unwrap_or(0),
        };

        let auto_start = layer_auto_start.entry(layer).or_insert(0.0);

        let start = match &element {
            GesElement::Clip { start, duration, .. } => {
                let s = start.unwrap_or(*auto_start);
                *auto_start = s + duration.unwrap_or(10.0);
                s
            }
            GesElement::Title { start, duration, .. } => {
                let s = start.unwrap_or(*auto_start);
                *auto_start = s + duration.unwrap_or(5.0);
                s
            }
            GesElement::TestClip { start, duration, .. } => {
                let s = start.unwrap_or(*auto_start);
                *auto_start = s + duration.unwrap_or(5.0);
                s
            }
        };

        layers.entry(layer).or_default().push((start, element));
    }

    // Sort layers by layer number
    let mut layer_nums: Vec<i32> = layers.keys().copied().collect();
    layer_nums.sort();

    // Create tracks for each layer
    for layer_num in layer_nums {
        let mut track = timeline.add_video_track(&format!("Layer {}", layer_num));
        let mut elements = layers.remove(&layer_num).unwrap();

        // Sort elements by start time
        elements.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap());

        let mut current_time = 0.0;

        for (start, element) in elements {
            // Add gap if needed
            if start > current_time {
                let gap_duration = start - current_time;
                let gap = Gap::new(RationalTime::from_seconds(gap_duration, DEFAULT_RATE));
                track.append_gap(gap).map_err(|e| e.to_string())?;
                current_time = start;
            }

            match element {
                GesElement::Clip {
                    uri,
                    duration,
                    inpoint,
                    name,
                    ..
                } => {
                    let dur = duration.unwrap_or(10.0);
                    let inp = inpoint.unwrap_or(0.0);

                    let source_range = TimeRange::new(
                        RationalTime::from_seconds(inp, DEFAULT_RATE),
                        RationalTime::from_seconds(dur, DEFAULT_RATE),
                    );

                    // Use name if provided, otherwise extract filename from URI
                    let clip_name = name.as_deref().unwrap_or_else(|| {
                        uri.rsplit('/').next().unwrap_or(&uri)
                    });
                    let mut clip = Clip::new(clip_name, source_range);

                    // Store the URI in metadata for round-trip
                    clip.set_metadata("ges-uri", &uri);

                    // Set media reference
                    let ext_ref = ExternalReference::new(&uri);
                    clip.set_media_reference(ext_ref)
                        .map_err(|e| e.to_string())?;

                    track.append_clip(clip).map_err(|e| e.to_string())?;
                    current_time += dur;
                }
                GesElement::Title { text, duration, .. } => {
                    let dur = duration.unwrap_or(5.0);

                    let source_range = TimeRange::new(
                        RationalTime::new(0.0, DEFAULT_RATE),
                        RationalTime::from_seconds(dur, DEFAULT_RATE),
                    );

                    let mut clip = Clip::new(&text, source_range);

                    // Store type and text in metadata for round-trip
                    clip.set_metadata("ges-type", "title");
                    clip.set_metadata("ges-title-text", &text);

                    // Use generator reference for title
                    let gen_ref = GeneratorReference::new("TextOverlay", &text);
                    clip.set_generator_reference(gen_ref)
                        .map_err(|e| e.to_string())?;

                    track.append_clip(clip).map_err(|e| e.to_string())?;
                    current_time += dur;
                }
                GesElement::TestClip {
                    pattern, duration, ..
                } => {
                    let dur = duration.unwrap_or(5.0);

                    let source_range = TimeRange::new(
                        RationalTime::new(0.0, DEFAULT_RATE),
                        RationalTime::from_seconds(dur, DEFAULT_RATE),
                    );

                    let mut clip = Clip::new(&format!("TestClip:{}", pattern), source_range);

                    // Store type and pattern in metadata for round-trip
                    clip.set_metadata("ges-type", "test-clip");
                    clip.set_metadata("ges-test-pattern", &pattern);

                    // Use generator reference for test clip
                    let gen_ref = GeneratorReference::new("videotestsrc", &pattern);
                    clip.set_generator_reference(gen_ref)
                        .map_err(|e| e.to_string())?;

                    track.append_clip(clip).map_err(|e| e.to_string())?;
                    current_time += dur;
                }
            }
        }
    }

    Ok(timeline)
}

// =============================================================================
// GES Format Serializer
// =============================================================================

/// Convert an OTIO Timeline to GES launch format string
fn timeline_to_ges(timeline: &Timeline) -> Result<String, String> {
    let mut lines = Vec::new();

    // Iterate through video tracks (layers)
    for (layer_idx, track) in timeline.video_tracks().enumerate() {
        for child in track.children() {
            match child {
                Composable::Clip(clip) => {
                    let name = clip.name();

                    // Get source range
                    let source_range = clip.source_range();

                    let inpoint_seconds = source_range.start_time.to_seconds();
                    let duration_seconds = source_range.duration.to_seconds();

                    // Check metadata for GES type info
                    let ges_type = clip.get_metadata("ges-type");

                    match ges_type.as_deref() {
                        Some("title") => {
                            // Title clip
                            let text = clip
                                .get_metadata("ges-title-text")
                                .unwrap_or_else(|| name.clone());
                            lines.push(format!(
                                "+title \"{}\" duration={:.3} layer={}",
                                text, duration_seconds, layer_idx
                            ));
                        }
                        Some("test-clip") => {
                            // Test clip
                            let pattern = clip
                                .get_metadata("ges-test-pattern")
                                .unwrap_or_else(|| "smpte".to_string());
                            lines.push(format!(
                                "+test-clip {} duration={:.3} layer={}",
                                pattern, duration_seconds, layer_idx
                            ));
                        }
                        _ => {
                            // Regular clip - try to get URI from metadata, fallback to name
                            let uri = clip.get_metadata("ges-uri").unwrap_or_else(|| name.clone());

                            if inpoint_seconds > 0.0 {
                                lines.push(format!(
                                    "+clip {} inpoint={:.3} duration={:.3} layer={}",
                                    uri, inpoint_seconds, duration_seconds, layer_idx
                                ));
                            } else {
                                lines.push(format!(
                                    "+clip {} duration={:.3} layer={}",
                                    uri, duration_seconds, layer_idx
                                ));
                            }
                        }
                    }
                }
                Composable::Gap(_) => {
                    // Gaps are implicit in GES format via start times
                }
                _ => {
                    // Skip other types (stacks, transitions)
                }
            }
        }
    }

    // Join with backslash continuations
    Ok(lines.join(" \\\n") + "\n")
}

// =============================================================================
// PyO3 Module
// =============================================================================

/// Parse a GES launch format string and return OTIO JSON
#[pyfunction]
fn read_from_string(input: &str) -> PyResult<String> {
    let elements = parse_ges_string(input)
        .map_err(|e| PyValueError::new_err(format!("Parse error: {}", e)))?;

    let timeline = build_timeline(elements)
        .map_err(|e| PyValueError::new_err(format!("Build error: {}", e)))?;

    timeline
        .to_json_string()
        .map_err(|e| PyValueError::new_err(format!("Serialization error: {}", e)))
}

/// Convert OTIO JSON to GES launch format string
#[pyfunction]
fn write_to_string(otio_json: &str) -> PyResult<String> {
    let timeline = Timeline::from_json_string(otio_json)
        .map_err(|e| PyValueError::new_err(format!("Parse error: {}", e)))?;

    timeline_to_ges(&timeline)
        .map_err(|e| PyValueError::new_err(format!("Conversion error: {}", e)))
}

/// Native GES adapter module
#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(read_from_string, m)?)?;
    m.add_function(wrap_pyfunction!(write_to_string, m)?)?;
    Ok(())
}
