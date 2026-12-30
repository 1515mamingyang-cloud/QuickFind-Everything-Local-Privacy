[简体中文](README.md) · [English](README.en.md)

<img src="icon.png" width="88" alt="QuickFind">

# QuickFind

Search local filenames on macOS with highlighted matches, an AppKit window and a persistent SQLite index. The interface is in Chinese. No model or cloud service is required.

## Install

Choose a DMG from [Releases](https://github.com/1515mamingyang-cloud/QuickFind/releases) for macOS 14 or later. Check About This Mac first.

| Processor | Filename suffix |
|---|---|
| Apple silicon (M series) | arm64.dmg |
| Intel | x86_64.dmg |

Quit the old version and drag QuickFind into Applications. Builds are ad hoc signed and not notarized. If blocked, keep system protections enabled and consider running from source.

## Search\n\nBackground updates preserve the visible row and selection. Modified and created dates appear in the list, with a dash for missing values. Copy Path and Reveal in Finder are below the search field.

| Query | Matches |
|---|---|
| AI safety PPT | All three fragments, ignoring case |
| budget 2026 ext:xlsx ext:pdf | Excel or PDF filenames containing both terms |
| ext:tar.gz | Compound suffix |

Option-Space shows the window if registered. Command-F focuses search. Press Down to select results, Return to open common documents, Command-R to reveal in Finder and Command-L to copy a path. Command-W closes the window and Command-Q quits.

## Scope and privacy

QuickFind scans accessible local directories from the filesystem root and loads cached results before reconciling changes. Path matching, dotfiles and app bundle contents are optional. Restricted directories, some system mounts, symlink targets, document text and archive contents are excluded. If FSEvents is unavailable, kqueue and periodic checks may delay updates.

Names and paths are stored in plain text under `~/Library/Application Support/QuickFind/Desktop03`. Quit and remove that directory to reset the index. Redact private paths in issue reports.

## Development

On macOS with Python 3.12 run `python3 main.py`, `python3 tests.py` and `python3 main.py --smoke` for the app, index tests and window checks. Install uv and run `bash build.sh arm64` or `bash build.sh x86_64`. The initial build needs network access.

[MIT](LICENSE) · Bundled Python components retain their own licenses.
