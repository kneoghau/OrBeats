# OrBeats 0.1.23 — release scope and evidence

**Release targets:** Windows x64 NSIS installer, Linux x64 AppImage, `orbeats.prx`
**0.8079**, and optional `orbeats_extras.prx` **0.0015**. Web interface **0.7.42**;
pipeline **0.5404**. No macOS, ARM, other game region/patch, or arbitrary managed
mod support is claimed.

This is a public **pre-release**. Build/test evidence is not a claim of universal
hardware support, independent security certification, or legal approval. The
Windows installer is unsigned, and remaining validation/source-closure gaps are
listed explicitly.

## Included changes

- Map processing can sequentially run distinct mapped repairs, re-scan after
  each verified change, and stop safely when an error is unchanged, has no
  repair, or exceeds the retry bound. The original ZIP/download remains intact.
- Discover search results are always visible; the known-incompatibility filter
  and known-blocker result content are removed.
- Existing additive import, validation, ownership, and recovery protections are
  retained.

## Build and validation evidence

- Runtime binary source commit: `2976b4b43d158f3a42d691ff3dcaab3c3daa2b91`.
- Windows x64 NSIS build: [Actions run 49867011070](https://github.com/kneoghau/OrBeats/actions/runs/49867011070), successful on the exact runtime source commit. The workflow report does not approve the installer and does not claim native interactive installation, upgrade, uninstall, WebView2 first-run, or GUI-close testing. A local Wine installation attempt timed out.
- Linux x64 AppImage: **177,633,784 bytes**, SHA-256 `e6e5218ed54710b69e69d906ba402dde72ad142f48b9bc5c1e8937d18c89ff16`. The 461-ELF payload passed the GLIBC <= 2.35 audit. The final image passed isolated Ubuntu 22.04 startup/close/backend-drain checks and default FUSE launch/cleanup.
- Source-only CI: **1,319 passed, 119 skipped**. These checks do not substitute for the separately noted native Windows and console tests.
- No PS4 writes, fresh-console extraction, real-profile upgrade, or new gameplay testing were performed for packaging.

## Distribution material and limits

The release includes `SHA256SUMS`, `release-manifest.json`, and
`release-provenance.json`. The source/notices archive contains the curated
source-only application export, exact Rust registry crate archives, available
exact-version Python source distributions, pinned FFmpeg/Ogg/Vorbis source
archives, and bundled third-party notices. Build-environment inventories are
supersets, not a fabricated complete SBOM.

The Ubuntu 22.04 runtime-library sources are not mirrored as a complete source
archive. The pinned baseline identity and available package/build inventories
are included; distribution sources remain available from Ubuntu. The AppImage
assembly report explicitly records legal/source closure and baseline approval
as false. The archive is not an independent legal opinion.

The source-only export excludes game inputs, source songs, personal profiles,
console backups, private dumps, and local caches. It preserves GPL/upstream
attribution and keeps the original Git history out of the archive.

## Known testing limits

- The Windows installer is unsigned. Native interactive install/upgrade/
  uninstall, WebView2-first-run, and actual GUI close behavior still require a
  physical Windows test. The Wine attempt timed out and is not a successful test.
- Linux image launch/close and FUSE paths passed in an isolated Ubuntu 22.04
  environment. Broader distro/driver/audio coverage, upgrades, and a clean
  machine matrix remain untested.
- No new PS4 playback, fresh-console extraction, real-profile upgrade, or
  combined-feature gameplay parity is claimed. Preserve the supported hardware
  limits in [the map hardware test matrix](map-hardware-test-matrix.md).

Runtime assets were built from the source commit above; the release tag adds
documentation-only updates. Verify downloads against `SHA256SUMS`; do not infer
signing, legal closure, or manual platform approval from a successful build.
