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
broflixx open-source youtube:VIDEO_ID
```

Provider source IDs are cached locally so `play-source` can be run after `sources`. Only `http`, `https`, `file`, and absolute local paths are accepted; shell execution is never used. Extensions must return only official, public-domain, openly licensed, local, or otherwise authorized sources.

### Provider diagnostics and integrations

```bash
broflixx providers test
```

Internet Archive uses its official Advanced Search and Metadata APIs, selects a compatible video derivative, discovers subtitle files, and performs an HTTP accessibility check before marking a source playable. YouTube uses the official YouTube Data API when `YOUTUBE_API_KEY` is set; its ordinary results are official page links, not direct MPV streams. Dailymotion uses its public Platform API and reports official page-link availability; it does not claim a page URL is a direct stream.

Optional credentials:

```bash
export YOUTUBE_API_KEY="..."
export YOUTUBE_AUTHORIZED_CHANNEL_IDS="channel_id_1,channel_id_2"
export DAILYMOTION_API_KEY="..."           # public legacy API search
export DAILYMOTION_ACCESS_TOKEN="..."
```

JustWatch availability is intentionally not scraped. Its official partner API requires a partner token/contract, so it remains incomplete until credentials are supplied. Broflixx will not bypass that requirement.

Manual integration checks:

```bash
broflixx providers list
broflixx providers test
broflixx sources "Nosferatu"
broflixx play-source internet-archive:ITEM_ID
broflixx open-source youtube:VIDEO_ID
```

YouTube and Dailymotion results are shown as `official_link` sources when no direct authorized stream is available. Use `open-source` to open them in the default browser. `play-source` accepts only sources marked playable and never sends external page URLs to MPV.

### Optional CloudStream JVM bridge

Broflixx includes an opt-in bridge contract in `cloudstream-bridge/`. It is a separate Kotlin/JVM JSON-lines process, not a copy of the Android CloudStream app. It has no bundled providers and remains disabled unless you explicitly configure an approved adapter and enable `cloudstream-jvm-bridge`:

```bash
export BROFLIXX_CLOUDSTREAM_BRIDGE='["cloudstream-bridge/build/install/broflixx-cloudstream-bridge/bin/broflixx-cloudstream-bridge"]'
broflixx providers enable cloudstream-jvm-bridge
broflixx providers test
```

The bridge rejects unapproved, unverified, invalid, or non-HTTP(S)/file sources. Review any adapter before enabling it. CloudStream is GPL-3.0; see `cloudstream-bridge/LICENSE-NOTICE.md` and comply with its license if you separately build or distribute CloudStream-based components.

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

## Textual app

The `broflixx` command launches the Textual terminal application. It searches the Internet Archive metadata API and shows only films whose item metadata declares Public Domain or Creative Commons licensing. Select a result to view its description, year, licence, available MP4 qualities, and subtitle files. Playable selections are passed to `mpv` without a shell. Watch history and favourites are stored locally in the Broflixx SQLite library.

```bash
python -m pip install -e .
export TMDB_API_KEY="your_tmdb_key"   # optional legal-availability fallback
broflixx
```

For persistent configuration, create a local `.env` file in the project directory. It is ignored by Git and loaded automatically by both `broflixx` and `moviecheck`:

```dotenv
TMDB_API_KEY=your_tmdb_key
YOUTUBE_API_KEY=your_youtube_key
```

Keep this file private. Do not commit API keys or put them in Python source code. Shell variables take precedence over `.env` values.

If no qualifying Internet Archive film is found, Broflixx uses TMDB for metadata and its watch-provider data for India. TMDB's provider links are powered by JustWatch; Broflixx does not download copyrighted films from those services. TMDB and JustWatch are credited for that availability information.

The older Typer/Rich commands remain available as `moviecheck`, for example `moviecheck providers test` and `moviecheck play /path/to/movie.mkv`.

## Next-level utilities

Check local capabilities and configuration:

```bash
moviecheck doctor
```

Broflixx can detect mpv, VLC, and IINA. The Textual app lets you choose a detected player; the preference is saved locally. All player launches use argument lists and never invoke a shell.

Authorized, playable public-domain or openly licensed sources can be resumed as downloads:

```bash
moviecheck download-source SOURCE_ID ~/Downloads/film.mp4
```

Only sources marked authorized, playable, and legal by a provider are accepted. A user-supplied M3U playlist can be inspected without bundling any channel list:

```bash
moviecheck playlist ~/Downloads/my-authorized-playlist.m3u
```

The parser accepts `http`, `https`, and local `file` entries. Broflixx does not discover or ship third-party IPTV playlists.

The repository includes a PyPI Trusted Publishing workflow at `.github/workflows/publish.yml`. Publish a GitHub Release after configuring the repository as a Trusted Publisher in PyPI; the workflow builds and uploads the package without storing a long-lived token.
