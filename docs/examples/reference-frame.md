# Reference frame description (`*_channels.json`)

Describes the global coordinate system of an optical recording in the
`*_channels.json` sidecar.

**This example shows how to:**

- Label channels with a reference frame via `channel_reference_frame`
- Describe what that label means with a `ReferenceFrame` object
- Write the axis directions as a `SpatialAxes` string — here `"PLS"` for a
  system whose X points to the back, Y to the left and Z up
- Check the handedness that follows from those axis directions
- Export `*_channels.json` alongside the other BIDS files

!!! note "Requirements"
    ```bash
    pip install motionbids numpy
    ```

```python title="examples/reference_frame_optical.py"
--8<-- "examples/reference_frame_optical.py"
```

## Reading the `SpatialAxes` string

`SpatialAxes` has one character per axis, in the order X, Y, Z. Each character
names the direction that axis points **to**:

| Character | Direction |
|-----------|-----------|
| `A` | anterior (forward) |
| `P` | posterior (backward) |
| `L` | left |
| `R` | right |
| `S` | superior (up) |
| `I` | inferior (down) |
| `_` | axis not used |

So the optical system above — X to the back, Y to the left, Z up — is
`"PLS"`: **P**osterior, **L**eft, **S**uperior.

!!! info "Two character sets, one meaning"
    The reference frame section of the motion specification uses the anatomical
    characters `A`, `P`, `L`, `R`, `S`, `I`, `_`. The `SpatialAxes` *object* in
    the BIDS schema documents the equivalent egocentric characters `F`, `B`,
    `L`, `R`, `U`, `D`, `_` (forward, backward, left, right, up, down), so
    `"PLS"` and `"BLU"` describe the same frame. motionbids accepts both and
    emits a `UserWarning` when `F`/`B`/`U`/`D` are used, suggesting the
    anatomical spelling.

Back/left/up is a **left-handed** triad — X × Y points down, not up. The
`handedness` property derives this from the axis directions alone, which makes
it a useful cross-check against the `rotation_rule` you declared:

```python
frame = ReferenceFrame(name="global", spatial_axes="PLS")
frame.handedness  # 'left-hand'
```

## Output

`sub-01_task-walk_tracksys-optical_channels.json`:

```json
{
  "reference_frame": {
    "Levels": {
      "global": {
        "SpatialAxes": "PLS",
        "RotationOrder": "ZXY",
        "RotationRule": "left-hand",
        "Description": "Laboratory frame of the optical system. The origin is the calibration L-frame corner; X points to the back of the room, Y to the left, and Z upwards."
      }
    }
  }
}
```

## Next Steps

- [Vicon example](vicon-c3d.md) — optical marker conversion from C3D
- [Workflow Guide](../workflow.md) — step-by-step explanation of each stage
- [Class Reference](../class-reference.md) — `MotionData`, `Channel` and `ReferenceFrame` API
