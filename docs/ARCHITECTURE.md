# ScreenPilot Architecture

Status: M1 (desktop shell) — October 2026.

## Goals that drive the design

1. **Lightweight and enterprise-safe** — minimal third-party code, no telemetry,
   no network access by default, portable mode.
2. **Headless core, optional UI** — every capability is usable without Qt, so
   automation clients (Autopilot) and the CLI share the exact same engines.
3. **Loose coupling** — engines talk through an event bus and a service
   registry, never through each other's internals.
4. **Localization from day one** — no user-facing string in code.

## Layers

```
┌────────────────────────────────────────────────────────────┐
│  Clients:  Desktop UI (Qt)  ·  CLI  ·  Autopilot           │
├────────────────────────────────────────────────────────────┤
│  Facade:   screenpilot.app.create_app() -> ScreenPilotApp  │
│            (composition root + ServiceRegistry)            │
├──────────────┬──────────────┬──────────────┬───────────────┤
│ Capture      │ Workflow     │ Hotkeys      │ Settings·i18n │
│ Engine       │ Engine       │ Manager      │               │
│ (+Recording, │ (actions,    │              │               │
│  OCR, Editor,│  exports)    │              │               │
│  Docs - next)│              │              │               │
├──────────────┴──────────────┴──────────────┴───────────────┤
│  Core: EventBus · ServiceRegistry · errors · paths · logs  │
├────────────────────────────────────────────────────────────┤
│  Platform: Win32 via ctypes (GDI, RegisterHotKey,          │
│            clipboard, shell) — behind small Protocols      │
└────────────────────────────────────────────────────────────┘
```

## Packages

| Package | Responsibility | Status |
|---|---|---|
| `core` | events, service registry, errors, paths, logging, backup/restore (`core.backup`, headless; `app.backup` for the running app) | done |
| `i18n` | JSON catalogs, live language switching, fallback | done |
| `settings` | defaults, validation, atomic save, migrations | done |
| `capture` | geometry, image model, backends, `CaptureService` | done (static) |
| `hotkeys` | parsing, bindings, conflicts, diagnostics, profiles | done |
| `workflow` | chained post-capture actions | done (core actions) |
| `platform` | clipboard (DIB + PNG), Explorer reveal, focus, Esc key latch | done (Windows) |
| `ui` | Qt tray, region selector, countdown, settings, hotkeys, history, wizard | done |
| `history` | recent captures + thumbnails | done |
| `samples` | synthetic demo desktop for demos, tutorials, tests | done |
| `editor` | annotation document model, steps, watermark + Qt canvas | done (v1) |
| `ocr` | `OcrEngine` protocol; Windows.Media.Ocr, Tesseract; sensitive data | done (v1) |
| `docs` | procedure sessions; DOCX/HTML/MD/one-PNG export (PDF via Qt) | done (v1) |
| `recording` | frame source → effects (ink, cursor, clicks, zoom) → sink (ffmpeg MP4 / Pillow GIF), `RecordingService`; `ink` = live annotations (`InkLayer`, `InkRenderer`) | done (v1 + live annotations) |
| `instance` | single running instance: authenticated local channel (named pipe / Unix socket, stdlib `multiprocessing.connection`), commands forwarded by `gui`, `action <id>`, DevPilot | done |
| `videoedit` | video projects (trim + timed annotations, JSON), frame readers (FFmpeg seek / Pillow GIF), export (one FFmpeg pass / Pillow GIF), `VideoEditService` = `app.video` | done (v1) |
| `ai` | extension points: detectors, annotators, summarizers | M6 |

## Key decisions

