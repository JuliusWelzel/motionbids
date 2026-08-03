"""
Example: Describe the reference frame of an optical recording in channels.json

The `reference_frame` column of `*_channels.tsv` only holds a label per channel
(here: "global"). What that label *means* — where the axes point, how rotations
are applied — belongs in the `*_channels.json` sidecar:
https://bids-specification.readthedocs.io/en/stable/modality-specific-files/motion.html#reference-frame-description-_channelsjson

This example describes the global coordinate system of an optical system in
which X points to the back, Y to the left, and Z up. In the BIDS notation each
character stands for the direction the corresponding axis points to
(A/P anterior/posterior, L/R left/right, S/I superior/inferior), so those three
axes are written as "PLS".

Requirements:
    pip install motionbids numpy
"""

import json
from pathlib import Path

import numpy as np

from motionbids import (
    Channel,
    MotionData,
    ReferenceFrame,
    create_bids_directory_structure,
    export_bids_motion,
    export_dataset_description,
)

# Configuration
bids_root = Path(__file__).parent / "bids_dataset"
subject = "01"
task_name = "walk"
tracksys = "optical"
sampling_frequency = 120.0

# The label linking the channels to their description in channels.json
REFERENCE_FRAME = "global"

# Stand-in for a real recording: 3 markers × 3 axes, 10 seconds at 120 Hz
markers = ("LASI", "RASI", "SACR")
axes = ("x", "y", "z")
data = np.random.randn(int(10 * sampling_frequency), len(markers) * len(axes))

# Every position channel is expressed in the global frame, so each one carries
# the "global" label in its reference_frame column.
channels = [
    Channel(
        channel_name=f"{marker}_{axis}",
        channel_component=axis,
        channel_type="POS",
        channel_tracked_point=marker,
        channel_units="m",
        channel_reference_frame=REFERENCE_FRAME,
    )
    for marker in markers
    for axis in axes
]

# The reference frame itself: X to the back (posterior), Y to the left, Z up
# (superior). RotationOrder and RotationRule describe how rotations around
# those axes are to be read; drop them if your system does not define them.
#
# Note that back/left/up is a *left-handed* triad — X × Y points down, not up.
# The rotation rule declared here follows that. If the system is meant to be
# right-handed, one of the three directions is not what it seems (X forward, or
# Y to the right, would both make it "ALS" / "PRS" and right-handed).
global_frame = ReferenceFrame(
    name=REFERENCE_FRAME,
    spatial_axes="PLS",
    description=(
        "Laboratory frame of the optical system. The origin is the calibration "
        "L-frame corner; X points to the back of the treadmill, Y to the left, and "
        "Z upwards."
    ),
)

# Handedness follows from the axis directions alone, so it is worth checking
# against the rotation rule you declared.
print(f"'{global_frame.spatial_axes}' is a {global_frame.handedness} axis triad")

motion = MotionData(
    subject=subject,
    task_name=task_name,
    tracksys=tracksys,
    sampling_frequency=sampling_frequency,
    tracked_points_count=len(markers),
    manufacturer="Vicon",
    recording_duration=data.shape[0] / sampling_frequency,
    data=data,
    channels=channels,
    reference_frames=[global_frame],
)

# Export: channels.json is written alongside the other files whenever
# reference_frames is set
motion_dir = create_bids_directory_structure(bids_root, subject)
export_dataset_description(bids_root, name="Optical reference frame example")
files = export_bids_motion(motion, motion_dir, overwrite=True)

print(f"\nWrote {files['channels_json'].name}:")
print(json.loads(files['channels_json'].read_text()))
