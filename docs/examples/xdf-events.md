# Multi-IMU recording with task markers (`.xdf`)

Converts a multi-IMU XDF recording with task markers into BIDS, writing one
`*_events.tsv` per sensor from merged marker streams.

**This example shows how to:**

- Load an XDF file with several independent `Motion` streams and several
  independent `Markers` streams
- Recompute the sampling rate from timestamps when the nominal rate declared
  in the XDF header doesn't match what was actually recorded
- Treat two unsynchronized IMU sensors as two separate BIDS recordings, each
  with its own `tracksys` label, rather than resampling them onto a shared
  clock
- Merge multiple XDF marker streams into one `*_events.tsv` per recording
  with `events_from_xdf_markers()`

!!! note "Requirements"
    ```bash
    pip install motionbids pyxdf numpy
    ```

```python title="examples/from_xdf_events.py"
--8<-- "examples/from_xdf_events.py"
```

## Next Steps

- [Movella DOT example](movella-xdf.md) — single-sensor IMU conversion from XDF
- [Workflow Guide](../workflow.md) — step-by-step explanation of each stage
- [Class Reference](../class-reference.md) — `MotionData` and `Channel` API
