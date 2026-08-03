"""
Tests for the reference frame description module.
"""
import pytest
from motionbids import ReferenceFrame, reference_frames_to_dict


# --- construction ------------------------------------------------------------

def test_reference_frame_minimal():
    """A frame described by a single key is valid."""
    frame = ReferenceFrame(name="global", spatial_axes="ALS")

    assert frame.name == "global"
    assert frame.spatial_axes == "ALS"
    assert frame.rotation_order is None
    assert frame.rotation_rule is None
    assert frame.description is None


def test_reference_frame_full():
    """A frame with every key set keeps all of them."""
    frame = ReferenceFrame(
        name="global",
        spatial_axes="PLS",
        rotation_order="ZXY",
        rotation_rule="right-hand",
        description="Global frame of the optical system",
    )

    assert frame.spatial_axes == "PLS"
    assert frame.rotation_order == "ZXY"
    assert frame.rotation_rule == "right-hand"
    assert frame.description == "Global frame of the optical system"


def test_reference_frame_description_only():
    """Description alone is enough to describe a frame."""
    frame = ReferenceFrame(name="local", description="Sensor-fixed frame")

    assert frame.to_level_dict() == {"Description": "Sensor-fixed frame"}


def test_reference_frame_unused_axis():
    """'_' marks an axis that is not used (for example in 2D data)."""
    frame = ReferenceFrame(name="planar", spatial_axes="P_S")

    assert frame.spatial_axes == "P_S"


@pytest.mark.parametrize("rotation_order", [
    "XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX", "n/a",
])
def test_valid_rotation_orders(rotation_order):
    """Every RotationOrder value of the BIDS schema is accepted."""
    frame = ReferenceFrame(name="global", rotation_order=rotation_order)

    assert frame.rotation_order == rotation_order


@pytest.mark.parametrize("rotation_rule", ["left-hand", "right-hand", "n/a"])
def test_valid_rotation_rules(rotation_rule):
    """Every RotationRule value of the BIDS schema is accepted."""
    frame = ReferenceFrame(name="global", rotation_rule=rotation_rule)

    assert frame.rotation_rule == rotation_rule


# --- validation --------------------------------------------------------------

def test_invalid_rotation_order():
    """An unknown rotation order is rejected."""
    with pytest.raises(ValueError, match="Invalid rotation_order"):
        ReferenceFrame(name="global", rotation_order="XYX")


def test_invalid_rotation_order_lowercase():
    """The rotation order is case-sensitive, as in the BIDS schema."""
    with pytest.raises(ValueError, match="Invalid rotation_order"):
        ReferenceFrame(name="global", rotation_order="xyz")


def test_invalid_rotation_rule():
    """An unknown rotation rule is rejected."""
    with pytest.raises(ValueError, match="Invalid rotation_rule"):
        ReferenceFrame(name="global", rotation_rule="clockwise")


@pytest.mark.parametrize("spatial_axes", ["ALSI", ""])
def test_spatial_axes_wrong_length(spatial_axes):
    """SpatialAxes carries at most one character per axis, and at least one."""
    with pytest.raises(ValueError, match="at most 3"):
        ReferenceFrame(name="global", spatial_axes=spatial_axes)


def test_spatial_axes_shorter_than_three_axes_warns():
    """A 2D frame is accepted, with a nudge to spell out the unused axis."""
    with pytest.warns(UserWarning, match="AL_"):
        frame = ReferenceFrame(name="planar", spatial_axes="AL")

    assert frame.to_level_dict() == {'SpatialAxes': 'AL'}
    assert frame.handedness is None


def test_spatial_axes_all_unused_is_rejected():
    """A frame whose every axis is unused describes no coordinate system."""
    with pytest.raises(ValueError, match="at least one axis"):
        ReferenceFrame(name="global", spatial_axes="___")


def test_spatial_axes_invalid_character():
    """Characters outside the allowed direction set are rejected."""
    with pytest.raises(ValueError, match="Invalid character"):
        ReferenceFrame(name="global", spatial_axes="ALQ")


def test_spatial_axes_lowercase_is_invalid():
    """The direction characters are uppercase."""
    with pytest.raises(ValueError, match="Invalid character"):
        ReferenceFrame(name="global", spatial_axes="als")


