# Experience 003 — Block 01 / System Experience candidate

Cumulative successor to 002, preserving every previous file byte-for-byte. All new work is under `experience/`. This candidate adds HomeSurface, first-party catalog, Dock, searchable ApplicationLibrary, notification presentation, preview navigation history and an explicit unavailable-app surface. It reuses GlassOverlay, OverlayProfile, ControlPanel, WidgetPanel, SidePanel and LockSurface. The new preview entrypoint is `experience/shell/SystemExperience003.qml`; the earlier 002 entrypoint is kept for regression comparisons, not a second production shell. The provisional icon glyphs are not final branded assets.

## Native preview and validation

Requires Qt >= 6.5 (Quick, Controls, Layouts, Effects). Run `qml experience/shell/SystemExperience003.qml` with a compatible Qt runner. Test at 320x460, 360x740 and the S9's actual logical resolution. Home scrolls on small displays, Dock and navigation controls stay visible. Test Dashboard/Minimal, light/dark, app catalog search, selecting apps, widgets, control, security, edge, inbox filter, recent, clear history, opening and closing panels, lock preview, keyboard focus and reduced motion/transparency. `Ctrl+M`, `Ctrl+T`, `Ctrl+B` retain the 002 comparison controls. No new persistent animation loop or background service. The overlay uses the unchanged reference profile (NavigationOverlayKit 0.2.0); true blur and gesture timing must be validated with a compatible Qt renderer. The native QML runtime was unavailable here, so even compilation and input interactions are unverified. Test report covers Python guard fixtures, Node execution of actual QML JS functions, and static source assertions only.

## Integration checklist — open; requires owners

- Confirm live branch, actual 02B deployment/merge and build integration head. No shared file moves or build changes in this archive.
- Core: agreed shell presentation and launch API v1 (allow-listed app IDs, capability/state and launch result), task switcher API v1 (redacted metadata only), notification API v1 (verified state, privacy policy, unread, dismiss); session, isolation, power, gesture arbitration and motion/backdrop contracts from 001/002 remain proposals. No app launch, real multitasking, notification delivery or security operation is implemented by this UI. The recent panel is preview route history only; no snapshots. Lock preview clears history and hides the base but is not a security boundary. Platform supplies actual hardware state through approved APIs.
- Agree with Core/Platform on QML resource registration and production shell integration; preserve 02B features and diagnostic/benchmark route. Then compile/lint, test input and accessibility, check physical-device rendering, compare against NavigationOverlayKit, and measure frame times/power. 60 FPS is an acceptance target, not a result. Block 01 remains open until integration and visual/device acceptance; Block 02 is not implemented here.

## Apply safely

Delivery filename `spider-update.zip`, release ID `spyder-experience-003`. The existing main-branch auto-unpacker is NOT a safe application mechanism. Do not feed this to it until workflow owners implement branch/manifest/conflict checks. From a trusted archive, use the guard on a real checkout of `dev/experience`, with exclusive access:

```sh
PATCH="$HOME/Downloads/spider-update.zip"
GUARD_DIR="$(mktemp -d)"
unzip -p "$PATCH" experience/tools/apply_experience_003.py > "$GUARD_DIR/apply.py"
python3 "$GUARD_DIR/apply.py" "$PATCH" --repo .
# Only after PASS and with no concurrent writes:
python3 "$GUARD_DIR/apply.py" "$PATCH" --repo . --apply
```

No files changed relative to 002; original base is the supplied Git archive commit, not verified against remote. Existing exact bytes are skipped, differing paths or wrong branch/base cause STOP before writing. No deletions. No automated commit/push. SHA-256 verifies integrity, not publisher identity. Original and previous manifests are historical snapshots; the current manifest is `experience/updates/003.json`.
