# TMDB ID Resolver

`resolve_tmdb_ids.py` converts an iTunes movie CSV export into a CSV accepted by Movie DB.
It searches TMDB using title, year, director, and runtime. Ambiguous matches are kept out of
the import and written to a separate review CSV.

## Usage

Create a TMDB API read access token, then run:

```sh
TMDB_READ_TOKEN="..." python3 Scripts/resolve_tmdb_ids.py \
  ~/Downloads/export.csv \
  --output ~/Downloads/movie-db-import.csv \
  --review ~/Downloads/tmdb-review.csv
```

Responses are cached beside the input as `export.tmdb-cache.json`. Repeating the command
resumes from that cache. Use `--limit 20` for an initial sample or `--refresh-cache` to ignore
cached responses.

The import contains only accepted unique movies. Alternate editions that resolve to the same
TMDB ID, ambiguous matches, and unmatched rows appear in the review CSV.

## Overrides

Resolve review rows manually with an override CSV:

```csv
Name;Year;tmdb_id
12 Monkeys;1998;63
```

Then rerun with `--overrides ~/Downloads/tmdb-overrides.csv`. `Year` is optional; include it
when titles may repeat.

Run tests with:

```sh
python3 -m unittest discover -s Scripts/tests
```
# App Store marketing assets

Use a new output folder for each review run. The script builds the existing screenshot scheme,
records its CSV walkthrough XCTest on a dedicated iPhone 17 Pro Max simulator, renders localized
App Previews and artwork, and writes a manifest. It never uploads anything.

Requires Xcode with an iOS 27.2 simulator runtime (or `--runtime`), normal app build credentials,
network access for the sample title matches and artwork, `xcbeautify`, ImageMagick, and FFmpeg
with `libx264`.

```sh
python3 Scripts/app_store_marketing.py --output build/marketing-review
```

Options: `--locale en-US` or `--locale de-DE` (both by default), `--derived-data` to reuse a
build directory, `--artwork-only` for just the creative images, or `--capture-from <previous-output>`
to re-edit clean footage without booting a simulator. The test imports a bundled sample through
the real title parser and match/review/save flow. It skips the system file picker in this capture
only. Regular test runs skip this capture.

Per locale, use `Search-Results.png` and `Product-Page-Header.png` for their corresponding
Creative Asset placements and `CSV-Walkthrough.mp4` for the App Preview. The artwork uses the
Screenshot Studio iPhone gradient and text colors, SF Pro Expanded, and a crop of the localized
library. The video retains actual taps, transitions, and import progress, trimming idle holds.
Use the locale’s `posterSeconds` value from `Manifest.json` for the poster frame.
`CSVReview.png` is a native capture for Screenshot Studio, not a framed upload. `ContactSheet.png`
shows the five captioned scenes for review. The raw video,
test result bundle, segment timings, and logs are retained for troubleshooting.

For the US English and German iPhone screenshots, use Screenshot Studio’s existing order:
library, watchlist, CSV review, rating/detail, custom lists. Leave other App Store locale
and iPad placements untouched. The standard screenshot refresh preserves the localized
CSV review images; update those separately with the marketing script and Screenshot Studio.
