"""
Dynamic datamodel generation from BIDS schema.

This module generates the MotionData dataclass dynamically from the BIDS schema
using bidsschematools, ensuring automatic synchronization with BIDS updates.
"""
from dataclasses import dataclass, field, fields as dataclass_fields
from typing import TYPE_CHECKING, Optional, List, Dict, Any
import numpy as np
from dataclasses_json import dataclass_json

from .channel import Channel
from .reference_frame import ReferenceFrame
from .schema_utils import (
    get_motion_metadata_fields,
    get_required_fields,
    get_recommended_fields,
    get_motion_entities,
)


if TYPE_CHECKING:
    # Static stub mirroring the runtime-generated dataclass so type checkers
    # can resolve ``MotionData`` as a class in annotations (the real class is
    # built dynamically below and is otherwise opaque to static analysis).
    @dataclass
    class MotionData:
        subject: str
        task_name: str
        tracksys: str
        sampling_frequency: float
        tracked_points_count: int
        manufacturer: Optional[str] = None
        manufacturers_model_name: Optional[str] = None
        software_versions: Optional[str] = None
        motion_channel_count: Optional[int] = None
        recording_duration: Optional[float] = None
        recording_type: Optional[str] = "continuous"
        session: Optional[str] = None
        acquisition: Optional[str] = None
        run: Optional[int] = None
        acq_time: Optional[str] = None
        data: Optional[np.ndarray] = None
        channels: Optional[List[Channel]] = None
        reference_frames: Optional[List[ReferenceFrame]] = None
        additional_metadata: Optional[Dict[str, Any]] = None

        def get_bids_filename(self, suffix: str = "motion", extension: str = "json") -> str: ...
        def to_metadata_dict(self) -> Dict[str, Any]: ...


def _snake_case(name: str) -> str:
    """Convert PascalCase to snake_case."""
    result = []
    for i, char in enumerate(name):
        if char.isupper() and i > 0:
            result.append('_')
        result.append(char.lower())
    return ''.join(result)


def _get_python_type(schema_type: str, schema_format: Optional[str] = None) -> type:
    """
    Convert BIDS schema type to Python type.
    
    Args:
        schema_type: BIDS schema type (e.g., 'string', 'number', 'integer', 'array')
        schema_format: Optional format specifier
    
    Returns:
        Python type
    """
    type_mapping = {
        'string': str,
        'number': float,
        'integer': int,
        'boolean': bool,
        'array': List[str],  # Default to List[str], can be specialized
    }
    
    return type_mapping.get(schema_type, str)


