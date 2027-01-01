# Native UI preview — experimental source only
Rust native Win32 preview renders original five-palette four-style anvil component. No engine or speaker access. The hosted compile gate runs only `--self-test` with no window, using no additional dependencies or package installs. The live `--smoke <new file.ppm>` mode is intended only for a later explicitly authorized visible own window; it refuses foreground loss and compares the captured whole client against its own GDI-rendered reference before any file write. No desktop-wide capture, no focus stealing, no other window actions. No application release.

Blood UI source and pinned dependency manifest are a parallel experimental implementation. They still need official tagged package locking, platform backend compilation and an actual renderer/window check. This CI intentionally does not claim Blood UI parity.

## Detached responsive Rust version (experimental)

`responsive_win.rs` is a separate native Win32 shell with the same pure five-theme/four-style CPU anvil renderer. It keeps its anvil compact (144×112 or 288×224), reflows the theme and action chips, and uses the selected theme's palette for the controls and panel. Keyboard 1–9, D/M/R/S and Escape are supported; smaller windows show a resize instruction. Sound is a preference indicator, never audio playback. Existing preview and Blood source remain unchanged.

Hosted `--self-test` exercises controls and layout. `--offscreen-suite <new-dir>` draws only into its own memory DIB; it never obtains a desktop/window DC, shows a window or captures another application. It checks each button fill sample and every unscaled anvil pixel against the CPU renderer before exporting selected synthetic frames. The PNG conversion uses those exact PPM bytes. No live pointer, DPI, visible window, engine, audio, device, installation or release claim is made.
