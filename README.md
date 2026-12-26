# Broflixx

Broflixx is a terminal-first universal movie discovery and playback app. It uses Rich for the UI, Typer for commands, SQLite for personal library data, and mpv for playback. Sources are provider plug-ins, so one broken provider cannot stop the app.

**Use only official or legal sources. Do not scrape piracy sites or bypass DRM.**

## Install

Python 3.10+ is required.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
python -m pip install -e ".[dev]"
```

The YouTube provider is optional: `python -m pip install -e ".[dev,youtube]"`. It uses yt-dlp's supported extraction flow. Internet Archive is restricted to its `feature_films` collection, and Dailymotion uses its public API.

## Broad movie discovery

Set an official TMDB API key for a broad international movie catalogue:

```bash
export TMDB_API_KEY="your_key_here"       # macOS/Linux
set TMDB_API_KEY=your_key_here             # Windows cmd

broflixx search "Interstellar"
broflixx trending
broflixx popular
broflixx browse --genre action --year 2025
broflixx browse --language hi-IN
broflixx info 157336
```

TMDB supplies metadata only. Broflixx does not invent a playable link when no legal source is available. A missing key is handled gracefully and the existing provider search remains available.

## Usage

```bash
broflixx
broflixx search "public domain comedy"
broflixx search "public domain comedy" --window
broflixx watchlist
broflixx history
broflixx play /Movies/Interstellar.mkv
broflixx library --scan
```

The default mpv mode is terminal video (`--vo=tct`); `--window` lets mpv choose its normal window output. Watchlist compatibility data lives in `$XDG_CONFIG_HOME/broflixx` on Unix-like systems or `%APPDATA%\\broflixx` on Windows. The personal library and playback history are stored in `library.sqlite3` in the same folder. Local scanning checks `~/Movies` and `~/Videos` (or `Videos` on Windows).

## Providers

Every `broflixx/providers/*.py` file is loaded automatically. Implement `Provider.search(query)` and `Provider.get_stream(video)` to add a source. Providers must use official APIs or supported clients and should return an empty list/`None` for recoverable network errors. Sources are labeled as local files, public-domain Internet Archive files, authorized third-party links, or unverified; labels are provenance indicators, not legal advice.

### Provider extensions

The extension contract is `broflixx.extension.ProviderExtension`. An extension declares `name`, `version`, and `content_types`, then implements `search()` and `sources()`. Installed packages may register an entry point in the `broflixx.providers` group. Entry points are discovered but external code is disabled by default; enable a trusted extension explicitly:

```toml
[project.entry-points."broflixx.providers"]
my-provider = "my_package.provider:MyProvider"
```

```bash
broflixx providers list
broflixx providers enable provider-id
broflixx providers disable provider-id
broflixx sources "Interstellar"
broflixx play-source provider-id:movie-id
```

Provider source IDs are cached locally so `play-source` can be run after `sources`. Only `http`, `https`, `file`, and absolute local paths are accepted; shell execution is never used. Extensions must return only official, public-domain, openly licensed, local, or otherwise authorized sources.

## Tests and build

```bash
pytest
python -m build
```

Network tests mock HTTP responses; no live service is required. Install mpv using `winget install mpv` (Windows), `brew install mpv` (macOS), or `sudo apt install mpv` (Linux). Check each source's terms, copyright status, and local law before playing or downloading anything.

## TestPyPI upload (you run this)

```bash
python -m build
python -m twine upload --repository testpypi dist/*
```

Configure a TestPyPI token when Twine prompts, then test the package in a clean environment with:

```bash
python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ broflixx
```

Broflixx does not publish anything automatically.