def _create_motion_data_class():
    """
    Dynamically create MotionData dataclass from BIDS schema.
    
    Returns:
        Dynamically generated MotionData class
    """
    # Get schema information
    metadata_fields = get_motion_metadata_fields()
    required_schema = get_required_fields()
    recommended_schema = get_recommended_fields()
    
    # Build field definitions
    class_fields = {}
    field_docs = {}
    
    # IMPORTANT: Required fields (no defaults) MUST come before optional fields (with defaults)
    # Otherwise Python raises: "non-default argument follows default argument"
    
    # Add required BIDS entities (not from schema metadata)
    class_fields['subject'] = (str, field(metadata={'bids_name': 'sub', 'required': True}))
    field_docs['subject'] = "Subject identifier (BIDS entity 'sub')"
    
    class_fields['task_name'] = (str, field(metadata={'bids_name': 'TaskName', 'required': True}))
    field_docs['task_name'] = "Name of the task (BIDS metadata 'TaskName')"
    
    # Add tracksys as required (per BIDS motion spec)
    class_fields['tracksys'] = (str, field(metadata={'bids_name': 'tracksys', 'required': True}))
    field_docs['tracksys'] = "Tracking system label (BIDS entity 'tracksys') - REQUIRED for filenames"
    
    # Add required metadata fields from schema
    for schema_name in required_schema:
        if schema_name in metadata_fields:
            field_info = metadata_fields[schema_name]
            python_name = _snake_case(schema_name)
            python_type = _get_python_type(field_info.get('type', 'string'))
            
            # Skip if already added (like task_name)
            if python_name not in class_fields:
                class_fields[python_name] = (
                    python_type,
                    field(metadata={'bids_name': schema_name, 'required': True})
                )
                field_docs[python_name] = field_info.get('description', '').strip()
    
    # Add recommended metadata fields from schema
    for schema_name in recommended_schema:
        if schema_name in metadata_fields:
            field_info = metadata_fields[schema_name]
            python_name = _snake_case(schema_name)
            python_type = _get_python_type(field_info.get('type', 'string'))
            
            class_fields[python_name] = (
                Optional[python_type],
                field(default=None, metadata={'bids_name': schema_name, 'recommended': True})
            )
            field_docs[python_name] = field_info.get('description', '').strip()
    
    # RecordingType has a default value
    if 'recording_type' in class_fields:
        class_fields['recording_type'] = (
            Optional[str],
            field(default="continuous", metadata={'bids_name': 'RecordingType', 'recommended': True})
        )
    
    # Add optional BIDS entities
    class_fields['session'] = (
        Optional[str],
        field(default=None, metadata={'bids_name': 'ses', 'optional': True})
    )
    field_docs['session'] = "Session identifier (BIDS entity 'ses')"
    
    class_fields['acquisition'] = (
        Optional[str],
        field(default=None, metadata={'bids_name': 'acq', 'optional': True})
    )
    field_docs['acquisition'] = "Acquisition label (BIDS entity 'acq')"
    
    class_fields['run'] = (
        Optional[int],
        field(default=None, metadata={'bids_name': 'run', 'optional': True})
    )
    field_docs['run'] = "Run index (BIDS entity 'run')"
    
    class_fields['acq_time'] = (
        Optional[str],
        field(default=None, metadata={'optional': True})
    )
    field_docs['acq_time'] = "Acquisition time in ISO 8601 format with optional fractional seconds"
    
    # Add motion data fields - These have defaults to avoid field ordering issues,
    # but __post_init__ will validate they are actually provided
    class_fields['data'] = (
        Optional[np.ndarray],
        field(default=None, repr=False, metadata={'motion_data': True, 'required': True})
    )
    field_docs['data'] = "NumPy array containing motion time series data (shape: n_timepoints × n_channels) - REQUIRED"
    
    class_fields['channels'] = (
        Optional[List[Channel]],
        field(default=None, metadata={'motion_data': True, 'required': True})
    )
    field_docs['channels'] = "List of Channel objects defining channel metadata (REQUIRED). Must match number of data columns."

    class_fields['reference_frames'] = (
        Optional[List[ReferenceFrame]],
        field(default=None, metadata={'motion_data': True, 'optional': True})
    )
    field_docs['reference_frames'] = (
        "List of ReferenceFrame objects describing the levels of the "
        "'reference_frame' channel column. Exported as *_channels.json."
    )

    class_fields['events'] = (
        Optional[List[Dict[str, Any]]],
        field(default=None, metadata={'motion_data': True, 'optional': True})
    )
    field_docs['events'] = (
        "List of event dicts, each with at least 'onset' and 'duration' "
        "in seconds (plus optional BIDS columns like 'trial_type', "
        "'value', 'sample'). Exported as *_events.tsv alongside the "
        "motion recording."
    )

    class_fields['additional_metadata'] = (
        Optional[Dict[str, Any]],
        field(default_factory=dict, metadata={'optional': True})
    )
    field_docs['additional_metadata'] = "Dictionary for any additional custom metadata"
    
    # Create docstring
    docstring = """
    Dataclass representing BIDS-compliant motion capture data.
    
    This class is dynamically generated from the BIDS schema using bidsschematools.
    
    **Data Format:**
    - `data`: NumPy array where **rows = timepoints** and **columns = channels** (REQUIRED)
    - `channels`: List of Channel objects defining channel metadata (REQUIRED)
    
    The `channels` list follows the BIDS specification for channels.tsv files.
    Each Channel object contains: name, component, type, tracked_point, units (all required),
    plus optional fields like placement, reference_frame, description, sampling_frequency, status.

    The number of Channel objects MUST match the number of columns in the data array.

    The optional `reference_frames` list describes what the labels in the
    `reference_frame` channel column mean (axis directions, rotation order and
    rule) and is exported as the *_channels.json sidecar.

    Required Fields (must be provided):
"""
    
    for name, (typ, fld) in class_fields.items():
        if fld.metadata.get('required'):
            docstring += f"        {name}: {field_docs.get(name, '')}\n"
    
    docstring += "\n    Recommended Fields (should be provided when available):\n"
    for name, (typ, fld) in class_fields.items():
        if fld.metadata.get('recommended'):
            docstring += f"        {name}: {field_docs.get(name, '')}\n"
    
    docstring += "\n    Optional Fields:\n"
    for name, (typ, fld) in class_fields.items():
        if fld.metadata.get('optional') or fld.metadata.get('motion_data'):
            docstring += f"        {name}: {field_docs.get(name, '')}\n"
    
    docstring += """
    Example:
        >>> import numpy as np
        >>> from motionbids import Channel
        >>> data = np.random.randn(1000, 30)  # 1000 timepoints, 30 channels
        >>> channels = [
        ...     Channel(channel_name=f"marker{i}_{ax}", channel_component=ax,
        ...             channel_type="POS", channel_tracked_point=f"marker{i}",
        ...             channel_units="mm")
        ...     for i in range(10) for ax in ["x", "y", "z"]
        ... ]
        >>> motion = MotionData(
        ...     subject="01",
        ...     task_name="walk",
        ...     tracksys="optical",
        ...     sampling_frequency=120.0,
        ...     tracked_points_count=10,
        ...     data=data,
        ...     channels=channels,
        ... )
    """
    
    # Create the base class with annotations and validation
    class MotionDataBase:
        __doc__ = docstring
        __annotations__ = {}
        
        def __post_init__(self):
            """Validate basic field types and constraints."""
            if self.sampling_frequency <= 0:
                raise ValueError("sampling_frequency must be positive")
            
            if self.tracked_points_count <= 0:
                raise ValueError("tracked_points_count must be positive")
            
            if self.run is not None and self.run < 1:
                raise ValueError("run must be >= 1")
            
            # Validate data and channels together - both required if either is provided
            if self.data is not None or self.channels is not None:
                if self.data is None:
                    raise ValueError("data is required when channels are provided")
                
                if self.channels is None:
                    raise ValueError("channels is required when data is provided")
                
                if not isinstance(self.data, np.ndarray):
                    raise TypeError("data must be a numpy array")
                
                if self.data.ndim not in [1, 2]:
                    raise ValueError("data must be 1D or 2D array")
                
                # Determine expected number of channels
                if self.data.ndim == 1:
                    expected_channels = 1
                else:
                    expected_channels = self.data.shape[1]
                
                # Validate channels list length matches data dimensions
                if len(self.channels) != expected_channels:
                    raise ValueError(
                        f"Number of channels ({len(self.channels)}) must match "
                        f"data columns ({expected_channels})"
                    )
                
                # Channel validation happens in Channel.__post_init__

            # Validate reference frame descriptions, if any were given.
            # Each frame describes one level of the 'reference_frame' column,
            # so the names must be unique — a duplicate would silently drop a
            # level from the exported channels.json.
            if self.reference_frames is not None:
                if isinstance(self.reference_frames, (ReferenceFrame, str)):
                    raise TypeError(
                        "reference_frames must be a list of ReferenceFrame "
                        "objects, not a single object"
                    )

                # Materialise first: an iterator would be drained by the
                # checks below and reach the exporter empty.
                self.reference_frames = list(self.reference_frames)

                seen_names = set()
                for frame in self.reference_frames:
                    if not isinstance(frame, ReferenceFrame):
                        raise TypeError(
                            f"reference_frames must contain ReferenceFrame "
                            f"objects, got {type(frame).__name__}"
                        )
                    if frame.name in seen_names:
                        raise ValueError(
                            f"Duplicate reference frame name '{frame.name}'. "
                            f"Each frame describes one level of the "
                            f"'reference_frame' column and must have a "
                            f"unique name."
                        )
                    seen_names.add(frame.name)

            # Validate events, if any were given. Field-level checks (e.g.
            # every event having 'onset'/'duration') happen at export time
            # in export_events_tsv, same as channels.tsv's required fields
            # are checked in export_channels_tsv rather than here.
            if self.events is not None:
                if isinstance(self.events, dict):
                    raise TypeError(
                        "events must be a list of event dicts, not a "
                        "single dict"
                    )

                # Materialise first: an iterator would be drained by the
                # check below and reach the exporter empty.
                self.events = list(self.events)

                for event in self.events:
                    if not isinstance(event, dict):
                        raise TypeError(
                            f"events must contain dicts, got "
                            f"{type(event).__name__}"
                        )

    # Add fields to the class
    for field_name, (field_type, field_def) in class_fields.items():
        MotionDataBase.__annotations__[field_name] = field_type
        setattr(MotionDataBase, field_name, field_def)
    
    # Apply dataclass decorators
    MotionData = dataclass(MotionDataBase)
    MotionData = dataclass_json(MotionData)
    
    # Add helper methods
    def get_bids_filename(self, suffix: str = "motion", extension: str = "json") -> str:
        """
        Generate BIDS-compliant filename for this motion data.
        
        Args:
            suffix: BIDS suffix (default: 'motion')
            extension: File extension without dot (default: 'json')
        
        Returns:
            BIDS-compliant filename string
        
        Raises:
            ValueError: If tracksys is not provided (required for motion data)
        """
        if not self.tracksys:
            raise ValueError(
                "tracksys entity is required for BIDS motion data filenames. "
                "Please provide a tracking system label (e.g., 'optical', 'imu', 'video')."
            )
        
        parts = [f"sub-{self.subject}"]
        
        if self.session:
            parts.append(f"ses-{self.session}")
        
        parts.append(f"task-{self.task_name}")
        
        # tracksys is REQUIRED and comes before acq
        parts.append(f"tracksys-{self.tracksys}")
        
        if self.acquisition:
            parts.append(f"acq-{self.acquisition}")
        
        if self.run:
            parts.append(f"run-{self.run:02d}")
        
        parts.append(suffix)
        
        filename = "_".join(parts) + f".{extension}"
        return filename
    
    MotionData.get_bids_filename = get_bids_filename
    
    def to_metadata_dict(self) -> Dict[str, Any]:
        """
        Convert MotionData to a dictionary suitable for JSON export.
        
        Returns:
            Dictionary containing all metadata fields (excluding data array, columns, and units)
        """
        metadata = {}
        
        # Iterate through all fields and export based on BIDS names
        for fld in dataclass_fields(self):
            value = getattr(self, fld.name)
            
            # Skip None values, data fields, and entity fields
            if value is None:
                continue
            if fld.metadata.get('motion_data'):
                continue
            if fld.name in ['subject', 'session', 'acquisition', 'run', 'tracksys', 'acq_time', 'additional_metadata']:
                continue
            
            # Get BIDS name from metadata
            bids_name = fld.metadata.get('bids_name', fld.name)
            
            # Convert snake_case back to PascalCase if no BIDS name
            if bids_name == fld.name and '_' in fld.name:
                bids_name = ''.join(word.capitalize() for word in fld.name.split('_'))
            
            metadata[bids_name] = value
        
        # Add any additional metadata
        if self.additional_metadata:
            metadata.update(self.additional_metadata)
        
        return metadata
    
    MotionData.to_metadata_dict = to_metadata_dict
    
    return MotionData


# The dynamically-generated class is built on first access (parsing the BIDS
# schema is expensive; callers who only need export helpers should not pay
# that cost on ``import motionbids``).
_motion_data_cls = None


def __getattr__(name: str):
    if name == "MotionData":
        global _motion_data_cls
        if _motion_data_cls is None:
            _motion_data_cls = _create_motion_data_class()
        return _motion_data_cls
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ['MotionData']
