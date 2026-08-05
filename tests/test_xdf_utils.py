"""
Tests for the xdf_utils module.
"""
import pytest

from motionbids.xdf_utils import events_from_xdf_markers


def test_events_from_xdf_markers_basic():
    """Test converting a simple single-channel string marker stream."""
    marker_stream = {
        "time_series": [["gait_start"], ["gait_stop"]],
        "time_stamps": [10.5, 11.2],
    }

    events = events_from_xdf_markers(marker_stream, motion_first_timestamp=10.0)

    assert [e["trial_type"] for e in events] == ["gait_start", "gait_stop"]
    assert [e["duration"] for e in events] == [0.0, 0.0]
    assert [e["onset"] for e in events] == pytest.approx([0.5, 1.2])


def test_events_from_xdf_markers_flat_labels():
    """Test that plain (non-list) labels are accepted as-is."""
    marker_stream = {
        "time_series": ["beep", "boop"],
        "time_stamps": [1.0, 2.0],
    }

    events = events_from_xdf_markers(marker_stream, motion_first_timestamp=1.0)

    assert [e["trial_type"] for e in events] == ["beep", "boop"]
    assert [e["onset"] for e in events] == [0.0, 1.0]


def test_events_from_xdf_markers_multichannel():
    """Test that multi-channel marker samples are joined into one label."""
    marker_stream = {
        "time_series": [["Marker 0A", "Marker 0B"]],
        "time_stamps": [5.0],
    }

    events = events_from_xdf_markers(marker_stream, motion_first_timestamp=5.0)

    assert events[0]["trial_type"] == "Marker 0A\tMarker 0B"


def test_events_from_xdf_markers_adds_sample_column():
    """Test that providing sampling_frequency adds a 'sample' column."""
    marker_stream = {
        "time_series": [["beep"]],
        "time_stamps": [2.0],
    }

    events = events_from_xdf_markers(
        marker_stream, motion_first_timestamp=1.0, sampling_frequency=100.0
    )

    assert events[0]["onset"] == 1.0
    assert events[0]["sample"] == 100


def test_events_from_xdf_markers_custom_duration():
    """Test that a non-default duration is applied to every event."""
    marker_stream = {
        "time_series": [["beep"], ["boop"]],
        "time_stamps": [0.0, 1.0],
    }

    events = events_from_xdf_markers(
        marker_stream, motion_first_timestamp=0.0, duration=0.1
    )

    assert all(e["duration"] == 0.1 for e in events)


def test_events_from_xdf_markers_sorts_by_onset():
    """Test that out-of-order marker timestamps are sorted by onset."""
    marker_stream = {
        "time_series": [["second"], ["first"]],
        "time_stamps": [5.0, 1.0],
    }

    events = events_from_xdf_markers(marker_stream, motion_first_timestamp=0.0)

    assert [e["trial_type"] for e in events] == ["first", "second"]
