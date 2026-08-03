"""
Reference frame descriptions for BIDS-compliant motion data.

A reference frame specifies the origin and orientation of the spatial axes the
motion data are to be interpreted in. Channels point at a reference frame *by
name*, through the ``reference_frame`` column of ``*_channels.tsv``; the frames
themselves are described in the accompanying ``*_channels.json`` sidecar.

See the BIDS specification:
https://bids-specification.readthedocs.io/en/stable/modality-specific-files/motion.html#reference-frame-description-_channelsjson
"""
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional
import warnings

from .bids_constants import (
    ALLOWED_ROTATION_ORDERS,
    ALLOWED_ROTATION_RULES,
    SPATIAL_AXES_ANATOMICAL,
    SPATIAL_AXES_CHARACTERS,
    SPATIAL_AXES_EQUIVALENTS,
    SPATIAL_AXES_UNUSED,
    SPATIAL_AXES_VECTORS,
)


@dataclass
class ReferenceFrame:
    """
    Description of a single reference frame for ``*_channels.json``.

    Each instance describes one level of the ``reference_frame`` column of
    ``*_channels.tsv``: ``name`` is the value that appears in that column
    (for example ``"global"``), the remaining fields describe how data
    expressed in that frame are to be interpreted.

    Fields (per the BIDS motion specification):
        name: Level label, as used in the ``reference_frame`` column of
              ``*_channels.tsv`` (for example "global" or "local").
        spatial_axes: RECOMMENDED. The direction each of the X, Y, Z axes
              points to, as three characters from {'A', 'P', 'L', 'R', 'S',
              'I', '_'} — anterior, posterior, left, right, superior,
              inferior, and '_' for an unused axis. For example "ALS" means
              positive X is anterior, positive Y is left, positive Z is
              superior. The egocentric characters of the BIDS schema
              ({'F', 'B', 'L', 'R', 'U', 'D'} — forward, backward, left,
              right, up, down) are accepted as equivalents.
        rotation_order: RECOMMENDED. Sequence in which the extrinsic rotations
              are applied around the three axes. One of "XYZ", "XZY", "YXZ",
              "YZX", "ZXY", "ZYX" (or "n/a").
        rotation_rule: RECOMMENDED. Direction of rotation around each axis.
              One of "left-hand", "right-hand" (or "n/a").
        description: OPTIONAL, but RECOMMENDED if no other key is given.
              Free-form description of the reference frame.

    Example:
        >>> # Global frame of an optical system: X to the back, Y to the
        >>> # left, Z up — a left-handed triad, see `handedness`.
        >>> ReferenceFrame(
        ...     name="global",
        ...     spatial_axes="PLS",
        ...     rotation_order="ZXY",
        ...     rotation_rule="left-hand",
        ... ).to_level_dict()
        {'SpatialAxes': 'PLS', 'RotationOrder': 'ZXY', 'RotationRule': 'left-hand'}
    """

    name: str
    spatial_axes: Optional[str] = None
    rotation_order: Optional[str] = None
    rotation_rule: Optional[str] = None
    description: Optional[str] = None

    def __post_init__(self):
        """Validate the reference frame against the BIDS specification."""
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError(
                "Reference frame 'name' must be a non-empty string; it is the "
                "value used in the 'reference_frame' column of channels.tsv "
                "(for example 'global')."
            )

        # The name ends up in a TSV cell, so it must not carry separators.
        if any(char in self.name for char in ('\t', '\n', '\r')):
            raise ValueError(
                f"Reference frame name '{self.name}' must not contain tabs or "
                f"newlines: it is written to the 'reference_frame' column of "
                f"channels.tsv."
            )

        if self.spatial_axes is not None:
            self._validate_spatial_axes()

        if (self.rotation_order is not None
                and self.rotation_order not in ALLOWED_ROTATION_ORDERS):
            raise ValueError(
                f"Invalid rotation_order '{self.rotation_order}' for reference "
                f"frame '{self.name}'. Must be one of: "
                f"{sorted(ALLOWED_ROTATION_ORDERS)}"
            )

        if (self.rotation_rule is not None
                and self.rotation_rule not in ALLOWED_ROTATION_RULES):
            raise ValueError(
                f"Invalid rotation_rule '{self.rotation_rule}' for reference "
                f"frame '{self.name}'. Must be one of: "
                f"{sorted(ALLOWED_ROTATION_RULES)}"
            )

        # "Description" is RECOMMENDED if no other key is present, so an
        # entirely empty frame describes nothing at all.
        if not any([self.spatial_axes, self.rotation_order,
                    self.rotation_rule, self.description]):
            raise ValueError(
                f"Reference frame '{self.name}' describes nothing. Provide at "
                f"least one of spatial_axes, rotation_order, rotation_rule, "
                f"or description."
            )

    def _validate_spatial_axes(self) -> None:
        """Validate the ``SpatialAxes`` string."""
        axes = self.spatial_axes

        if not isinstance(axes, str):
            raise TypeError(
                f"spatial_axes for reference frame '{self.name}' must be a "
                f"string, got {type(axes).__name__}"
            )

        # One character per spatial axis: the position in the string is what
        # maps a direction onto X, Y, or Z. A fourth character has no axis to
        # map onto, and an empty string describes nothing.
        if not 1 <= len(axes) <= 3:
            raise ValueError(
                f"Invalid spatial_axes '{axes}' for reference frame "
                f"'{self.name}': it takes one character per spatial axis, so "
                f"at least 1 and at most 3 (X, Y, and Z). Use "
                f"'{SPATIAL_AXES_UNUSED}' for an unused axis (for example "
                f"'P_S' when the Y axis is not used)."
            )

        invalid = [char for char in axes if char not in SPATIAL_AXES_CHARACTERS]
        if invalid:
            raise ValueError(
                f"Invalid character(s) {invalid} in spatial_axes '{axes}' for "
                f"reference frame '{self.name}'. Allowed characters are "
                f"{sorted(SPATIAL_AXES_CHARACTERS)} (anterior, posterior, "
                f"left, right, superior, inferior, and '_' for an unused "
                f"axis; forward/backward/up/down are accepted as equivalents "
                f"of anterior/posterior/superior/inferior)."
            )

        # A frame whose every axis is unused points nowhere at all.
        if set(axes) == {SPATIAL_AXES_UNUSED}:
            raise ValueError(
                f"Invalid spatial_axes '{axes}' for reference frame "
                f"'{self.name}': '{SPATIAL_AXES_UNUSED}' marks an axis that is "
                f"not used, so at least one axis must point somewhere."
            )

        # Two axes must not describe the same physical direction, in either
        # notation: "AP" or "AF" are both a contradiction on the anterior axis.
        seen_directions = set()
        for char in axes:
            if char == SPATIAL_AXES_UNUSED:
                continue
            anatomical = SPATIAL_AXES_EQUIVALENTS.get(char, char)
            direction = frozenset(
                {anatomical, _opposite_character(anatomical)}
            )
            if direction in seen_directions:
                raise ValueError(
                    f"Invalid spatial_axes '{axes}' for reference frame "
                    f"'{self.name}': the {'/'.join(sorted(direction))} "
                    f"direction is used by more than one axis. Each of the "
                    f"three axes must point along a different direction."
                )
            seen_directions.add(direction)

        # Fewer than three characters leaves it to the reader to assume the
        # remaining axes are unused; spelling that out is unambiguous.
        if len(axes) < 3:
            warnings.warn(
                f"spatial_axes '{axes}' for reference frame '{self.name}' "
                f"describes {len(axes)} of the 3 spatial axes. Consider "
                f"'{axes.ljust(3, SPATIAL_AXES_UNUSED)}', spelling out the "
                f"unused axes with '{SPATIAL_AXES_UNUSED}'.",
                UserWarning,
                stacklevel=4,
            )

        # Mixing the two notations is legal but confusing, and only the
        # anatomical set is spelled out in the motion specification.
        mixed = {char for char in axes
                 if char != SPATIAL_AXES_UNUSED
                 and char not in SPATIAL_AXES_ANATOMICAL}
        if mixed:
            warnings.warn(
                f"spatial_axes '{axes}' for reference frame '{self.name}' uses "
                f"{sorted(mixed)}. The motion specification describes "
                f"SpatialAxes with the characters "
                f"{sorted(SPATIAL_AXES_ANATOMICAL)}; "
                f"forward/backward/up/down are the equivalent characters of "
                f"the BIDS schema object. Consider "
                f"'{self.to_anatomical_axes()}' instead.",
                UserWarning,
                stacklevel=4,
            )

    @property
    def handedness(self) -> Optional[str]:
        """
        Handedness of the axis triad described by ``spatial_axes``.

        Returns ``"right-hand"`` when X × Y = Z, ``"left-hand"`` when
        X × Y = -Z, and ``None`` when ``spatial_axes`` is not set or leaves an
        axis unused (handedness is then undefined).

        This describes the *axes*, not the ``rotation_rule``. The two normally
        agree, so a mismatch is worth a second look at either the axis
        directions or the rotation convention.

        Example:
            >>> ReferenceFrame(name="global", spatial_axes="ALS").handedness
            'right-hand'
            >>> ReferenceFrame(name="global", spatial_axes="PLS").handedness
            'left-hand'
        """
        if (not self.spatial_axes
                or len(self.spatial_axes) != 3
                or SPATIAL_AXES_UNUSED in self.spatial_axes):
            return None

        x, y, z = (
            SPATIAL_AXES_VECTORS[SPATIAL_AXES_EQUIVALENTS.get(char, char)]
            for char in self.spatial_axes
        )

        # Scalar triple product x · (y × z): +1 for a right-handed triad.
        cross = (
            y[1] * z[2] - y[2] * z[1],
            y[2] * z[0] - y[0] * z[2],
            y[0] * z[1] - y[1] * z[0],
        )
        determinant = sum(a * b for a, b in zip(x, cross))

        return "right-hand" if determinant > 0 else "left-hand"

    def to_anatomical_axes(self) -> Optional[str]:
        """
        Return ``spatial_axes`` written with the anatomical characters only.

        Forward/backward/up/down are replaced by their
        anterior/posterior/superior/inferior equivalents. Returns ``None`` if
        ``spatial_axes`` is not set.
        """
        if self.spatial_axes is None:
            return None
        return ''.join(
            SPATIAL_AXES_EQUIVALENTS.get(char, char)
            for char in self.spatial_axes
        )

    def to_level_dict(self) -> Dict[str, str]:
        """
        Convert to the JSON object describing this level in channels.json.

        Returns:
            Dictionary with the BIDS key names, in specification order,
            containing only the fields that were set.
        """
        level: Dict[str, str] = {}

        if self.spatial_axes is not None:
            level['SpatialAxes'] = self.spatial_axes
        if self.rotation_order is not None:
            level['RotationOrder'] = self.rotation_order
        if self.rotation_rule is not None:
            level['RotationRule'] = self.rotation_rule
        # An empty description is no description: BIDS asks for unavailable
        # optional fields to be left out rather than written empty.
        if self.description:
            level['Description'] = self.description

        return level


