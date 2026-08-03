"""
BIDS schema constants for motion data validation.

This module defines the allowed values for channel components and types
according to the BIDS specification.
"""

# Allowed channel components (from BIDS schema)
ALLOWED_CHANNEL_COMPONENTS = {
    'x',       # Position along X-axis, rotation about X-axis, or magnetic field strength along X-axis
    'y',       # Position along Y-axis, rotation about Y-axis, or magnetic field strength along Y-axis
    'z',       # Position along Z-axis, rotation about Z-axis, or magnetic field strength along Z-axis
    'quat_x',  # Quaternion component associated with X-axis
    'quat_y',  # Quaternion component associated with Y-axis
    'quat_z',  # Quaternion component associated with Z-axis
    'quat_w',  # Non-axial quaternion component
    'n/a',     # Channels with no corresponding spatial axis
}

# Allowed channel types (from BIDS schema - uppercase required)
ALLOWED_CHANNEL_TYPES = {
    'POS',       # Position in space
    'ORNT',      # Orientation
    'VEL',       # Velocity
    'ACCEL',     # Accelerometer
    'GYRO',      # Gyrometer
    'ANGACCEL',  # Angular acceleration
    'MAGN',      # Magnetic field strength
    'JNTANG',    # Joint angle between bodyparts
    'LATENCY',   # Sample latency from recording onset
    'MISC',      # Miscellaneous channels
}

# --- Reference frame description (*_channels.json) ---

# Allowed values for `RotationOrder` (from BIDS schema, objects.metadata)
ALLOWED_ROTATION_ORDERS = {
    'XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX',
    'n/a',
}

# Allowed values for `RotationRule` (from BIDS schema, objects.metadata)
ALLOWED_ROTATION_RULES = {
    'left-hand',   # rotations are clockwise around an axis seen from its positive direction
    'right-hand',  # rotations are counter-clockwise
    'n/a',
}

# Characters used by `SpatialAxes`. The motion specification names the axis
# directions anatomically; the `SpatialAxes` object in the BIDS schema uses the
# equivalent egocentric set. Both are accepted here, the anatomical set being
# the one shown in the reference frame section of the motion specification.
SPATIAL_AXES_ANATOMICAL = {
    'A',  # anterior
    'P',  # posterior
    'L',  # left
    'R',  # right
    'S',  # superior
    'I',  # inferior
}
SPATIAL_AXES_EGOCENTRIC = {
    'F',  # forward  (= anterior)
    'B',  # backward (= posterior)
    'L',  # left
    'R',  # right
    'U',  # up       (= superior)
    'D',  # down     (= inferior)
}

# Placeholder for an axis that is not used (for example "F_R" in 2D data)
SPATIAL_AXES_UNUSED = '_'

SPATIAL_AXES_CHARACTERS = (
    SPATIAL_AXES_ANATOMICAL | SPATIAL_AXES_EGOCENTRIC | {SPATIAL_AXES_UNUSED}
)

# Egocentric characters mapped onto their anatomical counterpart, so that the
# same physical direction is recognised however it was written down.
SPATIAL_AXES_EQUIVALENTS = {
    'F': 'A',
    'B': 'P',
    'U': 'S',
    'D': 'I',
}

# Unit vectors of the anatomical characters in a right-handed
# anterior/left/superior basis, used to determine the handedness of a frame.
SPATIAL_AXES_VECTORS = {
    'A': (1, 0, 0),
    'P': (-1, 0, 0),
    'L': (0, 1, 0),
    'R': (0, -1, 0),
    'S': (0, 0, 1),
    'I': (0, 0, -1),
}

# Component requirements for each channel type
CHANNEL_TYPE_COMPONENT_REQUIREMENTS = {
    'POS': {'x', 'y', 'z'},                                           # Requires spatial axes
    'ORNT': {'x', 'y', 'z', 'quat_x', 'quat_y', 'quat_z', 'quat_w'}, # Requires axes or quaternions
    'VEL': {'x', 'y', 'z'},                                           # Requires spatial axes
    'ACCEL': {'x', 'y', 'z'},                                         # Requires spatial axes
    'GYRO': {'x', 'y', 'z'},                                          # Requires spatial axes
    'ANGACCEL': {'x', 'y', 'z'},                                      # Requires spatial axes
    'MAGN': {'x', 'y', 'z'},                                          # Requires spatial axes
    'JNTANG': ALLOWED_CHANNEL_COMPONENTS,                             # Can use any component
    'LATENCY': ALLOWED_CHANNEL_COMPONENTS,                            # Can use any component
    'MISC': ALLOWED_CHANNEL_COMPONENTS,                               # Can use any component
}
