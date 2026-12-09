---
name: git-safe-commit
description: >-
  Use this skill whenever staging, committing, or pushing day-to-day changes
  in this repository so user save data is never leaked, tests pass before
  committing, and SSH pushes never hang in non-TTY shells.
---

# Git Safe Commit & Push

Follow this procedure for routine commits and pushes in **ForgeNux**.

## 1. Audit the Working Tree

Run:
```bash
git status -uall
git diff --stat
```

Verify that **none** of the following are staged or tracked:
- Personal save/state files (`data/*.json`, `data/.*.tmp`)
- Secrets or environment files (`.env`, credentials, keys)
- Python build or cache artifacts (`__pycache__/`, `.pytest_cache/`, `*.egg-info/`)

If any sensitive or unwanted file is staged, unstage it immediately:
```bash
git reset HEAD -- <path>
```

## 2. Run Verification Checks

1. Run the test suite and confirm zero failures:
   ```bash
   pytest -v
   ```
2. If CLI startup or UI rendering changed, run the isolated smoke test (never touch the real `data/` directory):
   ```bash
   tmp=$(mktemp -d) && printf 'q\n' | FORGENUX_DATA_DIR="$tmp" ./play_forge >/dev/null && rm -rf "$tmp"
   ```

## 3. Stage and Commit Cleanly

1. Stage specific paths explicitly rather than blindly running `git add -A` when unrelated files exist:
   ```bash
   git add <paths>
   ```
2. Commit with a concise, imperative message describing what changed and why:
   ```bash
   git commit -m "<Imperative summary>"
   ```
3. Never `--amend` commits that have already been pushed to `origin`, and never force-push `main`.

## 4. Push Over SSH Without Hanging

1. Confirm `origin` uses the SSH URL (`git@github.com:...`):
   ```bash
   git remote -v
   ```
   If `origin` uses `https://`, ask the user or switch to SSH rather than letting `git push` hang at a credential prompt in non-TTY shells.
2. Push with `BatchMode=yes` so SSH fails cleanly instead of hanging on a prompt:
   ```bash
   GIT_SSH_COMMAND="ssh -o BatchMode=yes" git push origin <branch>
   ```
3. If SSH fails due to host key verification or a key passphrase prompt, stop and report the exact error to the user rather than bypassing checks.

## 5. Post-push Verification

Confirm the working tree is clean and the pushed commit is recorded cleanly:
```bash
git status
git log -1 --stat
```
