# Native UI preview — experimental source only
Rust native Win32 preview renders original five-palette four-style anvil component. No engine or speaker access. The hosted compile gate runs only `--self-test` with no window, using no additional dependencies or package installs. The live `--smoke <new file.ppm>` mode is intended only for a later explicitly authorized visible own window; it refuses foreground loss and compares the captured whole client against its own GDI-rendered reference before any file write. No desktop-wide capture, no focus stealing, no other window actions. No application release.

Blood UI source and pinned dependency manifest are a parallel experimental implementation. They still need official tagged package locking, platform backend compilation and an actual renderer/window check. This CI intentionally does not claim Blood UI parity.

## Detached responsive Rust version (experimental)

`responsive_win.rs` is a separate native Win32 shell with the same pure five-theme/four-style CPU anvil renderer. It keeps its anvil compact (144×112 or 288×224), reflows the theme and action chips, and uses the selected theme's palette for the controls and panel. Keyboard 1–9, D/M/R/S and Escape are supported; smaller windows show a resize instruction. Sound is a preference indicator, never audio playback. Existing preview and Blood source remain unchanged.

Hosted `--self-test` exercises controls and layout. `--offscreen-suite <new-dir>` draws only into its own memory DIB; it never obtains a desktop/window DC, shows a window or captures another application. It checks each button fill sample and every unscaled anvil pixel against the CPU renderer before exporting selected synthetic frames. The PNG conversion uses those exact PPM bytes. No live pointer, DPI, visible window, engine, audio, device, installation or release claim is made.

## Polished Rust layout experiment

The detachable visual refinement uses the Blood preview's restrained header gradient, deep neutral panels, accent borders, warm offline badge and measured Segoe UI hierarchy while keeping the anvil compact and the controls reflowable. Selected and keyboard-focused chips have separate visual markers; Tab / Shift+Tab cycles focus and Enter / Space activates it. Existing direct hotkeys continue to work. The pure test suite checks palette contrast (normal text at least 4.5:1) and focus semantics. Offscreen frames additionally verify the native gradient endpoints, measured label containment and focus/selection pixels in the own memory DIB. Actual visible-window input and DPI remain outside proof.

## Detached synthetic event reducer

Rust `events.rs` models owner-generation lifecycle, receipt/exit/drain/join barriers, stop/cancel/failure and pause-by-budget; it also models an optional silent three-slot cue queue (two start notices and one verified success finish). It has no I/O or engine/audio/UI integration. `events_fixture.jsonl` includes the producer-shaped full progress/finished examples from engine.py and negative variants, compared to Blood's isolated adapter at 093644a83c0c27baf77073f01f7b8c5de116a538. The fixture-only Python decoder rejects malformed/duplicate/type-invalid data and generates Rust test values; it is not a shipped JSON parser. The compiled native Rust tests run without a window, engine, process control, audio or device. Existing preview remains engine disconnected.

## Typed synthetic preview integration

A detached demo owner now feeds typed events into the same reducer: Start demo begins two synthetic units, P pauses/resumes, Stop demo cancels, and the fixed 40-tick demonstration finishes through receipt/exit/drain/join barriers. The displayed status and animation derive from reducer phase independently of motion/reduced-motion preferences. The sound preference only controls silent tokens; no audio is emitted. All controls retain their prior layout and focus semantics, including visible offline badge; no live process, engine, device or production JSON decoder exists here. `--event-suite` draws six actual synthetic phase snapshots in own memory DIBs, checks distinct rendered status regions, native text fit, exact anvil and focus/selection samples, and also checks six compact frames. Failure is a typed synthetic test path, not a real build failure.
