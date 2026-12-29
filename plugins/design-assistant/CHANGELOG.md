# Changelog

All notable changes to the design-assistant plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-29

### Added

- `optimize-images`: measures the light of a photo and corrects only what falls outside its margins (exposure, color cast, a subject in shadow, contrast, color, grain, sharpness), then exports the smallest AVIF, WebP, JPEG or PNG whose loss is not noticed, in several widths, with a crop around the point of interest and no metadata. Screenshots keep their text sharp, an image that was already lighter is kept as it was, and the original is never touched.

## [1.0.1] - 2026-12-27

### Added

- The README has a prompt to paste into your agent so it installs the plugin.

## [1.0.0] - 2026-12-27

### Added

- `prevent-design-slop`: before designing, a direction that comes from the subject, what to avoid and what real content is missing; on a finished image, video or page, what looks generic, with evidence, severity and a fix. It only warns.
- Manifests for Claude Code, Codex and Antigravity, and how to install the skill in Gemini CLI.
