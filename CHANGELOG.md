# Changelog

Per-release details: `docs/releases/<version>.md`.

## 0.11.1 — 2026-12-26
- Fixed: after switching the language, Settings could cut off the chosen value (for example "Folosește setarea Windows").
- Settings → Recording no longer says that MP4 needs FFmpeg; it is needed only for sound (since 0.7.5).

## 0.11.0 — 2026-12-26
- New look: Capture Hub in two groups with clearer tiles and larger recent captures; history as a gallery without the blue tint over the selected picture; toolbars of the editors on rounded panels; redesigned first-run pages.
- Theme: arrows on drop-downs and number fields, check marks, styled multi-line fields, visible keyboard focus, better contrast for secondary text. On Windows 11 the title bar takes the colour of the page; with Qt 6.8+ it also follows a forced light/dark theme.
- Editor: fits smaller screens (minimum width in Romanian 1764 → 1038 px on the test machine); long hints are shortened, option buttons keep only their icon when space is short.
- Fixed: "Copy & close" was shown as "Copy _close".
- Performance: history with 100 captures reopens in 10 ms instead of 60 ms (thumbnail cache).
- Tests: `ModernLookTests` (6).

## 0.10.0 — 2026-12-26
- Performance: captures reach the clipboard before the file is written, and the PNG is encoded once for both, on all processor cores (copy + save of a 5760×1080 desktop: 588 → 126 ms; 1920×1080: 86 → 37 ms on the test machine).
- Performance: smoother selector (the darkened background is prepared once), Settings opens about 5× faster (pages are built when needed), recording effects draw into the frame instead of copying it twice (4.2 → 0.1 ms per 1080p frame).
- Fixed: recording through FFmpeg 9.1 or newer failed at once ("Option thread_queue_size cannot be applied to input"). FFmpeg is used for MP4 with sound; found by the Windows CI.
- Updating needs `Install.bat` after `git pull`: the app runs from its own private copy. The instructions in `TESTING.md` said otherwise and are corrected.
- Tests: new `tests/test_png.py` (lossless round trips, checksums, one encoding for clipboard and file, clipboard first).

## 0.9.9 — 2026-11-05
- Editor: step numbers can be changed. Double-click a step badge (or right-click → "Change number…") and type a number; the next steps continue from it, so the first step sets where the numbering starts. Right-click also offers "Automatic number" and "Renumber all: 1, 2, 3…". A duplicated step counts on instead of repeating a fixed number. Up to 999.
- Tests (Linux, offscreen Qt): 394 passed, 9 skipped (Windows-only). New: hand-set numbers in `EditorDocument` (+ 3-digit render) and `test_step_numbers_can_be_changed` (double-click, start number, undo, duplicate, menu, renumber).

## 0.9.8 — 2026-11-05
- Procedure: new export "One image (.png)" puts every step image into one picture, top to bottom, each with a "Step N: title" line above it.
- Procedure: copy the image of any step to the clipboard (copy button under the preview, right-click on the step in the list, or Ctrl+C in the list).
- Tests (Linux, offscreen Qt): 391 passed, 9 skipped (Windows-only). New: `SingleImageExportTests` (4); the procedure UI test also exports PNG and copies with the button and Ctrl+C.

## 0.9.7 — 2026-10-30
- Editor: "Copy & close" also saves the edited image to the captures folder (same name pattern, appears in history); new setting `editor.copy_close_saves` (on by default; Settings → "Save on Copy & close").
- Tests (Linux, offscreen Qt): 387 passed, 9 skipped (Windows-only). New: copy & close saves; setting off saves nothing.

## 0.9.6 — 2026-10-27
- Scrolling capture: the block of a floating box at the end of the picture now comes from the last frame, so no faint "shadow" of another section remains around it.
- Tests (Linux, offscreen Qt): 386 passed, 9 skipped (Windows-only). New test fails on 0.9.5.

## 0.9.5 — 2026-10-27
- Scrolling capture: a floating box over the page (chat input) is detected and kept once at the end instead of being pasted at every step; a blinking caret no longer makes every step wait for the view to settle.
- Tests (Linux, offscreen Qt): 385 passed, 9 skipped (Windows-only). New: `FloatingBoxScrollingTests` (+ caret tests); 7 fail on 0.9.4. Reproduced in simulation only, not yet on the real VS Code panel.

## 0.9.4 — 2026-10-27
- Scrolling capture: no repeated rows in Explorer-like lists (hover highlight under the mouse, partial last scroll); manual mode no longer skips those frames. Reported on the laptop with an Explorer folder.
- Tests (Linux, offscreen Qt): 381 passed, 9 skipped (Windows-only). New: `FileListScrollingTests` (2 tests, 14 cases; they fail on 0.9.3).

## 0.9.3 — 2026-10-27
- Selector: with several areas (Ctrl), a switch on the action bar (and key M) chooses "one by one" or "one image" for the clipboard right before Enter; remembered in `capture.multi_clipboard`, disabled when locked by policy.
- Tests (Linux, offscreen Qt): 379 passed, 9 skipped (Windows-only). New: 3 tests in `MultiCaptureUiTests`.

## 0.9.2 — 2026-10-27
- Scrolling capture: OK button on the progress pill finishes the capture (automatic and manual mode), same as Esc but without the pause question. The pill never activates or takes focus (`WS_EX_NOACTIVATE`), stays outside the area and is excluded from capture. Resting the mouse on it pauses automatic scrolling. Esc keeps working.
- Tests (Linux, offscreen Qt): 376 passed, 9 skipped (Windows-only). New: `OkButtonTests` (5, headless) and 3 UI tests in `ScrollingUiTests`. Windows behaviour (focus, capture exclusion) to be checked with the checklist in `docs/releases/0.9.2.md`.
