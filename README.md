# ChinaComx: Chinese Comics in Translation

This repository contains the website, translations, transcriptions, and source images for **ChinaComx: Chinese Comics in Translation** (Heidelberg University, ERC Grant Agreement No. 101088049). It is built on the [READCHINA Comics](https://github.com/readchina/comics/tree/main) repository using Hugo and the [hugo-book](https://github.com/alex-shpak/hugo-book) theme.

## 1. One-Time Setup (New Contributors)

You only need to do these steps once on your computer.

### Step 1: Install the required tools

**On macOS** (open **Terminal**):
```bash
brew install hugo pandoc typst
python3 -m pip install pyyaml segno markdown-it-py
```

**On Windows** (open **PowerShell** or **Command Prompt**):

```powershell
winget install Hugo.Hugo.Extended JohnMacFarlane.Pandoc Typst.Typst Python.Python.3.12
python -m pip install pyyaml segno markdown-it-py
```

*(After running `winget`, close and reopen PowerShell so Windows recognizes the new commands.)*

* **Hugo (extended):** builds and previews the website locally.
* **Pandoc:** converts Word (`.docx`) files into Markdown.
* **Typst & Python packages:** compile the downloadable academic PDFs for each introduction (`New Computer Modern` is built directly into Typst, so PDFs render identically on macOS and Windows).

### Step 2: Clone the repository in GitHub Desktop

1. Open **GitHub Desktop** and sign in to your GitHub account.
2. Go to **File → Clone Repository…** (or click **Clone a repository from the Internet**).
3. Select **`chinacomx/translations`**, choose where to save it on your computer (e.g., `Documents/GitHub/translations`), and click **Clone**.
4. GitHub Desktop will automatically download both the repository and its `hugo-book` theme submodule.

*(If you ever see a blank page when previewing locally, open the repository folder in Terminal/PowerShell and run `git submodule update --init --recursive`.)*

## 2. Previewing the Site Locally

Before publishing any new translation or edit, preview the website on your computer:

1. In **GitHub Desktop**, press **`Ctrl + ~`** (Windows) or **`⌘ + ~`** (macOS)—or click **Repository → Open in Terminal / Command Prompt**.
2. Run:

```bash
hugo server -D
```

3. Open **[http://localhost:1313/translations/](http://localhost:1313/translations/)** in your browser.
4. Any edits you save to Markdown files will reload automatically in the browser.
5. Press **`Ctrl + C`** in the terminal window when you are done.

## 3. Adding a New Translation

**Naming rule:** Never use spaces in folder or file names. Use a short lowercase pinyin or English slug (e.g., `zhufu`, `aying`, `lichangkuan`, not `zhu fu`).

### Step A: Add the Images

Create a folder inside `static/images/<slug>/` and place all scans there:

```text
static/
└── images/
    └── new-comic/
        ├── 0001.jpg   <-- The numeric-first image is automatically used as the PDF cover
        ├── 0002.jpg
        └── ...
```

### Step B: Create the Content Folder & `_index.md`

Create a folder directly inside `content/` (e.g., `content/new-comic/`), and create **`_index.md`** inside it for the introduction, translation notes, and references.

Every `_index.md` **must** start with this YAML header:

```yaml
---
title: "English Title 中文标题 (Year)"
date: 2026-12-01
translator: "Translator Name(s)"
intro_author: "Intro Author Name"    # Optional: only needed if different from translator
cover: "/images/new-comic/0001.jpg"  # Optional: overrides the auto-detected cover image
bookCollapseSection: true
---
```

* **`title`**: Used for the page heading, PDF title, citation, and **alphabetical ordering** in the left sidebar.
* **`date`**: Shown in the PDF masthead and "How to Cite" block (`YYYY-MM-DD`).
* **`translator`**: Credited in the PDF title block and citation.
* **`intro_author`** *(optional)*: Use when the introduction author differs from the translation team (e.g., an instructor introducing a student translation). If omitted, `translator` is credited for both *Introduction & Translation*.
* **`cover`** *(optional)*: By default, the PDF builder automatically uses the **numeric-first image** in `static/images/<slug>/`. Only add `cover:` if you want to specify a different image path or URL.

### Step C: Create the Pages for Each Panel/Page

Inside `content/new-comic/`, create one Markdown file per comic page (e.g., `A-translation-notes.md`, `B-front-and-back-cover.md`, `B-page-01.md`, `B-page-02.md`, …).

Use this template for each comic page (always use **absolute** `/images/...` paths and the **bullet-list** `{{% columns %}}` format):

```markdown
---
title: Page 04
---

![bingconglin page](/images/bingconglin/bingconglin_05.jpg)

{{% columns %}}

- &emsp; 林仙君识冰聪林并非能委以重任之人，便只派冰聪林帮着宫女处理殿内闲杂事。
- &emsp; The Immortal Lady Lin recognized that Bing Conglin was not someone who could be entrusted with important duties, so she merely assigned her to assist the palace maids with trivial chores within the hall.

{{% /columns %}}
```

## 4. Generating & Updating Introduction PDFs

Introduction PDFs are pre-compiled static files stored in `static/pdfs/<slug>_introduction.pdf`. Clicking **Download Introduction (PDF)** on the website downloads this file directly—it is **not** generated on the fly.

**Whenever you add a new `_index.md` OR edit an existing introduction**, regenerate its PDF before committing:

```bash
# macOS: build or update a single introduction PDF
python3 scripts/build_intro_pdfs.py <slug>

# Windows: build or update a single introduction PDF
python scripts/build_intro_pdfs.py <slug>

# Example:
python3 scripts/build_intro_pdfs.py aying

# Rebuild all introduction PDFs at once
python3 scripts/build_intro_pdfs.py

```

Once `static/pdfs/<slug>_introduction.pdf` exists, the **Download Introduction (PDF)** button automatically appears below the date line on that translation's page.

## 5. Updating an Existing Translation (Quick Checklist)

1. **Pull** the latest changes in GitHub Desktop and create a new branch (see Section 6).
2. Edit the Markdown files in `content/<slug>/`.
3. **If you edited `_index.md`:** re-run `python3 scripts/build_intro_pdfs.py <slug>` (or `python ...` on Windows) so the downloadable PDF stays up to date. *(If you only edited panel pages like `B-page-04.md`, you do not need to rebuild the PDF.)*
4. Preview locally with `hugo server -D`, then commit and open a Pull Request.

## 6. Saving & Publishing Your Changes (GitHub Desktop)

Deployment is fully automated via GitHub Actions whenever changes are merged into `main`. Use **GitHub Desktop** for all updates:

### 1. Get the latest version before you start

1. Open **GitHub Desktop** and make sure `translations` is selected in the top-left (**Current Repository**).
2. Make sure **Current Branch** is set to `main`.
3. Click **Fetch origin** (top-right). If updates are available, click **Pull origin** to download them to your computer.

### 2. Create a branch for your edits

Instead of editing `main` directly, create a new branch for your translation or update:

1. Click **Current Branch** (top bar) → **New Branch**.
2. Give it a short, descriptive name without spaces (e.g., `add-aying` or `fix-jia-intro`) and click **Create Branch**.

### 3. Make your local changes

Add or edit files in `content/`, place images in `static/images/`, and regenerate the introduction PDF if `_index.md` was created or modified. Preview everything locally with `hugo server -D`.

### 4. Commit your changes

1. Return to **GitHub Desktop**. All added or edited files appear in the **Changes** list on the left—double-check that your new or updated PDF in `static/pdfs/` is listed and checked.
2. In the bottom-left **Summary** box, write a brief description of your changes (e.g., `Add translation and intro PDF for aying`).
3. Click **Commit to `<your-branch-name>**`.

### 5. Push & open a Pull Request (PR)

1. Click **Publish branch** (or **Push origin**) in the top bar to upload your commits to GitHub.
2. Once pushed, click **Preview Pull Request** → **Create Pull Request** (this opens GitHub in your browser).
3. Add a short note if needed and click **Create pull request**. Once reviewed and merged into `main`, the live website will update automatically within a couple of minutes.

*(Note: If you ever run `hugo` manually in Terminal/PowerShell to debug a build, it creates a `public/` folder. Delete `public/` before committing so it is not uploaded to GitHub.)*