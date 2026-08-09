# Publishing checklist

Recommended repository name: `pongfi-skills`

## One-time GitHub publication

```bash
git init -b main
git add .
git commit -m "Release Pongfi Research v1.0.0"
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/pongfi-skills.git
git push -u origin main
```

Then create release `v1.0.0` on GitHub.

## Verify installation

```bash
npx -y skills@latest add <YOUR_GITHUB_USERNAME>/pongfi-skills --skill pongfi-research
```

## Before publishing

- Confirm `.env` and real tokens are absent.
- Run `python -m unittest discover -s skills/pongfi-research/tests -v`.
- Verify README and SKILL frontmatter.
- Confirm MIT license and third-party notice.

## One-command publisher (recommended)

If GitHub CLI is installed and authenticated:

```bash
bash scripts/publish_to_github.sh
```

The script will:

- detect the authenticated GitHub username
- create a public `pongfi-skills` repository if missing
- push `main` and all tags
- add repository topics
- create GitHub Release `v1.0.0` from `RELEASE_NOTES_v1.0.0.md`

It never asks you to paste a GitHub token into the repository.
