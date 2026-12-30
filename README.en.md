[简体中文](README.md) · [English](README.en.md)

<img src="icon.png" width="88" alt="QuickFind">

# QuickFind | Everything-inspired local search for macOS · Security & privacy

Independent project. Searches run locally, with no upload of queries or paths. The local index is unencrypted. Version 0.6.1 defers background updates while scrolling.

Search local filenames on macOS with highlighted matches, an AppKit window and a persistent SQLite index. The interface is in Chinese. No model or cloud service is required.

## What's new in 0.6

The first launch rebuilds the index for file size, modification and creation time. Newest edits come first. Click any header to sort and again to reverse. Sorting persists, missing dates come last and names use natural number ordering.

- `meeting *.pptx !draft dm:thisweek` finds slides edited this week excluding drafts.
- `"annual report" size:>1mb` matches a phrase and filters by binary size.
- Use `dm:` or `dc:` with today, yesterday, thisweek, thismonth or YYYY-MM-DD.
- Try `file:`, `folder:`, `*`, `?` or the file type picker.

Use Command or Shift to select multiple rows, Command-C for files, Command-L for paths, Space to preview the first item and Escape to hide. Drag files out or use the context menu. The menu bar links to Login Items for manual opt-in. Background searches reuse unchanged directory matches and sort the combined results. With fallback monitoring, content-only changes may require the next full check to update dates.

## Install

Choose a DMG from [Releases](https://github.com/1515mamingyang-cloud/QuickFind-Everything-Local-Privacy/releases) for macOS 14 or later. Check About This Mac first.

| Processor | Filename suffix |
|---|---|
| Apple silicon (M series) | arm64.dmg |
| Intel | x86_64.dmg |

Quit the old version and drag QuickFind into Applications. Builds are ad hoc signed and not notarized. If blocked, keep system protections enabled and consider running from source.

## Search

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
