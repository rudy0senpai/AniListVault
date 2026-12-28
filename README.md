# AniListVault

**Your anime, manga, manhwa and manhua, in one vault.**

A desktop library manager that tracks episodes and chapters, ranks your favourites in tiers, fills in cover art and metadata, and helps you find what to watch next. Your library stays in a local SQLite database on your own computer.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-PySide6%20%2B%20React-41CD52?logo=qt&logoColor=white)
![Database](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

> The application window is branded **AnimeVault**; the repository is **AniListVault**.

![Anime library with posters, progress bars and tier badges](preview/anime-tab-library.png)

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Install](#install)
- [Run from source](#run-from-source)
- [Testing](#testing)
- [Building](#building)
- [Usage](#usage)
- [Metadata providers](#metadata-providers)
- [Project layout](#project-layout)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

## Features

- **Four libraries:** separate Anime, Manga, Manhwa and Manhua tabs with card views and episode or chapter progress.
- **Personal tracking:** watch/read status, favourites, notes and tier ratings from `SSS` down to `F`.
- **Find anything:** search, filters, sorting and multi-select.
- **Dashboard:** live analytics for your collection, including media mix, formats, genres and status breakdown.
- **Recommendations:** suggestions based on your library, with genre and format filters.
- **Automatic metadata:** add by title, fetch missing details and covers, and retry failed items.
- **Import and export:** import CSV, XLSX and SQL dumps; export CSV, XLSX, ODS and SQL.
- **Personalisation:** multiple colour themes and appearance settings.

## Screenshots

### Libraries

| Manga | Manhwa |
| --- | --- |
| ![Manga library](preview/manga-tab.png) | ![Manhwa library](preview/manhwa-tab.png) |

| Manhua | Detail card |
| --- | --- |
| ![Manhua library](preview/manhua-tab.png) | ![Detail card for a manga entry](preview/card.png) |

### Dashboard

| Overview | Genres and status |
| --- | --- |
| ![Dashboard totals and distribution charts](preview/dashboard_1.png) | ![Genre bubble map and status breakdown](preview/dashboard_2.png) |

### Recommendations and settings

| Recommendations | Settings |
| --- | --- |
| ![Personalised recommendations](preview/recommendation.png) | ![Theme and appearance settings](preview/setting.png) |

### Adding entries

| Search by title | Manual entry |
| --- | --- |
| ![Add dialog, search tab](preview/anime-tab-add-dialog-auto.png) | ![Add dialog, manual entry tab](preview/anime-tab-add-dialog-manual.png) |

## Install

**Windows installer:** open [Releases](https://github.com/rudy0senpai/AniListVault/releases), download `AnimeVault-Setup.exe` from the release assets and run it.

If no release lists that file, the installer has not been published yet. Run from source or [build it yourself](#building). GitHub's "Source code" archives are not installers.

## Run from source

### Prerequisites

- [Git](https://git-scm.com/)
- Python 3.10 or newer
- [Node.js](https://nodejs.org/) 20 or newer, with npm (to build the web interface)

### 1. Clone

```bash
git clone https://github.com/rudy0senpai/AniListVault.git
cd AniListVault
```

### 2. Create a virtual environment and install

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

### 3. Build the web interface

This step is required on a fresh clone, because the compiled assets are not stored in Git.

Run from the repository root (builds both the main Library UI and the Recommendations UI):

```bash
npm ci
npm run build
```

### 4. Launch

```bash
python -m animevault
```

The `animevault` command does the same thing.

### Where your data lives

| Platform | Folder |
| --- | --- |
| Windows | `%APPDATA%\AnimeVault\` |
| Linux / macOS | `~/.local/AnimeVault/` |

### Frontend development

For hot reload, start the Vite server:

```bash
cd src/animevault/ui/web
npm run dev
```

Then, in a second terminal with the virtual environment active, point the app at it.

```powershell
# Windows (PowerShell)
$env:ANIMEVAULT_DEV_URL = "http://127.0.0.1:5173"
python -m animevault
```

```bash
# Linux / macOS
ANIMEVAULT_DEV_URL=http://127.0.0.1:5173 python -m animevault
```

### Optional settings

| Environment variable | Purpose |
| --- | --- |
| `ANIMEVAULT_TMDB_KEY` | Enables the TMDB metadata provider |
| `ANIMEVAULT_OLLAMA_URL` | Ollama server address (default `http://127.0.0.1:11434`) |
| `ANIMEVAULT_OLLAMA_MODEL` | Ollama model (default `llama3.2:latest`) |
| `ANIMEVAULT_GLASS_CARDS=0` | Uses the native card grid |
| `AV_RECOMMENDER_PATH` | Path to `anime_recommender.py`, needed by the AniList discovery service (see [Testing](#testing)) |

## Testing

### 1. Install the test dependencies

The test suite also covers the FastAPI backend in `backend/`, whose packages are not part of the `dev` extra:

```bash
python -m pip install -e ".[dev]" fastapi httpx
```

### 2. Prepare the environment

- **Launch the app once** and add at least one anime and one manga, manhwa or manhua entry. Some backend tests read your real library (and check that they do not change it).
- **Set the recommender path**, or the recommendation pipeline tests fail:

```powershell
# Windows (PowerShell)
$env:AV_RECOMMENDER_PATH = "$PWD\src\animevault\services\recommendations\anime_recommender.py"
```

```bash
# Linux / macOS
export AV_RECOMMENDER_PATH="$PWD/src/animevault/services/recommendations/anime_recommender.py"
```

### 3. Run the tests

```bash
python -m pytest -q                                   # full suite
python -m pytest tests/test_database.py -q            # one file
python -m pytest -k recommendation -q                 # tests matching a name
```

On a machine without a display (CI or SSH), set `QT_QPA_PLATFORM=offscreen` first.

If `test_cache_clear_returns_int` fails because the poster cache folder is missing, create `cache/posters` inside your [data folder](#where-your-data-lives) and run it again.

### Frontend logic tests

```bash
cd src/animevault/ui/web
node --test src/gachaVaultLogic.test.mjs
```

## Building

The packaged build targets **Windows** and produces a standalone executable and an installer.

### Prerequisites

- Everything under [Run from source](#run-from-source), including the built web interface
- PyInstaller
- [Inno Setup 6](https://jrsoftware.org/isinfo.php) (for the installer)

### Build steps (PowerShell, from the repository root)

```powershell
# 1. Activate the environment and install build tools
.\.venv\Scripts\Activate.ps1
python -m pip install -e . pyinstaller
winget install JRSoftware.InnoSetup

# 2. Build the web interface
cd src/animevault/ui/web
npm ci
npm run build
cd ../../../..

# 3. Build the executable and installer
.\packaging\build_windows.ps1
```

To build only the executable, without Inno Setup:

```powershell
.\packaging\build_windows.ps1 -SkipInstaller
```

If PowerShell blocks the script, allow scripts for the current session with `Set-ExecutionPolicy -Scope Process Bypass`.

### Output

| File | Description |
| --- | --- |
| `dist/AnimeVault.exe` | Standalone application |
| `dist/AnimeVault-Setup.exe` | Windows installer |
| `dist/AnimeVault-build.json` | Version, source revision, sizes and SHA-256 checksums |

Before publishing a release, run the tests and check every window of the built app, including Recommendations. The version number is set in `src/animevault/_version.py`. More detail is in [`packaging/README.md`](packaging/README.md).

## Usage

1. Choose the **Anime**, **Manga**, **Manhwa** or **Manhua** tab.
2. Click **Add** and search by title, or switch to manual entry.
3. Open a card to update status, progress, tier and notes.
4. Use the search box and filters to organise your library.
5. Open **Dashboard** for analytics, or **Recommendations** for something new.
6. Use **Upload** and **Export** to move data in and out. Check the column mapping preview before confirming an import.
7. Use **Fetch Missing Data** to fill gaps and **Retry Failed** for items that did not match.

## Metadata providers

| Library | Sources |
| --- | --- |
| Anime | AniList, Jikan, Kitsu, and optionally TMDB (needs an API key) |
| Manga, manhwa, manhua | AniList first, with MangaDex and Kitsu as fallbacks |

Ambiguous or low-confidence matches are left unresolved rather than guessed. Provider outages, rate limits and catalogue gaps can affect results.

## Project layout

```text
AniListVault/
├── src/animevault/     Desktop application
│   ├── models/         Anime and literature models
│   ├── services/       Providers, import/export, recommendations
│   └── ui/             PySide6 windows and embedded React interfaces
├── backend/            FastAPI layer over the same library
├── tests/              pytest suite
├── packaging/          Windows build and installer scripts
└── preview/            Screenshots used in this README
```

## Troubleshooting

| Problem | What to try |
| --- | --- |
| Library area is blank after cloning | [Build the web interface](#3-build-the-web-interface) |
| `No module named 'fastapi'` when testing | Install `fastapi` and `httpx` |
| `No module named 'anime_recommender'` | Set `AV_RECOMMENDER_PATH` as shown in [Testing](#2-prepare-the-environment) |
| No metadata match | Try an alternative title, or enter the details manually |
| Lookup fails or poster is missing | Wait a while, then use **Retry Failed** |
| Import maps a column incorrectly | Review the mapping preview before confirming |

## Contributing

Keep changes focused, add or update tests for behaviour changes, and do not commit local databases, secrets or build output. Issues and pull requests are welcome on [GitHub](https://github.com/rudy0senpai/AniListVault).

## License

MIT, as declared in [`pyproject.toml`](pyproject.toml).
