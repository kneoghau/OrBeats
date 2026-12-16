# Dual-platform packaging recipes

Scope: **Windows x64 and Linux x64**. These tools produce auditable artifacts;
publication is a separate explicit step. For the current **0.1.23** release
scope, evidence and manual testing gaps, see
[the release checklist](../../docs/public-release-checklist.md). Historical
candidate versions below remain recipe/evidence references, not the release's
current asset identity. Plugin update checks are explicit; desktop upgrades are
manual. There is no automatic publisher in these packaging tools.

| Target | Initial installer | Proposed supported baseline | Still needs proof |
|---|---|---|---|
| `windows-x64` | NSIS `.exe`, current user | Windows 10/11 x64 with Microsoft WebView2 | Native interactive install, upgrade/uninstall, WebView2 first-run and GUI-close validation |
| `linux-x64` | **AppImage primary**, optional `.deb` | Ubuntu 22.04+ / compatible Linux with GLIBC >=2.35 and normal graphics/font runtime | Broader clean-machine/distro/driver and upgrade validation |

See [AppImage assembly and local evidence](APPIMAGE.md). The 0.1.23 AppImage
passes isolated launch/close, offline conversion and default FUSE checks. It is
published as a pre-release; legal/source closure and baseline approval remain
explicitly incomplete.

The 0.1.23 Linux image is built against Ubuntu 22.04. Its 461 ELF files meet
GLIBC <= 2.35, and the actual image passed isolated startup/close/backend-drain
and default FUSE launch/cleanup checks. Older Arch 0.1.5 needed GLIBC 2.44 and
was superseded. An ABI audit and private-display test are not universal Linux
compatibility or baseline/legal approval. ARM and macOS are not claimed targets.

Windows' embedded WebView2 **bootstrapper needs an internet connection** if the
runtime is absent. It does not make the installer fully offline. Review Microsoft
runtime distribution terms before shipping it. Neither platform requires a user
Python installation; the target-native frozen helper/media must be bundled.

## Target media profiles

`desktop/backend/media_profiles.py` enumerates exact base/full payloads for each
OS. The public candidate stager requires the full codec profile. Linux recipes
are available; private native Windows source/media/frozen/NSIS builds passed in
[Actions run 49867011070](https://github.com/kneoghau/OrBeats/actions/runs/49867011070).
The installer is unsigned; native interactive installation remains untested.

- Linux tools: `media/bin/ffmpeg`, `ffprobe`; `media/lib/libogg.so.0`,
  `libvorbis.so.0`, `libvorbisenc.so.2`.
- Windows tools: `media/bin/ffmpeg.exe`, `ffprobe.exe`;
  `media/lib/libogg-0.dll`, `libvorbis-0.dll`, `libvorbisenc-2.dll`.
- Exact legal/source recipe inventories and hashes are required, not just binaries.
- Windows PE validation checks x64/PE32+ and EXE-vs-DLL kind. Host freezing and
  execution reject the other platform's profile. Linux fixtures retain the
  established ELF check; actual helper staging also requires x86_64.
- Windows DLL loading is limited to the app's DLL directory and System32, never
  CWD/PATH. Native Windows frozen synthetic import exercised this loader; broader
real-map and installer lifecycle tests remain required.

## Stage a candidate (does not build or install it)

From repository root, using a **fresh** project-local output:

```sh
.venv/bin/python desktop/packaging/stage_candidate.py \
  --target linux-x64 \
  --backend temp/TARGET-FROZEN/dist/orbeats-backend \
  --output temp/linux-installer-candidate
```

For Windows use target `windows-x64` and a Windows-produced frozen folder.
The staging format can be checked cross-platform; native execution cannot.
The stager refuses mixed/incomplete media, wrong helper type, escaping links,
private console profiles/game inputs and oversized payloads. It copies/readback-
checks the frozen tree and emits `candidate-manifest.json` and
`tauri-candidate.json`. Relative internal file aliases are flattened.

On the appropriate clean build target, a reviewed/pinned Tauri CLI can consume:

```sh
cargo tauri build --config /absolute/path/to/tauri-candidate.json
```

Run from `desktop/src-tauri`. Both profiles parse against the actual locked Tauri
configuration types. No successful installer build is implied by that parser
check. The base Tauri config deliberately keeps bundling disabled.

## Release gates

1. Target-native, pinned build inputs and complete dependency/source notices.
2. Compatible OS ABI for native shell, Python and every included shared library.
3. Offline fixture conversion and Vorbis round-trip without host tools/codecs.
4. Native window readiness, error handling and graceful close on both targets.
5. Install/upgrade/uninstall tests preserving settings, paused queue/history and
   local recovery archives; never auto-start pending console uploads.
6. Real PS4 safety regression and supported-map limitations in user documentation.
7. Windows signing/SmartScreen policy and artifact checksums/provenance.
8. **Separate user approval** before commit/push, CI mutation, tagging or publishing.

Current validation includes the actual 0.1.23 AppImage launch/close, offline
conversion and FUSE smoke, plus native Windows build/source checks. No native
Windows interactive installation or broad clean-distro matrix is claimed.