_OPPOSITE_CHARACTERS = {'A': 'P', 'P': 'A', 'L': 'R', 'R': 'L', 'S': 'I', 'I': 'S'}


def _opposite_character(anatomical: str) -> str:
    """Return the anatomical character pointing the opposite way."""
    return _OPPOSITE_CHARACTERS[anatomical]


def reference_frames_to_dict(
    reference_frames: Iterable[ReferenceFrame]
) -> Dict[str, dict]:
    """
    Build the ``*_channels.json`` content describing the reference frames.

    Args:
        reference_frames: ReferenceFrame objects, one per level of the
                          ``reference_frame`` column of channels.tsv

    Returns:
        Dictionary ready to be written as ``*_channels.json``, of the form
        ``{"reference_frame": {"Levels": {<name>: {...}, ...}}}``

    Raises:
        ValueError: If no reference frames are given, or if two frames share
                    the same name

    Example:
        >>> frames = [ReferenceFrame(name="global", spatial_axes="ALS")]
        >>> reference_frames_to_dict(frames)
        {'reference_frame': {'Levels': {'global': {'SpatialAxes': 'ALS'}}}}
    """
    frames: List[ReferenceFrame] = list(reference_frames)

    if not frames:
        raise ValueError(
            "At least one ReferenceFrame is required to describe the "
            "'reference_frame' column in channels.json"
        )

    levels: Dict[str, dict] = {}
    for frame in frames:
        if not isinstance(frame, ReferenceFrame):
            raise TypeError(
                f"Expected ReferenceFrame objects, got "
                f"{type(frame).__name__}"
            )
        if frame.name in levels:
            raise ValueError(
                f"Duplicate reference frame name '{frame.name}'. Each frame "
                f"describes one level of the 'reference_frame' column and "
                f"must have a unique name."
            )
        levels[frame.name] = frame.to_level_dict()

    return {'reference_frame': {'Levels': levels}}