| # | Decision | Why |
|---|---|---|
| ADR-1 | Python 3.10+, `src/` layout | Matches the Python Autopilot; 3.10 still common on corporate images |
| ADR-2 | Win32 through `ctypes` instead of `pywin32`/`mss` | No compiled third-party packages for core features; smaller attack surface and install |
| ADR-3 | GDI `BitBlt` + `CAPTUREBLT` for still captures | Works everywhere, captures layered windows; DXGI/WGC reserved for recording |
| ADR-4 | Per-monitor DPI awareness v2 | Pixel-exact captures on mixed-DPI multi-monitor setups |
| ADR-5 | `RegisterHotKey` instead of keyboard hooks | Low privilege, not flagged by EDR, clean conflict signal |
| ADR-6 | Pixels kept as raw BGRA; Pillow only on save/edit | Fast capture path, low memory |
| ADR-7 | Workflow steps are JSON specs | Users, presets and Autopilot can chain actions without code |
| ADR-8 | PySide6 (LGPL) for the UI, optional extra | Mature, official Qt binding; LGPL is enterprise-friendly when dynamically linked |
| ADR-9 | Flat JSON locale files | Diff-friendly, translators need no tooling, new language = new file |
| ADR-10 | Recording: ScreenPilot grabs frames, ffmpeg only encodes (stdin pipe) | Effects identical for MP4 and GIF; ffmpeg stays an optional, replaceable external process (no linking, IT chooses the build) |
| ADR-11 | Constant frame rate by repeating frames; pause = new segment | Audio/video stay in sync with wall-clock time; segments join without re-encoding |
| ADR-12 | GIF streamed to disk as changed-area patches (Pillow encodes each patch; ScreenPilot writes the GIF container) | Full resolution with no memory cap; screen content (≤256 colours per patch) is lossless; cancelled recordings leave only a `.part` file that is removed |
| ADR-13 | Frame detection has a time budget (25 ms) and visits side combinations nearest-first | Grids (Excel, Sheets) made the exhaustive search take seconds per mouse move and froze the selector |
| ADR-14 | Esc outside our windows = polling one key (`GetAsyncKeyState`) only while a flow runs | Same no-hook rule as hotkeys; works when another app keeps the keyboard focus |
| ADR-15 | "FFmpeg not found" is never cached; discovery also checks winget/Chocolatey/Scoop folders and the registry `Path` | An FFmpeg installed while the app runs (stale process `PATH`) is used at the next recording without a restart |
| ADR-16 | Captures are drawn at most 1 image px per *physical* screen px (`capture.geometry.fit_view`, `ui.qt_helpers.fit_target` / `sharp_thumbnail`) | Capping at 1 *logical* px upscaled every capture by 125–150 % on scaled screens, which made text look soft in the editor, Number steps, OCR and previews |
| ADR-25 | Style-sheet glyphs (arrows, check marks) are small SVG files in `ui/assets`, installed as package data; the title bar colour uses `DwmSetWindowAttribute` through ctypes and fails silently before Windows 11. Thumbnails go through `qt_helpers.rounded_thumbnail()` (cached by path, modification time, size and theme) | Qt style sheets cannot draw glyphs, and without them drop-downs and check boxes had no visible sign. No new dependency |
| ADR-24 | Screenshots are encoded by `capture/png.py` (standard library): strips deflated in parallel and joined into one zlib stream, filter chosen per strip; `CapturedImage.png_bytes()` caches the result for the clipboard and the file. `copy_image` runs before a `save` directly in front of it | Saving and copying encoded the same picture twice on one core, and the clipboard waited for the disk (OneDrive, antivirus). Same lossless format, no new dependency |
| ADR-21 | MP4 without sound is written by Windows' own H.264 encoder (Media Foundation Sink Writer through ctypes COM calls, `recording/mediafoundation.py`); FFmpeg only for sound or when chosen. `recording.engine` = auto / windows / ffmpeg; after FFmpeg fails during a recording, `ffmpeg_unreliable` sends later ones to the Windows encoder | Security software on managed PCs blocks or kills `ffmpeg.exe`; an in-process encoder has no child process to block, needs no install and uses the GPU encoder when present. No new dependency (Windows built-in); FFmpeg stays external for sound, GIF conversion and the video editor |
| ADR-23 | Backup = one zip per run (settings, hotkeys, history index + thumbnails, procedures in progress) in a user-chosen folder, never the captures; restore is planned first (preview), makes a safety copy, merges history/procedures and replaces settings while keeping machine-local keys (`general.start_with_windows`, `general.first_run_completed`, `backup.*`) and adapting paths from the old user profile | Same model as DevPilot and AutoTemplates; captures are already user files and can be large; stdlib `zipfile` only, no network, no new dependency |
| ADR-22 | Multi-capture keeps one `RegionList` per selector session, shared by all monitor overlays; several images go to the clipboard one by one (400 ms apart) by default, or stacked into one image | The Windows clipboard holds one image per entry; copying them in turn lets clipboard history (Win+V) keep every capture without any new dependency or clipboard hook |
| ADR-20 | One instance per user; later starts forward their request (`action <id>`) over a named pipe authenticated with a per-user random key, then exit. DevPilot's `DEVPILOT_SUPPRESS` hides the tray (notifications fall back to an own card) and stops the autostart re-sync | A second start used to show an "already running" box (after saving settings), and DevPilot's hub could only run headless CLI captures; now every hub option runs inside the app (preview, history, editor). No network, no new dependency |
| ADR-19 | Video editing exports in one FFmpeg pass: input seeking + re-encode for a frame-exact cut, each annotation a small PNG input with `overlay … enable='between(t,a,b)'` (BT.709 conversion), blur = `crop`+`boxblur` overlay; GIFs are edited with Pillow | No second tool and no frame-by-frame Python loop for MP4 (about real time or faster with a hardware encoder); a stream-copy cut would snap to keyframes (every ~2 s in our recordings); GIF editing works without FFmpeg; the source file is never modified (`<name>_edited`, `.part` + rename) |
| ADR-18 | Live annotations are burned in by the recorder (`recording.ink`); the Qt overlay is only an input/preview surface excluded from capture | Headless: Autopilot can add steps with `recorder.ink.add_step(...)`; same Pillow renderer as the editor; per-item cached BGRA patches keep the per-frame cost tied to the annotation size (≈0.3 ms per step at 1080p), zero without ink. Without `WDA_EXCLUDEFROMCAPTURE` the overlay itself is recorded and `burn_in` is switched off |
| ADR-17 | MP4: explicit RGB→YUV conversion with BT.709, accurate rounding and colour tags (`SCREEN_COLOR_FILTER`, `COLOR_TAGS`) in one `-filter_complex` with the audio mix | ffmpeg's implicit conversion uses BT.601 untagged, so players shift colours and coloured text bleeds more |

