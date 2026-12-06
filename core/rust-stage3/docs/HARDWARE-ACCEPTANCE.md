# Hardware acceptance gates (pending)

No hardware results are asserted. Do not flash this candidate.

| Gate | Required evidence |
| --- | --- |
| GPU | Actual Mali-G72 render node, EGL renderer and driver log; no software fallback |
| Display | KMS/DRM page flips, pixel format, orientation, correct refresh and blank/unblank |
| Input | Calibrated touch coordinates, interrupted gestures, suspend/resume and lost-contact cases |
| Sensors | Timestamped IIO gravity/gyro readings, orientation mapping, tilt stability |
| Motion | Frame pacing, frame-time p50/p95/p99, latency, dropped frames under stress; 60 Hz target on S9 |
| Power | Measured RAM/GPU/CPU, battery current, heat and deep sleep; power/thermal policy verified |
| Security | Real authentication before shell access, isolation and privilege boundary, Trust Engine integration |
| Recovery | Known-good boot/recovery and update rollback validated without user-data loss |

Desktop software rendering is useful for pixel tests but does not satisfy these gates. The use of SDL2 and OpenGL desktop in the preview is a deliberate review-only decision; final compositor and graphics backend depend on device capabilities.
