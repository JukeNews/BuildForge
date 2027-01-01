# BuildForge Blood page-policy component 0.1.0 — source-only candidate

Original scalar oracle baseline: JukeNews/BuildForge @ae2a7e51f6037f0b6828c445525e15e1fa8019b4.

Add-only experimental overlay refreshed against JukeNews/BuildForge @94906ce2d6639bac629d93a1c6a1b10e1ea504c9. The original implementation used as scalar reference remains byte-identical.
Actual repository license: LicenseRef-MITNC-1.0; exact notice included. This is not the unmodified MIT license. No game assets, donor code, signing material, credentials, third-party compiler or linked binary are included.

## Narrow scope
Pure PT_LOAD page compatibility for C/C++ Android build verification. The existing Python parser, architecture/header/table bounds, non-PT_LOAD handling, segment aggregation, cache, linker, filesystem and UI remain authoritative.

## Compiler candidate
This isolated branch qualifies official Blood 0.0.28 against the unchanged component and reference fixtures. It does not change the repository's normal application, compiler dependencies, or releases. Linux x86-64 and native Windows x64 must each pass on the exact tested commit; neither can certify Android or native Windows ARM64. The version lock and CI contain the official archives and compiler identities.

## Reproduce
From this directory, on a supported compiler host:

    blood check
    blood --frozen check
    blood --frozen test --engine vm

Optional native build on a Clang 16+ host:

    blood --frozen build --emit cdylib -o component.so --emit-header component.h

Use the generated platform header as API authority.

int32_t buildforge_pt_load_mask_v1(uint64_t extent,start,vaddr,filesz,memsz,alignment) : -1 malformed; 0 valid/no 4K/16K compatibility; 1 4K alone; 3 both. Do not interpret zero as successful without trap check. Python still intersects every validated load and rejects no-load files.

Require each calling thread to register via blood_thread_enter() (return 0 is success) and leave via blood_thread_leave(). Use fixed-width integer argument and return types. Reject non-integer, negative and >uint64 inputs in dynamic-language host adapters before crossing the ABI boundary. Inspect blood_last_trap_code() after every invocation; refused calls can return a zero sentinel even when 0 is a valid ordinary result. Do not silently fall back after a native trap.

## Evidence
The [0.0.24 Windows baseline](https://github.com/JukeNews/BuildForge/actions/runs/52789075994) passed 16 VM suites and 636 page-policy vectors (3,180 calls) on the main thread plus four registered workers. That is not proof for 0.0.28. [Latest branch checks](https://github.com/JukeNews/BuildForge/actions?query=branch%3Aexperiment%2Fblood-0.0.28-source) report 0.0.28 by commit. Linux produces a source-only ZIP; Windows produces a JSON receipt, never the compiler or a linked binary. A passing port-component test is not application integration, performance, clean-install, or release qualification.

## Optional whole-file audit
Pass `--native --elf-audit` to either CI driver from the full experimental checkout. It creates 264 synthetic x86-64/AArch64 ELF files, compares the actual BuildForge Python parser with aggregated results from the freshly built Blood library, and reports scalar-only per-call medians. This is a developer diagnostic, not a faster runtime or an install requirement. The normal build path still uses the Python parser; no binaries are bundled.


## Separate official 0.0.30 Windows x64 canaries

The 0.0.28 lock remains a historical reproducibility input; these later checks use an explicitly authenticated local 0.0.30 compiler and matching standard store (`#29ac5249` / `#0a10e4f8`).

- Page-policy component: [run 53090944246](https://github.com/JukeNews/BuildForge/actions/runs/53090944246), exact commit `02d5e06e1cc30fab088d37b38d76dc448343e3f3`. All 16 tests passed in each of VM/dev, native/dev and native/release; 636 synthetic page-policy cases on each of five registered native threads (3,180 DLL calls), plus 264 synthetic ELF parser cases.
- Separate offscreen UI probe: [run 53096506708](https://github.com/JukeNews/BuildForge/actions/runs/53096506708), exact commit `13e16b745c1a50ae5651450ee31b7b2d0cc25adf`. One native host-effects test and actual two-frame offscreen readback passed; VM refused host effects as intended. No claim of desktop-window, application UI, engine, audio, physical GPU, or end-user installation qualification.

- Canonical anvil renderer probe: [run 53098882602](https://github.com/JukeNews/BuildForge/actions/runs/53098882602), exact commit `c536c0e4639b9faafcd8fef4397804a16e300f11`. Native offscreen readback passed four sampled renderer states (idle Obsidian/solid, running Obsidian/solid, running Solar/dots, and running Solar/dots with reduced motion). Three semantic controls (Run, theme/style, reduce motion) were activated; eight independent RGB sample points were checked per frame. One native control-state test passed and VM refused host effects as intended. This proves canonical offscreen renderer sampling, not a desktop window, continuous animation timing, application engine, audio, or physical GPU performance.

All three were isolated native Windows x64 experiments. They did not change the normal BuildForge parser or application dependencies and did not publish a compiler, app, installer or release. The 0.0.28 lock and earlier evidence remain unchanged.