## Events (public)

| Event | Payload |
|---|---|
| `capture.completed` | `result: CaptureResult` |
| `capture.failed` | `mode`, `error` |
| `capture.countdown` | `seconds` |
| `capture.cancelled` | `mode` (optional; `scrolling` when the user discards a scrolling capture) |
| `editor.open_requested` | `result`, `path` |
| `workflow.finished` | `results`, `path` |
| `recording.state` | `state`, `elapsed` |
| `recording.finished` | `result: RecordingResult` |
| `recording.failed` | `error` |
| `video.exported` | `path`, `source`, `duration` |
| `recording.saved` | `path`, `format`, `duration` |

## Autopilot integration

```python
from screenpilot.app import create_app
from screenpilot.capture import Rect

app = create_app()
result = app.capture.capture_region(Rect(100, 100, 800, 600))
steps, ctx = app.run_after_capture(result, [{"id": "save"}])
app.bus.subscribe("capture.completed", lambda e: ...)

recorder = app.recording.start(Rect(0, 0, 1280, 720))  # MP4 or GIF per settings
...
result = recorder.stop(wait=True)                      # RecordingResult(path, duration, ...)
```

Only `screenpilot.app`, the engine services and the event names above are
considered stable API.

## Threading

Captures are synchronous and fast (tens of ms); the UI runs them on a worker
thread. Event handlers run on the publisher's thread — UI subscribers marshal
to the GUI thread themselves. The hotkey listener owns its own Win32 message
thread.

The scrolling capture worker can block on a question (Esc → continue / stop /
discard): it emits a Qt signal with a `threading.Event`, the GUI thread shows
the dialog and sets the answer.

The progress pill (`ui.preview.ScrollIndicator`) has an OK button that
finishes the capture and keeps it, in automatic and manual mode alike. The
pill never activates or takes focus (`WindowDoesNotAcceptFocus` +
`WA_ShowWithoutActivating`, plus `WS_EX_NOACTIVATE` via
`platform.win32_window.set_no_activate`), so the captured app keeps the
keyboard; it sits outside the region and is excluded from capture
(`SetWindowDisplayAffinity`). The worker reads two `threading.Event`s through
`capture_scrolling(finish=, hold=)`: `finish` (OK pressed) and `hold` (mouse
on the pill: automatic scrolling waits so the scroller does not pull the
cursor away from the button). Esc keeps working as before.

UI flows (selector, countdowns, recording, interval capture) poll Esc every
60 ms with a `KeyLatch` (one event per press) while one of them is active; the
timer stops by itself afterwards. The selector overlay takes focus with
`AttachThreadInput` + `SetForegroundWindow`, because Windows may refuse a
plain activation for a window shown from a hotkey while Excel or a browser is
in front. Window ghosting is disabled for the process.

Multi-capture: Ctrl held when the mouse is released adds the selection to the
selector's `RegionList` (`capture.selection`) instead of keeping it for
adjustment; the overlays paint the collected regions and `RegionSelector.finished`
reports `(list[Rect], action)`. `AppController.capture_many` cuts every region
from the same frozen desktop, runs the after-capture actions without
`copy_image` for each, then copies them (`copy_many`) or opens the editor with
the first capture as background and the others attached below
(`EditorWindow.attach_below`). With several regions the action bar also shows
a clipboard switch (one by one / one image, key M); `RegionSelector` holds the
choice and emits `clip_mode_changed`, and the controller saves it to
`capture.multi_clipboard` (unless locked by policy), which `copy_many` reads.

## Testing

* Pure-Python tests run anywhere with `FakeBackend` (deterministic pixels).
* `tests/test_win32_integration.py` runs against real Windows in CI.
* Locale parity (keys and placeholders) is enforced by tests.
