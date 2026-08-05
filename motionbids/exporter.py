"""
Export utilities for writing BIDS-compliant motion data files.

This module provides functions to export MotionData instances to
BIDS-formatted JSON and TSV files.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Optional, Union
import warnings

from .datautils import _is_pascal_case
from .reference_frame import reference_frames_to_dict
from .validator import validate_motion_data, ValidationWarning

if TYPE_CHECKING:
    from .datamodel_dynamic import MotionData


def export_bids_motion(
    data: MotionData,
    out_dir: Union[str, Path],
    validate: bool = True,
    create_dirs: bool = True,
    overwrite: bool = False
) -> dict:
    """
    Export MotionData to BIDS-compliant files.
    
    This function writes:
    1. A JSON sidecar file with metadata
    2. A TSV file with motion time series data (if data is present)
    3. A channels.tsv file (if units are specified)
    4. A channels.json file (if reference frames are described and a
       channels.tsv is written, since it is that file's sidecar)
    5. An events.tsv file (if events are provided)
    6. A scans.tsv file (if acq_time is provided)

    Args:
        data: MotionData instance to export
        out_dir: Output directory path
        validate: Whether to validate data before export (default: True)
        create_dirs: Whether to create output directory if it doesn't exist (default: True)
        overwrite: Whether to overwrite existing files (default: False)

    Returns:
        Dictionary with paths to created files:
        {
            'json': Path to JSON metadata file,
            'tsv': Path to TSV data file (if data was present),
            'channels': Path to channels.tsv file (if applicable),
            'channels_json': Path to channels.json file (if reference frames
                             were described),
            'events': Path to events.tsv file (if events were provided),
            'scans': Path to scans.tsv file (if acq_time was provided)
        }
    
    Raises:
        ValidationError: If validation is enabled and fails
        FileExistsError: If files exist and overwrite=False
        ValueError: If data array is present but columns are not defined
    
    Example:
        >>> motion = MotionData(subject="01", task_name="rest", ...)
        >>> files = export_bids_motion(motion, "bids_out/")
        >>> print(files['json'])
        bids_out/sub-01_task-rest_motion.json
    """
    # Validate if requested
    if validate:
        validate_motion_data(data)
    
    # Convert to Path object
    out_dir = Path(out_dir)
    
    # Create output directory if needed
    if create_dirs:
        out_dir.mkdir(parents=True, exist_ok=True)
    elif not out_dir.exists():
        raise FileNotFoundError(f"Output directory does not exist: {out_dir}")
    
    # Generate BIDS-compliant filenames
    json_filename = data.get_bids_filename(suffix="motion", extension="json")
    tsv_filename = data.get_bids_filename(suffix="motion", extension="tsv")
    channels_filename = data.get_bids_filename(suffix="channels", extension="tsv")
    channels_json_filename = data.get_bids_filename(suffix="channels", extension="json")

    json_path = out_dir / json_filename
    tsv_path = out_dir / tsv_filename
    channels_path = out_dir / channels_filename
    channels_json_path = out_dir / channels_json_filename

    reference_frames = getattr(data, 'reference_frames', None)

    # channels.json is the sidecar of channels.tsv: it describes a column of
    # that file, so it is only written when channels.tsv is written too.
    writes_channels = data.data is not None and bool(data.channels)
    writes_channels_json = bool(reference_frames) and writes_channels

    # events.tsv lives alongside motion.tsv (unlike scans.tsv, which sits one
    # level up in the subject/session directory) and is only written when
    # events were actually provided.
    writes_events = bool(getattr(data, 'events', None))
    events_path = (
        out_dir / data.get_bids_filename(suffix="events", extension="tsv")
        if writes_events else None
    )

    # Check for existing files
    if not overwrite:
        if json_path.exists():
            raise FileExistsError(f"File already exists: {json_path}")
        if data.data is not None and tsv_path.exists():
            raise FileExistsError(f"File already exists: {tsv_path}")
        if writes_channels_json and channels_json_path.exists():
            raise FileExistsError(f"File already exists: {channels_json_path}")
        if writes_events and events_path.exists():
            raise FileExistsError(f"File already exists: {events_path}")

    created_files = {}
    
    # Export JSON metadata
    json_path = export_json_metadata(data, json_path)
    created_files['json'] = json_path
    
    # Export TSV data if present
    if data.data is not None:
        if data.channels is None or len(data.channels) == 0:
            raise ValueError(
                "data array is present but channels are not defined. "
                "Please specify channels in the MotionData.channels field."
            )
        
        tsv_path = export_tsv_data(data, tsv_path)
        created_files['tsv'] = tsv_path
        
        # Export channels.tsv (always create it if we have channels)
        if data.channels is not None and len(data.channels) > 0:
            channels_path = export_channels_tsv(data, channels_path)
            created_files['channels'] = channels_path

    # Export channels.json describing the reference frames, if any were given
    if writes_channels_json:
        channels_json_path = export_channels_json(data, channels_json_path)
        created_files['channels_json'] = channels_json_path
    elif reference_frames:
        warnings.warn(
            "reference_frames were given but no channels.tsv is written "
            "(data and channels are required for that), so no channels.json "
            "sidecar was created — it would describe a column of a file that "
            "does not exist.",
            ValidationWarning
        )
    elif channels_json_path.exists():
        warnings.warn(
            f"'{channels_json_path.name}' already exists but no "
            f"reference_frames were given, so it was left untouched and may "
            f"now describe a reference_frame column that the exported "
            f"channels.tsv no longer has.",
            ValidationWarning
        )

    # Export events.tsv if events are provided
    if writes_events:
        events_path = export_events_tsv(data, events_path)
        created_files['events'] = events_path

    # Export scans.tsv if acq_time is provided
    if data.acq_time is not None:
        # scans.tsv goes in the subject (or session) directory, not motion subdirectory
        if data.session:
            scans_dir = out_dir.parent  # Go up from motion/ to ses-XX/
            scans_filename = f"sub-{data.subject}_ses-{data.session}_scans.tsv"
        else:
            scans_dir = out_dir.parent  # Go up from motion/ to sub-XX/
            scans_filename = f"sub-{data.subject}_scans.tsv"
        
        scans_path = scans_dir / scans_filename
        scans_path = export_scans_tsv(data, scans_path)
        created_files['scans'] = scans_path
    
    return created_files


def export_json_metadata(data: MotionData, output_path: Union[str, Path]) -> Path:
    """
    Export metadata to a BIDS-compliant JSON file.
    
    Args:
        data: MotionData instance
        output_path: Path where JSON file will be written
    
    Returns:
        Path to the created JSON file
    """
    output_path = Path(output_path)
    
    # Get metadata dictionary
    metadata = data.to_metadata_dict()
    
    # Write JSON with proper formatting
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)
        f.write('\n')  # Add trailing newline (BIDS convention)
    
    return output_path


def export_tsv_data(data: MotionData, output_path: Union[str, Path]) -> Path:
    """
    Export motion time series data to a BIDS-compliant TSV file.
    
    Note: BIDS motion.tsv files should NOT include a header row.
    Column descriptions are provided in the accompanying channels.tsv file.
    
    Args:
        data: MotionData instance with data array
        output_path: Path where TSV file will be written
    
    Returns:
        Path to the created TSV file
    
    Raises:
        ValueError: If data is not defined
    """
    output_path = Path(output_path)
    
    # Import numpy here to avoid requiring it if not using data export
    import numpy as np
    
    # Ensure data is 2D
    if data.data.ndim == 1:
        data_array = data.data.reshape(-1, 1)
    else:
        data_array = data.data
    
    # Write TSV file WITHOUT header (per BIDS specification for motion data)
    np.savetxt(output_path, data_array, delimiter='\t', fmt='%.6f')
    
    return output_path


def export_channels_tsv(data: MotionData, output_path: Union[str, Path]) -> Path:
    """
    Export channel information to a BIDS-compliant channels.tsv file.
    
    This file describes the channels/columns in the main motion data TSV.
    According to BIDS specification for motion data, channels.tsv must include:
    - name: REQUIRED
    - component: REQUIRED (e.g., x, y, z, quat_x, etc.)
    - type: REQUIRED (e.g., POS, ORNT, LATENCY, etc.)
    - tracked_point: REQUIRED (label of the tracked point)
    - units: REQUIRED (e.g., mm, rad, s)
    
    And optionally:
    - placement, reference_frame, description, sampling_frequency, status, status_description
    
    The MotionData instance MUST have a channels list with Channel objects.
    
    Args:
        data: MotionData instance with channels defined
        output_path: Path where channels TSV file will be written
    
    Returns:
        Path to the created channels.tsv file
    
    Raises:
        ValueError: If channels list is empty
    """
    output_path = Path(output_path)
    
    if not data.channels:
        raise ValueError("Channels list must be defined to export channels.tsv")
    
    # Define required and optional fields
    required_fields = ['name', 'component', 'type', 'tracked_point', 'units']
    optional_fields = ['placement', 'reference_frame', 'description', 
                      'sampling_frequency', 'status', 'status_description']
    all_known_fields = set(required_fields + optional_fields)
    
    # Validate channels before writing
    for i, channel in enumerate(data.channels):
        row_dict = channel.to_tsv_row()
        
        # Check if all required fields are present
        missing_required = [f for f in required_fields if f not in row_dict or row_dict[f] is None]
        if missing_required:
            raise ValueError(
                f"Channel {i} is missing required fields: {missing_required}. "
                f"All channels.tsv files MUST have: {required_fields}"
            )
        
        # Warn about unknown fields
        unknown_fields = [f for f in row_dict.keys() if f not in all_known_fields]
        if unknown_fields:
            warnings.warn(
                f"Channel {i} contains unknown fields: {unknown_fields}. "
                f"These fields are not in the required ({required_fields}) or "
                f"optional ({optional_fields}) BIDS fields.",
                ValidationWarning
            )
    
    # Write channels.tsv with BIDS-required columns
    with open(output_path, 'w', encoding='utf-8') as f:
        # Start with required fields
        fields = required_fields.copy()
        
        # Check if any channel has optional fields using Channel.to_tsv_row()
        for field in optional_fields:
            if any(field in ch.to_tsv_row() for ch in data.channels):
                fields.append(field)
        
        # Write header
        f.write('\t'.join(fields) + '\n')
        
        # Write each channel as a row using Channel.to_tsv_row()
        for channel in data.channels:
            row_dict = channel.to_tsv_row()
            row_values = []
            for field in fields:
                value = row_dict.get(field)
                # Convert None to 'n/a' for TSV
                row_values.append(str(value) if value is not None else 'n/a')
            f.write('\t'.join(row_values) + '\n')
    
    return output_path


def export_events_tsv(data: MotionData, output_path: Union[str, Path]) -> Path:
    """
    Export event markers to a BIDS-compliant events.tsv file.

    Each entry in ``data.events`` is a dict with the required ``onset`` and
    ``duration`` (both in seconds, relative to the first sample of the
    accompanying ``*_motion.tsv``), plus any optional BIDS columns such as
    ``trial_type``, ``value``, or ``sample``. Rows are written sorted by
    onset. Unlike scans.tsv, this file is written fresh each call (no
    existing-row merge) — it describes a single recording, not an
    accumulating log.

    Args:
        data: MotionData instance with events defined
        output_path: Path where events.tsv will be written

    Returns:
        Path to the created events.tsv file

    Raises:
        ValueError: If events is empty, or an event is missing a required field

    Reference:
        https://bids-specification.readthedocs.io/en/stable/modality-specific-files/motion.html
    """
    output_path = Path(output_path)

    events = data.events
    if not events:
        raise ValueError("MotionData.events must be defined to export events.tsv")

    required_fields = ['onset', 'duration']
    optional_fields = ['trial_type', 'value', 'sample']
    all_known_fields = set(required_fields + optional_fields)

    for i, event in enumerate(events):
        missing_required = [f for f in required_fields if event.get(f) is None]
        if missing_required:
            raise ValueError(
                f"Event {i} is missing required fields: {missing_required}. "
                f"All events.tsv rows MUST have: {required_fields}"
            )

        unknown_fields = [f for f in event.keys() if f not in all_known_fields]
        if unknown_fields:
            warnings.warn(
                f"Event {i} contains fields not in the common BIDS set: "
                f"{unknown_fields}. These will be written as extra columns.",
                ValidationWarning
            )

    # Start with required fields, then any optional/custom fields actually
    # used by at least one event, in first-seen order.
    fields = required_fields.copy()
    for event in events:
        for key in event.keys():
            if key not in fields:
                fields.append(key)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\t'.join(fields) + '\n')
        for event in sorted(events, key=lambda e: e['onset']):
            row_values = []
            for field_name in fields:
                value = event.get(field_name)
                if value is None:
                    row_values.append('n/a')
                elif isinstance(value, float):
                    row_values.append(f'{value:.6f}')
                else:
                    row_values.append(str(value))
            f.write('\t'.join(row_values) + '\n')

    return output_path


def export_channels_json(data: MotionData, output_path: Union[str, Path]) -> Path:
    """
    Export the reference frame description to a BIDS-compliant channels.json.

    The ``reference_frame`` column of ``*_channels.tsv`` only holds a label
    per channel (for example "global"). This sidecar describes what those
    labels mean: the direction of the spatial axes, the rotation order and
    rotation rule, and an optional free-form description.

    The MotionData instance MUST have ``reference_frames`` set to a list of
    :class:`~motionbids.reference_frame.ReferenceFrame` objects. Whether those
    frames line up with the labels used by the channels is reported by
    :func:`~motionbids.validator.validate_motion_data`.

    Args:
        data: MotionData instance with reference_frames defined
        output_path: Path where the channels.json file will be written

    Returns:
        Path to the created channels.json file

    Raises:
        ValueError: If no reference frames are defined, or if two frames
                    share the same name

    Reference:
        https://bids-specification.readthedocs.io/en/stable/modality-specific-files/motion.html#reference-frame-description-_channelsjson

    Example:
        >>> from motionbids import ReferenceFrame
        >>> motion.reference_frames = [
        ...     ReferenceFrame(name="global", spatial_axes="ALS",
        ...                    rotation_order="ZXY", rotation_rule="right-hand")
        ... ]
        >>> export_channels_json(motion, "sub-01_task-walk_tracksys-optical_channels.json")
    """
    output_path = Path(output_path)

    reference_frames = getattr(data, 'reference_frames', None)
    if not reference_frames:
        raise ValueError(
            "reference_frames must be defined to export channels.json. "
            "Provide a list of ReferenceFrame objects in "
            "MotionData.reference_frames."
        )

    channels_json = reference_frames_to_dict(reference_frames)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(channels_json, f, indent=2, ensure_ascii=False)
        f.write('\n')  # Add trailing newline (BIDS convention)

    return output_path


def export_scans_tsv(
    data: MotionData,
    output_path: Union[str, Path],
    relative_path: Optional[str] = None
) -> Path:
    """
    Export scans.tsv file for tracking acquisition times.
    
    The scans.tsv file provides metadata about when each file was acquired.
    This is created when acq_time is specified in the MotionData.
    Supports sub-millisecond precision in ISO 8601 format.
    
    Args:
        data: MotionData instance with acq_time field
        output_path: Path where scans.tsv will be written
        relative_path: Optional relative path to the motion file from subject/session directory.
                       If None, it will be auto-generated from the data.
    
    Returns:
        Path to the created scans.tsv file
    
    Reference:
        https://bids-specification.readthedocs.io/en/stable/modality-agnostic-files/data-summary-files.html#scans-file
    
    Example:
        >>> motion = MotionData(subject="01", task_name="walk", 
        ...                     acq_time="2023-06-15T14:30:00.123456", ...)
        >>> export_scans_tsv(motion, "bids_root/sub-01/sub-01_scans.tsv")
    """
    output_path = Path(output_path)
    
    if data.acq_time is None:
        raise ValueError("acq_time must be defined to export scans.tsv")
    
    # Generate relative path to motion file if not provided
    if relative_path is None:
        # Construct the relative path from the scans.tsv file location
        # The path should be relative to where scans.tsv is stored
        motion_filename = data.get_bids_filename(suffix="motion", extension="json")
        # scans.tsv is always in subject or session directory
        # So the path is always just motion/filename (never includes ses-XX/)
        relative_path = f"motion/{motion_filename}"
    
    # Check if file exists - if so, append; otherwise create with header
    file_exists = output_path.exists()
    
    if file_exists:
        # Read existing file to check if this entry already exists
        with open(output_path, 'r', encoding='utf-8') as f:
            existing_lines = f.readlines()

        # Match on the filename column (first TSV field), not a substring of
        # the whole row — otherwise prefix collisions (e.g. run-01 vs run-10)
        # would be treated as the same entry.
        def _row_matches(line: str) -> bool:
            return line.split('\t', 1)[0] == relative_path

        entry_exists = any(_row_matches(line) for line in existing_lines[1:])

        if entry_exists:
            # Update existing entry
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(existing_lines[0])  # Write header
                for line in existing_lines[1:]:
                    if _row_matches(line):
                        f.write(f'{relative_path}\t{data.acq_time}\n')
                    else:
                        f.write(line)
        else:
            # Append new entry
            with open(output_path, 'a', encoding='utf-8') as f:
                f.write(f'{relative_path}\t{data.acq_time}\n')
    else:
        # Create new file with header
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('filename\tacq_time\n')
            f.write(f'{relative_path}\t{data.acq_time}\n')
    
    return output_path


def create_bids_directory_structure(
    base_dir: Union[str, Path],
    subject: str,
    session: Optional[str] = None,
) -> Path:
    """
    Create BIDS-compliant directory structure for motion data.

    Creates:
        base_dir/sub-<subject>/[ses-<session>/]motion/

    A ``ses-<session>`` directory level is created when (and only when) a
    ``session`` is provided. This follows the BIDS rule that the session
    directory level must be present exactly when the ``ses-`` entity is used in
    filenames, and absent when it is not — keeping filenames and their on-disk
    location consistent.

    Args:
        base_dir: Base BIDS directory
        subject: Subject identifier
        session: Optional session identifier. When provided, a
                    ``ses-<session>`` directory level is created.

    Returns:
        Path to the motion data directory

    Example:
        >>> # No session: motion files live directly under the subject
        >>> motion_dir = create_bids_directory_structure("bids_root", "01")
        >>> print(motion_dir)
        bids_root/sub-01/motion

        >>> # With a session: a ses-<label> level is created
        >>> motion_dir = create_bids_directory_structure("bids_root", "01", "01")
        >>> print(motion_dir)
        bids_root/sub-01/ses-01/motion
    """
    base_dir = Path(base_dir)
    subject_dir = base_dir / f"sub-{subject}"

    # Create a session directory level whenever a session is given.
    if session:
        motion_dir = subject_dir / f"ses-{session}" / "motion"
    else:
        motion_dir = subject_dir / "motion"

    motion_dir.mkdir(parents=True, exist_ok=True)
    return motion_dir


def export_dataset_description(
    bids_root: Union[str, Path],
    name: str,
    bids_version: str = "1.9.0",
    authors: Optional[list] = None,
    **kwargs
) -> Path:
    """
    Create a dataset_description.json file for the BIDS dataset.
    
    This file is required at the root of every BIDS dataset.
    
    Args:
        bids_root: Root directory of the BIDS dataset
        name: Name of the dataset
        bids_version: BIDS version (default: "1.9.0")
        authors: List of dataset authors (optional)
        **kwargs: Additional fields to include in the dataset description
                  (e.g., License, Acknowledgements, HowToAcknowledge,
                  Funding, EthicsApprovals, ReferencesAndLinks, DatasetDOI)
    
    Returns:
        Path to the created dataset_description.json file
    
    Example:
        >>> export_dataset_description(
        ...     "bids_root",
        ...     name="My Motion Study",
        ...     authors=["Jane Doe", "John Smith"],
        ...     License="CC0",
        ...     Acknowledgements="Thanks to our participants"
        ... )
    """
    bids_root = Path(bids_root)
    output_path = bids_root / "dataset_description.json"
    
    # Check if kwargs keys are in PascalCase and warn if not
    for key in kwargs.keys():
        if not _is_pascal_case(key):
            warnings.warn(
                f"Key '{key}' in dataset_description is not in PascalCase. "
                f"BIDS recommends PascalCase for metadata keys (e.g., 'License', 'Funding').",
                UserWarning
            )
    
    description = {
        "Name": name,
        "BIDSVersion": bids_version,
    }
    
    if authors:
        description["Authors"] = authors
    
    # Add any additional fields from kwargs
    for key, value in kwargs.items():
        if value is not None:
            description[key] = value

    # check if file exists and warn if it does
    if output_path.exists():
        warnings.warn(
            f"dataset_description.json already exists at '{output_path}'. "
            "Existing file will be overwritten.",
            UserWarning
        )
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(description, f, indent=2, ensure_ascii=False)
        f.write('\n')
    
    return output_path


def export_participants_tsv(
    bids_root: Union[str, Path],
    participant_id: str,
    age: Optional[str] = None,
    sex: Optional[str] = None,
    handedness: Optional[str] = None,
    **kwargs
) -> Path:
    """
    Export or update a participants.tsv file in the BIDS dataset root.

    If participants.tsv already exists, the participant entry is appended
    or updated (matched by participant_id). If the file does not exist, it
    is created with a header row.

    The ``participant_id`` value is stored in the ``participant_id`` column
    and is automatically prefixed with ``sub-`` if not already present.

    Args:
        bids_root: Root directory of the BIDS dataset
        participant_id: Subject identifier (e.g., "01" or "sub-01")
        age: Age of the participant (string, e.g., "25" or "25-30")
        sex: Sex of the participant ("M", "F", or "O")
        handedness: Handedness ("L", "R", "A" for ambidextrous)
        **kwargs: Additional columns to include (e.g., group="control")

    Returns:
        Path to the created/updated participants.tsv file

    Reference:
        https://bids-specification.readthedocs.io/en/stable/modality-agnostic-files/participant-key-records.html

    Example:
        >>> export_participants_tsv(
        ...     "bids_root", participant_id="01",
        ...     age="25", sex="F", handedness="R", group="control"
        ... )
    """
    bids_root = Path(bids_root)
    output_path = bids_root / "participants.tsv"

    # Normalise participant_id to include "sub-" prefix
    if not participant_id.startswith("sub-"):
        participant_id = f"sub-{participant_id}"

    # Build the ordered set of columns.
    # "participant_id" is always first (BIDS requirement).
    base_columns = ["participant_id"]
    base_values: dict[str, str] = {"participant_id": participant_id}

    for col, val in [("age", age), ("sex", sex), ("handedness", handedness)]:
        if val is not None:
            base_columns.append(col)
            base_values[col] = val

    for col, val in kwargs.items():
        if val is not None:
            base_columns.append(col)
            base_values[col] = str(val)

    file_exists = output_path.exists()

    if file_exists:
        warnings.warn(
            f"participants.tsv already exists at '{output_path}'. "
            "Existing entries for other participants will be preserved; "
            "an entry for this participant will be added or updated.",
            UserWarning,
        )

        with open(output_path, "r", encoding="utf-8") as f:
            existing_lines = f.readlines()

        # Parse existing header
        header_cols = existing_lines[0].strip().split("\t")

        # Merge any new columns that don't already exist
        for col in base_columns:
            if col not in header_cols:
                header_cols.append(col)

        # Rebuild rows as list-of-dicts
        rows: list[dict[str, str]] = []
        entry_found = False
        for line in existing_lines[1:]:
            if not line.strip():
                continue
            parts = line.strip().split("\t")
            row = {header_cols[i]: (parts[i] if i < len(parts) else "n/a")
                   for i in range(len(header_cols))}
            if row.get("participant_id") == participant_id:
                # Update existing entry
                for col in base_columns:
                    row[col] = base_values.get(col, "n/a")
                entry_found = True
            rows.append(row)

        if not entry_found:
            new_row = {col: "n/a" for col in header_cols}
            new_row.update(base_values)
            rows.append(new_row)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\t".join(header_cols) + "\n")
            for row in rows:
                f.write("\t".join(row.get(col, "n/a") for col in header_cols) + "\n")
    else:
        bids_root.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\t".join(base_columns) + "\n")
            f.write("\t".join(base_values.get(col, "n/a") for col in base_columns) + "\n")

    return output_path
