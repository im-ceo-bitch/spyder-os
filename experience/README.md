# Spyder Experience Engineering — 001

Branch: `dev/experience`. Owner: Experience Engineering.

The supplied source archive has Git archive comment `b5d04c91e20512e8da44c6292d7d996375937de2`. It contains `system/ui/Main.qml` and no `experience/` directory. The separate 02B delivery contains `system/ui/Experience.qml` and changes to shared CMake and C++ entrypoint, but its merge commit is unknown. Do not assume that delivery was applied. Preserve existing 02B features; this update neither replaces nor moves them.

## New work

- `design-system/Tokens.qml`: 02B-compatible visual tokens, touch target and reduced-motion duration contract.
- `components/ActionPill.qml`: keyboard-accessible native QML action with focus indicator.
- `shell/LockSurface.qml`: responsive lock-screen presentation, local clock, optional battery data, explicit unavailable/auth pending states, intent-only actions. No PIN, credential handling, fake unlock or network operations. No content previews on this surface.
- `shell/ExperiencePreview.qml`: isolated developer preview, not a second compositor or production entrypoint.

Launch from a checkout with a Qt >= 6.5 QML runner and Qt Quick/Controls/Layouts installed: `qml experience/shell/ExperiencePreview.qml` (runner path/name depends on installation). On the lab screen, change light/dark appearance then reopen the lock preview. No system locking occurs. The clock stops when the preview is hidden or the preview window inactive. No real security or hardware controls are enabled.

## Integration / migration — approval required

1. Obtain current `dev/experience`, current Core/Platform integration head, and confirm whether 02B is merged. Review path ownership and current QML module setup.
2. Core supplies authoritative session, activity, authentication and presentation interfaces (see `SYSTEM_API_REQUEST.md`). Platform supplies device capabilities through Core. Experience consumes those interfaces only.
3. Agree on QML resource packaging/import strategy. Register new components with the existing shell in a coordinated integration change. Do not move `system/ui/Main.qml`, `Experience.qml`, CMake, main.cpp or frame_trace.h until build owners approve and test. Retain the original diagnostic/benchmark route.
4. Move 02B-owned UI to target modules incrementally only after compatible build passes. Keep prior dashboard/minimal, control, security, widgets, edge, inbox, application library, Secure Pulse and theme behaviors. No deletion in 001.
5. Validate native build and smoke tests, then hardware touch, screen layouts, privacy boundary, frame-time and power acceptance. No production lock screen until Core verifies it cannot be bypassed by dismissing UI.

Reserved target modules for later migration: `applications/`, `control-center/`, `widgets/`, `assets/`. No placeholder files or empty directories shipped. Existing ZIP workflow accepts only `spider-update.zip` on `main`; it is not safe for parallel branch integration. Do not rename this archive to trigger it. Use guarded preflight or coordinate a new installer with build owners.

## Guarded application

From the current Git checkout on `dev/experience`, extract only the supplied guard script to a temporary directory outside the checkout. Example (adjust archive path):

```sh
PATCH="$HOME/Downloads/spyder-experience-001.zip"
GUARD_DIR="$(mktemp -d)"
unzip -p "$PATCH" experience/tools/apply_update.py > "$GUARD_DIR/apply_update.py"
python3 "$GUARD_DIR/apply_update.py" "$PATCH" --repo .
# Only after PASS, with no concurrent writes to the target checkout:
python3 "$GUARD_DIR/apply_update.py" "$PATCH" --repo . --apply
```

The preflight checks the branch, ancestry of the archived base commit, payload SHA-256, relative path safety, tracked-path collisions and existing files. It writes nothing by default. This initial release permits additions only; the manifest is also installed as a new file. If another engineer has created any target path, stop and reconcile before reissuing the patch. Do not extract directly into a working tree. Hashes detect corruption and conflicting content, not publisher authenticity; obtain the archive from a trusted source. No Git push or commit is automated.

Validation: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experience/tests -v`. Eight host-side tests cover preflight/apply/rollback and a source-level lock boundary check. Native Qt compilation, actual interaction, hardware security, and device FPS are unverified. Run QML lint, visual preview at 320×460 and 360×740, light/dark, keyboard focus, background/resume, then integration and device acceptance before release.
