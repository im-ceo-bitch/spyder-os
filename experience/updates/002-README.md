# Experience 002 — Block 01 / Overlay implementation candidate

Reference: supplied NativeUIComponents.zip, NavigationOverlayKit 0.2.0, source hashes below. Existing 02B and 001 are retained; this is an additive independent native QML preview, NOT a replacement for the production shell. The live Git branch and merge status of 02B/001 were not available. No common CMake, C++, runtime, backend, firmware or driver changes. No deletions. Previous 001 additions are bundled byte-for-byte to make this cumulative from the original supplied Git archive. Identical existing files are skipped; any differing target stops the whole preflight.

## Preview

Qt >= 6.5, Qt Quick, Qt Quick Controls, Qt Quick Layouts, Qt Quick Effects (`MultiEffect`). On a machine with the Qt SDK:

```
qml experience/shell/SystemExperiencePreview.qml
```

Use Control / Inbox / Security / Widgets / Applications / Spyder Edge, swipe inward from the left/right home edge, drag back on the exposed dismissal strip, tap outside, or Escape. Control uses demo-local state; it never touches real hardware. Widget visibility persists during this preview session. Home Dashboard / Minimal, light/dark and the existing LockSurface preview are retained. Recent is a visual route list, not a real task switcher. Ctrl+M toggles reduced motion, Ctrl+T reduced transparency, Ctrl+B disables blur for comparison. No real app, key, notification, identity, payment, radio or lock service is represented as active. The existing 02B production-style shell is not migrated yet, including its Secure Pulse. This release does not finish all of Block 01.

## Overlay language

From Motion.swift: 340/300 ms base durations; 150 ms reduced motion; 25/9 reference blur; 52 travel, 74% width / max 420 / reserved 76, 22 edge, 260 drag distance. The background, menu opacity, menu position/focus and independent controls use source-derived phase mappings. Native NumberAnimation uses a cubic Bezier approximation of the reference time response; no new frame clock. Native Qt layer MultiEffect provides actual blur in compatible preview renderers only; radius conversion uses provisional 25/32 and 9/16 normalization, not an iOS point/pixel equivalence. Core must calibrate blur kernel and timing. The drag preview uses Qt handler velocity projection (120 ms approximation), not UIKit predictedEndTranslation; edge dismissal and accessibility require device QA. Static tint fallback is explicit, not a verified blur. Layer allocations are limited to active overlays/transition; no per-frame CPU image copying or persistent timer is introduced. Qt runtime rendering and the S9 performance are not verified. Reduce Motion disables blur and positional travel; Reduce Transparency replaces blur with stronger tint. No fake security operations.

Reference source SHA-256:
- Motion.swift: 4983d0861570c76af5566c2d47365fe2f776b2502ec9f2f56f48ab56feff5814
- NavigationOverlay.swift: 12faebaf5ed8f6db71d48d9a553f6cafe9ebe9bdc5cdec4c9b5ff1c799008a10

## Guarded application

Filename for delivery compatibility: `spider-update.zip`; canonical release ID `spyder-experience-002` in `experience/updates/002.json`. Old auto-unpacker still targets main and has no adequate conflict enforcement; DO NOT feed this to it until integration owners adapt it. This patch requires the guarded procedure, on `dev/experience`, with exclusive checkout access:

```
PATCH="$HOME/Downloads/spider-update.zip"
GUARD_DIR="$(mktemp -d)"
unzip -p "$PATCH" experience/tools/apply_experience_002.py > "$GUARD_DIR/apply.py"
python3 "$GUARD_DIR/apply.py" "$PATCH" --repo .
# Only after PASS and with no concurrent changes:
python3 "$GUARD_DIR/apply.py" "$PATCH" --repo . --apply
```

If STOP, preserve checkout and provide report. No overwrite, no commit or push. A base commit must exist and be an ancestor. SHA-256 detects corruption and conflict, not publisher authenticity. The manifest excludes itself from hash records, and archive SHA-256 is recorded separately. 001's original manifest and files are retained without edits.

## Validation

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experience/tests -v` (Python, Git, Node). Test log included. Native Qt compilation / QML lint / rendering unavailable in current container (Qt5 shared libs only, no Qt6 QML runner). Tests cover actual extracted profile expressions in Node, static security boundaries and guarded application using temporary Git repositories. They do NOT establish functional QML or 60 FPS. Next integration: obtain actual branch head, review Core contract, run Qt lint, preview at 320x460 and 360x740, interaction/gesture arbitration and accessibility, then real S9 performance and integration. Do not change production build before agreement.
