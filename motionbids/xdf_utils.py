"""
Utilities for converting pyxdf marker streams into BIDS events rows.

This module has no dependency on pyxdf itself — it only operates on the
plain stream dicts that ``pyxdf.load_xdf`` returns, so importing motionbids
never requires pyxdf to be installed.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def events_from_xdf_markers(
    marker_stream: Dict[str, Any],
    motion_first_timestamp: float,
    sampling_frequency: Optional[float] = None,
    duration: float = 0.0,
) -> List[Dict[str, Any]]:
    """
    Convert a pyxdf marker stream into BIDS events.tsv rows.

    Each marker in an XDF file is a string recorded at a point in time (LSL
    clock seconds). This turns that into onset/duration/trial_type rows
    relative to a motion recording's first sample, ready to assign to
    ``MotionData.events`` or pass to
    :func:`~motionbids.exporter.export_events_tsv`.

    Args:
        marker_stream: A stream dict as returned by ``pyxdf.load_xdf`` for a
            marker/event stream, i.e. with ``time_series`` (marker labels)
            and ``time_stamps`` (their LSL timestamps in seconds).
        motion_first_timestamp: LSL timestamp of the first sample of the
            motion recording these markers are being aligned to, e.g.
            ``motion_stream['time_stamps'][0]``. Onsets are computed
            relative to this so they land in the same clock as the
            accompanying ``*_motion.tsv``.
        sampling_frequency: Motion recording's sampling frequency in Hz. If
            given, adds a ``sample`` column (``round(onset * sampling_frequency)``).
        duration: Duration in seconds assigned to every marker. Markers mark
            an instant, not a span, so this defaults to 0.0.

    Returns:
        List of event dicts sorted by onset, each with 'onset', 'duration',
        'trial_type' (and 'sample' if sampling_frequency was given).

    Example:
        >>> streams, _ = pyxdf.load_xdf("recording.xdf")
        >>> marker_stream = next(s for s in streams if s['info']['type'][0] == 'Markers')
        >>> motion_stream = next(s for s in streams if s['info']['type'][0] == 'misc')
        >>> events = events_from_xdf_markers(
        ...     marker_stream,
        ...     motion_first_timestamp=motion_stream['time_stamps'][0],
        ...     sampling_frequency=100.0,
        ... )
    """
    time_series = marker_stream['time_series']
    time_stamps = marker_stream['time_stamps']

    events = []
    for label, timestamp in zip(time_series, time_stamps):
        # pyxdf represents each string-marker sample as a list of channel
        # values (even for single-channel streams), so unwrap it.
        if isinstance(label, (list, tuple)):
            trial_type = label[0] if len(label) == 1 else '\t'.join(str(v) for v in label)
        else:
            trial_type = label

        onset = float(timestamp) - float(motion_first_timestamp)
        event = {'onset': onset, 'duration': duration, 'trial_type': trial_type}
        if sampling_frequency:
            event['sample'] = int(round(onset * sampling_frequency))
        events.append(event)

    events.sort(key=lambda e: e['onset'])
    return events
