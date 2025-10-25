# Git setup & troubleshooting

## Problem
Error: "not a git repository (or any of the parent directories): .git"

## Quick checks
- Confirm current directory:
  - Windows: cd
  - Linux/macOS: pwd
- Show hidden files:
  - ls -la
  - Verify presence of a `.git` directory at repo root.

## Common fixes

1) If you cloned incorrectly or want a fresh clone:
```bash
# remove broken folder (optional)
cd ..
rm -rf myproject
git clone <remote-url> myproject
cd myproject
```

2) If .git was deleted but you know the remote and want to reattach (keep working tree):
```bash
git init
git remote add origin <remote-url>
git fetch origin
git reset --hard origin/main   # or origin/master
```

3) If you want to start a new repo (no previous history):
```bash
rm -rf .git            # if a broken .git exists
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
git push -u origin main
```

4) If you want to preserve history but point to your GitHub:
```bash
# remove old origin if present
git remote remove origin
git remote add origin git@github.com:YOUR_USERNAME/REPO_NAME.git
git push -u origin main
```

5) If .git exists but is corrupted:
- Try `git fsck` and `git reflog` for recovery.
- If recovery fails, reclone the repo.

## When VSCode shows someone else's repo / remote but `.git` seems missing

Common causes:
- You're opened in a subfolder instead of the repository root — the actual `.git` lives in a parent folder.
- There is a `.git` *file* (not directory) that points to a gitdir elsewhere (e.g., worktrees, submodules).
- VSCode workspace is referencing a different folder or cached git info.

Quick detection (run in your project folder):

- Check if there is a .git directory or file:
  - Linux/macOS / Git Bash:
    ```bash
    ls -la
    [ -d .git ] && echo ".git is a directory" || { [ -f .git ] && echo ".git is a file"; }
    ```
  - Windows PowerShell:
    ```powershell
    Get-ChildItem -Force | Where-Object Name -eq '.git'
    ```

- If git commands work, show top-level path and remotes:
  ```bash
  git rev-parse --show-toplevel   # shows the git repo root (errors if not a git repo)
  git status
  git remote -v
  ```

- If `git rev-parse` fails, search up the parent folders for .git:
  - Linux/macOS:
    ```bash
    find .. -maxdepth 3 -type d -name .git   # adjust maxdepth if needed
    ```
  - Windows PowerShell:
    ```powershell
    Get-ChildItem -Recurse -Force -Directory -Filter .git -ErrorAction SilentlyContinue
    ```

- If `.git` is a text file, inspect it:
  ```bash
  cat .git    # may contain "gitdir: /path/to/actual/.git"
  ```

VSCode-specific checks
- Open Command Palette (Ctrl+Shift+P) -> "Git: Show Git Output" to see which folder Git is using.
- Ensure you opened the correct folder: File -> Open Folder... (open the project root that contains .git).
- If you use a multi-root workspace, verify workspace folders (File -> Preferences -> Workspace settings).

Fix options (choose one)

A) You're in wrong folder — open the repo root in VSCode
- cd to directory shown by `git rev-parse --show-toplevel` and re-open that folder in VSCode.

B) Re-clone fresh (keep remote history)
```bash
cd ..
rm -rf bsgi_website   # if you want to remove current copy
git clone <remote-url> bsgi_website
cd bsgi_website
code .   # reopen in VSCode
```

C) Start a new repo from current files (no history)
```bash
# only if you don't need old history
rm -rf .git           # if a corrupt/broken .git exists
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/REPO_NAME.git
git push -u origin main
```

D) Keep existing history but point to your GitHub
```bash
# run from the repo root (where .git is found)
git remote remove origin      # optional: remove old origin
git remote add origin git@github.com:YOUR_USERNAME/REPO_NAME.git
git push -u origin main
```

E) If .git is a file pointing elsewhere (worktree/submodule)
- Open the path indicated by `cat .git` and inspect that directory. If it's valid, you should not delete it; instead open the correct folder in VSCode.

If nothing helps
- Use VSCode "Git: Show Git Output" for clues and share the output.
- As a last resort, create a new repo as in (C) and push to your GitHub.

Security reminder
- Remove any committed secrets (API keys, SECRET_KEY) before pushing to your public GitHub. Use environment variables or a .env file ignored via .gitignore.

Useful verification
```bash
git rev-parse --show-toplevel
git remote -v
git status
```
