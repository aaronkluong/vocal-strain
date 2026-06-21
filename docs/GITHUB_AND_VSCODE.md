# GitHub and VS Code Setup

## Upload this repo to GitHub

Create an empty GitHub repo named:

```text
vocal-strain-dataset-pipeline
```

Then run from this folder:

```bash
git init
git add .
git commit -m "Initial vocal strain dataset pipeline"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/vocal-strain-dataset-pipeline.git
git push -u origin main
```

## Pull it down into VS Code

```bash
cd ~/dev
git clone https://github.com/YOUR_USERNAME/vocal-strain-dataset-pipeline.git
cd vocal-strain-dataset-pipeline
code .
```

## First run after cloning

```bash
uv sync --all-extras
pnpm install
uv run python scripts/doctor.py
```

Terminal 1:

```bash
pnpm dev:api
```

Terminal 2:

```bash
pnpm dev:reviewer
```
