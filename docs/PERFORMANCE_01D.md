# Block 01D — Performance engineering instruments

Targets unchanged: 60 Hz native graphics, mean >=59.5 FPS, p99 frame interval <=20 ms, idle memory <=500 MiB, unplugged deep-sleep drain <=0.5 percentage points/hour over >=8 hours. These are objectives, not measurements. Do not tune voltage, frequency, charger, thermal protection or suspend controls before validated BSP support.

## Frame diagnostic

Build the existing Qt Quick application with Qt 6.5+ (laboratory target Qt 6.8). Run on a development display with the intended native graphics backend. The explicit diagnostic flag animates the six System cards for 3 seconds of warmup then 60 seconds of recording. Do not navigate or change visibility during the run.

```
./build/ui/spyder-shell --frame-trace /path/to/new-trace.json
python3 performance/analyze_frames.py /path/to/new-trace.json
```

The Qt frameSwapped signal is timestamped with a steady clock. Preallocated bounded storage, no render-thread file I/O; JSON is emitted once after collection. Normal UI mode does not record or animate cards. Source is a swap proxy, not physical panel presentation or touch-to-photon latency. The proxy analyzer reports mean FPS over the full recording, p99 interval, max gap (including boundaries), and slow-frame count. Added provisional diagnostic threshold: max gap <=100 ms. No synthetic trace can automatically pass the physical gate. Qt offscreen/software output cannot be evidence of accelerated 60 FPS. The simplified workload is not yet a complete interaction benchmark.

## Running Linux hardware inventory

```
python3 performance/hardware_probe.py /path/to/new-hardware.json
```

Collect read-only memory (MemTotal minus MemAvailable), DRM connectors, render node availability, CPU policy, devfreq, thermal and sleep data. Node existence does not prove operation. Idle memory target must be measured after warm-up with System active and stable, across repeated samples; raw snapshot alone is not proof.

## Suspend and battery

```
python3 performance/power_probe.py snapshot /path/to/new-before.json
# Independently supervised and approved physical test, no USB or external power.
python3 performance/power_probe.py snapshot /path/to/new-after.json
python3 performance/power_probe.py compare /path/to/new-before.json /path/to/new-after.json
```

Snapshots use Linux CLOCK_BOOTTIME vs CLOCK_MONOTONIC, same boot ID, one discharging battery, known offline external supply endpoints, battery capacity and suspend-success counter. The delta estimates suspended time. The proxy requires >=95% suspended time, >=8 h elapsed, selected deep mode at both endpoints, successful suspend count increase and <=0.5 pp/h. Endpoint observations do not establish continuous unplugging, mode during the entire test, or actual SoC rail power. Use independent power observation and kernel traces for physical acceptance. Battery percentage is coarse; collect energy/charge counters where exposed and repeat tests. Keep thermal protections enabled. Do not schedule polling during suspend tests.

## Test matrix for release

Native hardware: repeated cold boots and wake cycles, idle/resume RAM, page-flip/presentation timestamps, input-to-photon latency, sustained UI/GPU activity, CPU/GPU runtime PM, 8-hour sleep, thermal under load, safe charging, Wi-Fi reconnect, crash and recovery, stock restore. Attach raw logs/build IDs and independent physical observations to the acceptance report. No automatic mapping from diagnostic proxy to `tools/acceptance.py` is provided.

Authoring tests: Python fixtures (including wrong board, bad kernel, frame stall, invalid clocks/reboot/charging), standalone C++ bounded frame buffer test; Qt integration and ARM64 physical measurements not executed here. C++ unit test:

```
g++ -std=c++17 -Wall -Wextra -Werror -pthread tests/frame_trace.cpp -o /tmp/spyder-frame-test
/tmp/spyder-frame-test
python3 -m unittest discover -s tools -v
```