def test_spatial_axes_not_a_string():
    """A non-string SpatialAxes is a type error, not a value error."""
    with pytest.raises(TypeError, match="must be a string"):
        ReferenceFrame(name="global", spatial_axes=123)


def test_spatial_axes_direction_used_twice():
    """Two axes must not point along the same anatomical direction."""
    with pytest.raises(ValueError, match="used by more than one axis"):
        ReferenceFrame(name="global", spatial_axes="APS")


def test_spatial_axes_direction_used_twice_across_notations():
    """'A' and 'F' are the same direction, so "AFS" is a contradiction too."""
    with pytest.raises(ValueError, match="used by more than one axis"):
        ReferenceFrame(name="global", spatial_axes="AFS")


def test_spatial_axes_same_character_twice():
    """The very same character on two axes is caught as well."""
    with pytest.raises(ValueError, match="used by more than one axis"):
        ReferenceFrame(name="global", spatial_axes="LLS")


def test_spatial_axes_two_unused_axes_are_allowed():
    """'_' is not a direction, so it may appear more than once."""
    frame = ReferenceFrame(name="axial", spatial_axes="A__")

    assert frame.spatial_axes == "A__"


@pytest.mark.parametrize("name", ["", "   ", None])
def test_empty_name(name):
    """The level label must be a non-empty string."""
    with pytest.raises(ValueError, match="must be a non-empty string"):
        ReferenceFrame(name=name, spatial_axes="ALS")


@pytest.mark.parametrize("name", ["glo\tbal", "global\n", "global\r"])
def test_name_with_tsv_separator(name):
    """The name is written to a TSV cell, so separators are rejected."""
    with pytest.raises(ValueError, match="must not contain tabs or newlines"):
        ReferenceFrame(name=name, spatial_axes="ALS")


def test_frame_without_any_field():
    """A frame with nothing but a name describes nothing at all."""
    with pytest.raises(ValueError, match="describes nothing"):
        ReferenceFrame(name="global")


# --- egocentric characters ---------------------------------------------------

@pytest.mark.parametrize("spatial_axes, expected", [
    ("FLU", "ALS"),
    ("BLU", "PLS"),
    ("FRD", "ARI"),
])
def test_egocentric_characters_warn(spatial_axes, expected):
    """F/B/U/D are accepted, but the anatomical set is recommended."""
    with pytest.warns(UserWarning, match="forward/backward/up/down"):
        frame = ReferenceFrame(name="global", spatial_axes=spatial_axes)

    # The value is kept as written; only the suggestion is translated.
    assert frame.spatial_axes == spatial_axes
    assert frame.to_anatomical_axes() == expected


def test_anatomical_characters_do_not_warn(recwarn):
    """The anatomical characters of the motion spec are warning-free."""
    ReferenceFrame(name="global", spatial_axes="ALS")

    assert len(recwarn) == 0


def test_unused_axis_does_not_warn(recwarn):
    """'_' belongs to neither notation and must not trigger the warning."""
    ReferenceFrame(name="planar", spatial_axes="A_S")

    assert len(recwarn) == 0


def test_to_anatomical_axes_passthrough():
    """Anatomical characters are returned unchanged."""
    assert ReferenceFrame(
        name="global", spatial_axes="PLS"
    ).to_anatomical_axes() == "PLS"


def test_to_anatomical_axes_keeps_unused_axis():
    """'_' survives the translation to anatomical characters."""
    with pytest.warns(UserWarning, match="forward/backward/up/down"):
        frame = ReferenceFrame(name="planar", spatial_axes="F_U")

    assert frame.to_anatomical_axes() == "A_S"


def test_to_anatomical_axes_without_spatial_axes():
    """Without SpatialAxes there is nothing to translate."""
    frame = ReferenceFrame(name="global", description="Unspecified axes")

    assert frame.to_anatomical_axes() is None


# --- handedness --------------------------------------------------------------

@pytest.mark.parametrize("spatial_axes, expected", [
    ("ALS", "right-hand"),
    ("LSA", "right-hand"),   # same triad, cyclically permuted
    ("PLS", "left-hand"),
    ("ARS", "left-hand"),
    ("ALI", "left-hand"),
])
def test_handedness(spatial_axes, expected):
    """Handedness follows from the axis triad, not from the rotation rule."""
    assert ReferenceFrame(name="global", spatial_axes=spatial_axes).handedness == expected


