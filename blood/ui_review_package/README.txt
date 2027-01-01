BUILDFORGE — BLOOD OFFLINE GUI REVIEW DEMO
Experimental Windows x64 — unsigned, not a release or installer

Extract this ZIP into a new folder. BuildForge-Blood-Preview.exe opens the
standalone anvil and theme preview. It is not the normal BuildForge app:
no build engine, existing projects, NDK, updater, installation, audio output
or network service is connected. The screen should say ENGINE DISCONNECTED.

Controls:
- Theme chips: Obsidian, Biolum, UV, Solar, Emerald.
- Glyph chips: ASCII, Dots, Glitch, Solid.
- Preview motion starts/stops the visual sample only; Animate anvil toggles it.
- Reduced motion makes the pose static. Sound preference is a visual toggle only.
- Escape requests exit; the native interactive window has not yet been human-tested.

BuildForge-Blood-Offscreen-Selftest.exe is a separate qualification tool.
Run it only with a new empty working folder: it writes anvil-idle.png and
anvil-strike.png there. It renders only its own offscreen UI, never captures
other application windows. Exit 0 is success; exit 2 means offscreen host
unavailable. Hosted Windows x64 qualification is not a clean-machine test.

The executables are deliberately unsigned. The SHA-256 manifest verifies
file identity, not publisher identity. No installer, updater, developer
toolchain, third-party DLL, sound recording or user data is included.
Windows graphics and OS runtime libraries are required, plus an already
installed Microsoft Visual C++ v14 Redistributable (x64), at least as recent
as the MSVC build tools used. This demo does not include or install it.
Official prerequisite: https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist
Blood 0.0.30 intentionally links this dynamic runtime; no static CRT workaround.

Licenses: LICENSE contains the unmodified BuildForge license;
notices/Blood/LICENSE, THIRD-PARTY-NOTICES.md and UNICODE-LICENSE.txt retain
the exact Blood 0.0.30 upstream notices. See PROVENANCE.json for source
identity and package limitations. No production release is being claimed.
