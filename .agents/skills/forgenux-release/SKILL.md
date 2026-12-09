---
name: forgenux-release
description: >-
  Use this skill when cutting a new ForgeNux semantic version release (patch,
  minor, or major), updating version metadata and CHANGELOG.md, creating an
  annotated git tag, and pushing the release to GitHub over SSH.
---

# ForgeNux Release Procedure

Follow these steps to cut a clean, verified Semantic Versioning (`MAJOR.MINOR.PATCH`) release for **ForgeNux**.

## 1. Pre-flight Check

1. Check branch and working tree:
   ```bash
   git status -uall
   git branch --show-current
   ```
   Confirm you are on `main` with a clean working tree (or only intentional release-ready changes) and **zero** `data/*.json` files staged or untracked for commit.
2. Inspect commits since the latest release tag to determine the SemVer bump (`PATCH`, `MINOR`, or `MAJOR`):
   ```bash
   git describe --tags --abbrev=0
   git log "$(git describe --tags --abbrev=0)"..HEAD --oneline
   ```

## 2. Bump Version Consistently

Update the target version `X.Y.Z` across all versioned files together:

1. `forge/__init__.py`: update `__version__ = "X.Y.Z"`.
2. `pyproject.toml`: update `version = "X.Y.Z"`.
3. `CHANGELOG.md`: prepend a new dated section `## [X.Y.Z] - YYYY-MM-DD` (with `### Added`, `### Changed`, and/or `### Fixed` subsections as appropriate) above the previous release entry.

## 3. Verify Before Tagging

Run all three verification checks (never touch the real `data/` directory):

1. Full test suite (also validates version consistency and `75x35` viewport constraints via `tests/test_viewport.py`):
   ```bash
   pytest -v
   ```
2. CLI version output check (must print `ForgeNux vX.Y.Z`):
   ```bash
   ./play_forge --version
   ```
3. Isolated non-TTY entrypoint smoke test:
   ```bash
   tmp=$(mktemp -d) && printf 'q\n' | FORGENUX_DATA_DIR="$tmp" ./play_forge >/dev/null && rm -rf "$tmp"
   ```

## 4. Commit, Tag, and Push via SSH

1. Confirm only intended release files are modified (`git status -uall` and `git diff --stat`) and no `data/*.json` files are included.
2. Stage the release files (and any intended release changes) and commit:
   ```bash
   git add forge/__init__.py pyproject.toml CHANGELOG.md
   git commit -m "Release ForgeNux vX.Y.Z"
   ```
3. Create an annotated git tag:
   ```bash
   git tag -a "vX.Y.Z" -m "ForgeNux vX.Y.Z"
   ```
4. Verify `origin` uses SSH (`git@github.com:G3N0M3/ForgeNux.git`):
   ```bash
   git remote -v
   ```
   If `origin` uses HTTPS, switch it first:
   ```bash
   git remote set-url origin git@github.com:G3N0M3/ForgeNux.git
   ```
5. Push both the `main` branch and tags without hanging on interactive SSH prompts:
   ```bash
   GIT_SSH_COMMAND="ssh -o BatchMode=yes" git push origin main --tags
   ```

## 5. Post-push Verification

Confirm the push succeeded (`exit 0`), the working tree is clean, and the commit/tag point to `origin/main`:

```bash
git status
git log -1 --oneline --decorate
```