def test_handedness_with_egocentric_characters():
    """Handedness is independent of the notation used."""
    with pytest.warns(UserWarning, match="forward/backward/up/down"):
        frame = ReferenceFrame(name="global", spatial_axes="FLU")

    assert frame.handedness == "right-hand"


def test_handedness_undefined_for_unused_axis():
    """A triad with an unused axis has no handedness."""
    assert ReferenceFrame(name="planar", spatial_axes="A_S").handedness is None


def test_handedness_without_spatial_axes():
    """Without SpatialAxes the handedness is unknown."""
    frame = ReferenceFrame(name="global", rotation_rule="right-hand")

    assert frame.handedness is None


def test_handedness_may_disagree_with_rotation_rule():
    """The two are independent fields; a mismatch is not an error."""
    frame = ReferenceFrame(
        name="global", spatial_axes="PLS", rotation_rule="right-hand"
    )

    assert frame.handedness == "left-hand"
    assert frame.rotation_rule == "right-hand"


# --- to_level_dict -----------------------------------------------------------

def test_to_level_dict_key_names_and_order():
    """The BIDS key names appear in specification order."""
    frame = ReferenceFrame(
        name="global",
        spatial_axes="ALS",
        rotation_order="ZXY",
        rotation_rule="right-hand",
        description="Global frame",
    )

    level = frame.to_level_dict()

    assert list(level.keys()) == [
        "SpatialAxes", "RotationOrder", "RotationRule", "Description"
    ]
    assert level == {
        "SpatialAxes": "ALS",
        "RotationOrder": "ZXY",
        "RotationRule": "right-hand",
        "Description": "Global frame",
    }


def test_to_level_dict_omits_unset_fields():
    """Fields that were not set are left out entirely."""
    level = ReferenceFrame(name="global", spatial_axes="ALS").to_level_dict()

    assert level == {"SpatialAxes": "ALS"}


def test_to_level_dict_does_not_contain_name():
    """The name is the level key, not a key inside the level."""
    level = ReferenceFrame(name="global", spatial_axes="ALS").to_level_dict()

    assert "name" not in level
    assert "Name" not in level


# --- reference_frames_to_dict ------------------------------------------------

def test_reference_frames_to_dict_single_frame():
    """One frame becomes one level of the reference_frame column."""
    frames = [ReferenceFrame(name="global", spatial_axes="ALS")]

    assert reference_frames_to_dict(frames) == {
        "reference_frame": {"Levels": {"global": {"SpatialAxes": "ALS"}}}
    }


def test_reference_frames_to_dict_multiple_frames():
    """Every frame becomes its own level, keyed by name."""
    frames = [
        ReferenceFrame(name="global", spatial_axes="ALS",
                       rotation_order="ZXY", rotation_rule="right-hand"),
        ReferenceFrame(name="local", description="Sensor-fixed frame"),
    ]

    result = reference_frames_to_dict(frames)
    levels = result["reference_frame"]["Levels"]

    assert list(levels.keys()) == ["global", "local"]
    assert levels["global"]["RotationOrder"] == "ZXY"
    assert levels["local"] == {"Description": "Sensor-fixed frame"}


def test_reference_frames_to_dict_accepts_any_iterable():
    """Any iterable of frames is accepted, not just a list."""
    frames = (ReferenceFrame(name=name, spatial_axes="ALS")
              for name in ("global", "local"))

    levels = reference_frames_to_dict(frames)["reference_frame"]["Levels"]

    assert sorted(levels) == ["global", "local"]


def test_reference_frames_to_dict_empty():
    """At least one frame is needed to describe the column."""
    with pytest.raises(ValueError, match="At least one ReferenceFrame"):
        reference_frames_to_dict([])


def test_reference_frames_to_dict_duplicate_names():
    """Two frames must not describe the same level."""
    frames = [
        ReferenceFrame(name="global", spatial_axes="ALS"),
        ReferenceFrame(name="global", description="Another global frame"),
    ]

    with pytest.raises(ValueError, match="Duplicate reference frame name"):
        reference_frames_to_dict(frames)


@pytest.mark.parametrize("frame", ["global", {"name": "global"}, None])
def test_reference_frames_to_dict_wrong_type(frame):
    """Only ReferenceFrame objects can be turned into levels."""
    with pytest.raises(TypeError, match="Expected ReferenceFrame objects"):
        reference_frames_to_dict([frame])
