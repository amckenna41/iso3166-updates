# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Offline tests for the export scripts, raising test coverage from 76% to 90%: export filenames and per-country files, remarks, manual corrections, year filters and merging update files (`utils.py`); the Selenium scraper with a fake driver serving a saved OBP page; and the full `get_iso3166_updates` pipeline with its Wikipedia and ISO scrapers mocked. A `.coveragerc` excludes command-line entry points and verbose-only `print` blocks

### Changed
- The exported CSV and XML (`iso3166-updates.csv`, `iso3166-updates.xml`) moved from the repository root to `iso3166_updates_export/export_files/`; the data-integrity tests and the auto-update workflow use the new location
- Changes to only Markdown files in `iso3166_updates/` (e.g. its README) no longer trigger a TestPyPI/PyPI deployment
- The actions in `build_test.yml` are pinned to exact commit SHAs, like the other workflows
- `.gitignore` ignores key and credential files (`.env.*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `.pypirc`, service-account and credentials JSON)

## [1.9.1] - 2026-12-28

### Changed
- Python 3.10 is now the minimum version (`python = "^3.10"`): Python 3.9 is end of life and has no build for the latest GitHub runners; its CI tests, classifier and the Python 3.9 `selenium` pin are removed and the READMEs updated
- The dev dependency `pytest` may now be 9.x, which needs Python 3.10+

## [1.9.0] - 2026-12-27

### Added
- `Updates.history()` and `iso3166-updates --history`, every update mentioning a subdivision code, e.g `iso.history("FR-75")`
- `iso3166_updates_export/refresh_snapshot.py` rebuilds countries' rows in `iso-obp-snapshot.json` from OBP pages saved by hand from a browser; the Selenium scraper and the script share one parser of the ISO changes table
- Release-gate tests: no plain http URLs outside archive links, and every newsletter update dated on its newsletter's issue date
- `Updates.size_mb` property, the data file's size in MB
- `iso3166-updates` command-line tool (`[tool.poetry.scripts]`), e.g. `iso3166-updates FR --year ">2020"`, `--date-range`, `--search`, `--change-type`, `--stats`, `--check`; outputs JSON
- `Updates.flatten()` — converts any country-keyed result into a flat list of updates with a leading `Country Code`
- Kosovo (`XK`/`XKX`) lookups in `Updates`, which pycountry doesn't list
- Exact subdivision-code search in `search()`, e.g. `"FR-75"` no longer matches `FR-751` or fuzzy hits
- `check_for_updates()` sends `If-None-Match` and reuses the cached JSON on a 304
- Snapshot of the ISO website's change histories (`iso3166_updates_export/iso-obp-snapshot.json`, captured 2026-11-22), used by both extraction scripts when the website can't be read, so ISO-only updates (e.g. `TW` 2018-11-26, `MF` 2007-09-21) and ISO's wording are no longer lost
- Export script reports likely errors at the end of a run: updates missing compared to the current dataset, and codes listed as both deleted and added
- Updated demo notebook, `iso3166_updates_demo.ipynb`, covering the new data and functions, linked from the README and docs through Google Colab
- `UPDATES.MD` lists the 2026-08-26 updates to Indonesia (`ID`) and Nauru (`NR`)

### Changed
- `year()` also matches an update on its corrected date's year, like `date_range()`
- `search()` with `include_match_score=False` returns `{}` when nothing matches, and no longer prints
- `custom_update()` keeps a country's updates newest first, writes the file atomically and warns when changing the data file bundled with the package
- `check_for_updates(since_version=...)` raises `ValueError` when the version has no release tag, instead of reporting no updates; PyPI releases are now tagged
- Remarks are no longer added to the exports by default, use `--include_remarks_data` to add them
- New architecture diagram of the Cloud Run check-for-updates service, `gcp_architecture.svg`, replacing the outdated PNG
- Test badge uses the `build_test.yml` workflow URL limited to `main`; the README and docs dataset counts and `stats()` examples match the current data
- Docstrings of the new functions follow the package's docstring format
- TestPyPI and PyPI deploys only run when the package (`iso3166_updates/` or `pyproject.toml`) changed since the last release tag; commits that only touch the export scripts, tests, docs or workflows are still tested by `build_test.yml` but not deployed
- `gunicorn` 26.0.0 → 27.0.1 in the Cloud Run service (Dependabot #39)
- Export `selenium` minimum 4.46.0 → 4.55.0 (Dependabot #38)

### Fixed
- Selenium export test is skipped instead of failing when the ISO website serves its bot check
- Invalid `\s` escape sequence in the `remove_corrected_date` docstring
- Broken test badge link in `iso3166_updates/README.md`
- A Wikipedia page that can't be read or parsed no longer stops the export, that country is exported from the ISO data and listed at the end; the Cloud Run script no longer drops the country's ISO data with it
- `sys.getsizeof()` on an `Updates` instance raised `TypeError`; `__sizeof__` replaced by `size_mb`
- Unpadded numeric country codes, e.g `"4"` for Afghanistan, were rejected
- ISO website table cells keep the spaces between their nested elements
- Cloud Run checker: issue tables showed each value under the wrong column, every new update was listed twice, "last updated N months ago" left out whole years, the issue request had no timeout, the `iso3166-2` label was misspelt, a new date label was created on every run, and GitHub requests were unauthenticated when a token was set; a country with no ISO changes table broke its export
- README stated 33 ISO 3166-3 codes, the bundled dataset has 31
- `check_for_updates()` compared the local data with itself, so it never reported new updates
- `custom_update()` on an instance created with `country_code` overwrote the data file with only that country; it also now raises a clear error for a country not loaded
- `search()` — a trailing/empty term matched every record; updates matching several terms were returned multiple times
- `date_range()` with `sort_by_date` returned an unsorted dict when only one country matched; a list input was mutated
- `year()` silently ignored extra years combined with a range, `>` or `<` filter, now raises `ValueError`
- `stats()` `total_countries` counted countries with no updates; `stats()` and `change_type()` now share one set of change-type patterns, and `amendment` no longer matches "change"/"update"
- Cloud Run checker (`check_for_updates.py`): missing `google.cloud.storage` import; inverted `MONTH_RANGE` check; GitHub issue creation treated `201 Created` as failure and stopped after the first repo; empty `GITHUB_REPOS` posted to an invalid URL; archive folder creation failed on warm instances; `EXPORT_CSV`/`EXPORT_XML` `"0"` treated as true; date and response messages frozen at import; global updates object mutated across requests; Kosovo crashed issue creation
- Cloud Run `Dockerfile` pointed `CMD` at the wrong directory; now runs gunicorn as a non-root user
- `iso3166_updates_export/requirements.txt` invalid `selenium` version specifier
- Auto-update workflow version bump only replaces the exact version string
- Wikipedia extraction, following the corrections made to the wiki pages' Changes sections (export package and Cloud Run script):
  - Wikipedia requests now use a plain user-agent; the random browser ones were rejected with a 429 error
  - all updates tables of the Changes section are read, and none from later sections
  - malformed table rows no longer stop the export (`CZ`, `PE`)
  - an update split over 2 wiki tables is exported once (`NO`)
  - newsletter updates use the newsletter's own issue date and 1 link per newsletter; malformed codes (`CZ 110`), citations and inconsistent quotes are cleaned, and updates with no text are dropped
  - errors still on the wiki pages are corrected in `manual_updates`, each correction does nothing once its page is fixed
- Export script stops retrying the ISO website for every country once it returns a bot check
- CSV exports list each country's updates in date order
- Full exports include the empty `XK` object again, in alphabetical order
- Curly quote pairs are converted together, leaving no mixed quotes (`CG` 2014-10-29); transliteration marks are kept
- Known spelling, code and punctuation mistakes in the ISO's text are corrected by `fix_iso_typos` (19 updates, e.g. `BO`/`IR`/`KP`/`VE` 2024 "coma", `LA` 2016 and `MH` 2017 codes, `OM` 2015 "governate"), in the export package and Cloud Run script
- Corrections for `VN` 2011 (former codes), `GN` 2007 (second edition note moved to the description) and `GB` 2010 (ISO wording); citation links moved to the Source use https (`VA`)
- `tests/test_data_integrity.py` checks the dataset is in alphabetical order, has only paired straight quotes and that the CSV matches the JSON
- Cloud Run script lost the wiki text of several updates (e.g. `GB`, `FR`, `NO`, `IQ`); its wiki parsing functions are now identical to the export package's, enforced by `tests/test_wiki_extraction.py`
- A failed test run no longer releases to PyPI: the TestPyPI workflow now fails when the test workflow didn't succeed, and the PyPI workflow checks that the TestPyPI deploy job itself succeeded, not just that the TestPyPI run did (v1.9.0 was released after a failed test run)
- Parsing failed under pandas 3 with `ValueError: assignment destination is read-only`; the frame is copied after the row-wise `apply` in `parse_updates_table` and the Cloud Run copy
- Deploy workflows' `python-version: [3.10]` read by YAML as `3.1`
- The test matrix no longer cancels every other job when one fails (`fail-fast: false`)

### Removed
- Unused, outdated copy of `iso3166-3.json` in `iso3166_updates_export/`
- Outdated `gcp_architecture.png` and commented-out links to the old API architecture diagram
- India (`IN`) update dated 2024-11-11, listed by neither Wikipedia nor the ISO's change history (its text repeated the 2020-11-24 update), and the blank 2013-08-22 Saint Kitts and Nevis (`KN`) record; removed from `UPDATES.MD` too
- Unused code: `Updates._parse_date_issued()`, the Cloud Run copy of `merge_update_files()`, the commented-out `compare_updates_files()` and `anomaly_detection()` functions, other commented-out code and unused imports
- Unused requirements: `iso3166`, `typing-extensions`, `jsonschema`, `thefuzz`, `iso3166-updates`, `emoji-country-flag` and `lxml` from the export's requirements, `lxml` from the Cloud Run service's, `typing-extensions`, `iso3166-updates` and `lxml` from the tests' (which now list `pycountry`), and the unused Sphinx extensions from the docs'; the CI test jobs install `tests/requirements.txt`, and the Cloud Run and export READMEs list their actual requirements
- Manual overrides for wiki data that has since been corrected: `IN` and `TZ` in the export package, all of them in the Cloud Run script

### Security
- TestPyPI and PyPI deploys only follow a successful test run of a push to `main`, not of a pull request, and build the commit that was tested; TestPyPI actions pinned to commit SHAs
- Removed `--ignore-certificate-errors` from Chrome in both scrapers; `use_proxy` now defaults to `False` (random public proxies could tamper with scraped data)
- Removed the unused `OPENAI_API_KEY` secret from the auto-update workflow
- PyPI manual deploy now requires `confirm` to be `release`
- Cloud Run service deployed with `--no-allow-unauthenticated`
- GitHub issue body values are HTML-escaped

## [1.8.8] - 2026-07-20

### Fixed
- Fixed `iso3166_check_for_updates/requirements.txt` — the line `emoji-country-flag>=2.1.0,<3.0.0selenium` was missing a newline, making it an invalid version specifier that caused `pip install -r` to fail and silently dropped `selenium` as a dependency; split into two separate requirements
- Fixed `check_for_updates()` (Cloud Run entry point) — `latest_commit_date` could be referenced while unbound (`NameError`) when the GitHub commit lookup returned no commits; the lookup path was also incorrect (`iso3166-updates.json` rather than `iso3166_updates/iso3166-updates.json`), which is what caused the empty result. Corrected the path and added a `None` guard/default with an informative message
- Fixed `check_for_updates.py` — added a missing `import re`; `re` was previously only available by accident via a leaked `from iso3166_updates import *` star-import
- Fixed `Updates.date_range()` — a single record with an unparseable `Date Issued` value would raise an uncaught `ValueError` and abort the entire call; both the filter and the sort paths now skip malformed dates, consistent with `year()`, `last_updated` and `stats()`
- Fixed the `Iso31663` class docstring and `README.md` — the ISO 3166-3 code count was stated as **73**, but the bundled `iso3166-3.json` contains **31** formerly used codes; corrected both to 31
- Fixed `MANIFEST.in` — added `iso3166_updates/iso3166-3.json` and `iso3166_updates/py.typed`, which were not listed (only `iso3166-updates.json` was)

### Changed
- Added `__all__ = ["Updates", "AsyncUpdates", "Iso31663", "Map"]` to `iso3166_updates.py` so `from iso3166_updates import *` (as documented in the README) exports only the public classes and no longer leaks internal imports (`os`, `sys`, `re`, `json`, `copy`, `asyncio`, `requests`, `datetime`, `fuzz`, `countries`, `lru_cache`) into the caller's namespace
- Changed `Updates.stats()` — `most_updated_country` now computes `max(updates_per_country.values())` once instead of recomputing it for every country in a generator (O(n²) → O(n))

### Tests
- Added `import re` to `tests/test_iso3166_updates.py` (previously relied on the leaked star-import name)
- Updated mock patch targets in `tests/test_iso3166_updates.py` from `iso3166_updates.sys.stdout` to `iso3166_updates.iso3166_updates.sys.stdout` to reflect the new `__all__` (the package namespace no longer re-exports `sys`)
- Added `test_package_exports` — asserts `__all__` lists only the public classes and that internal imports are not leaked
- Added `test_date_range_malformed_date` — asserts `date_range()` skips records with an unparseable `Date Issued` (across both the unsorted and sorted code paths) instead of raising
- Strengthened `test_iso31663` — now asserts the bundled dataset contains exactly 31 entries rather than merely being non-empty

## [1.8.7] - 2026-05-18

### Added
- Added `_parse_date_issued(date_str)` private static method to the `Updates` class — centralises the parsing of raw `Date Issued` values (including the optional `(corrected YYYY-MM-DD)` parenthetical suffix) into a `datetime`; replaces duplicated inline `strptime` logic previously scattered across `year()` and other methods
- Added Python 3.13 trove classifier to `pyproject.toml`
- Expanded CI `build_test` Python version matrix from `["3.10", "3.11"]` to `["3.9", "3.10", "3.11", "3.12"]` to match the declared support range

### Fixed
- Fixed `custom_update()` — `elif` chain for adding default values to optional fields (`Description of Change`, `Source`) in a `custom_update_object` meant that if both were absent only `Description of Change` was populated, causing a `KeyError` on `Source` when building the final record; changed both `elif` to `if` so each field is checked and defaulted independently
- Fixed `custom_update()` — when adding an update to a country that currently has zero existing entries, the `for` loop never executed so `new_update_object` was never set to `True` and the new record was silently dropped; the update record is now pre-built and flagged for insertion before the loop, with the loop used solely for duplicate detection
- Fixed `custom_update()` — loop-scoped `new_update_object` and `delete_object_found` flags were re-initialised on every iteration; both are now initialised once before the loop
- Fixed `_parse_year_filter()` — regex `^1[0-9]{3}$|^2[0-9]{3}$` accepted any year from 1000–2999; added `int(y) < 1996` check after the regex so years before 1996 raise `ValueError`, consistent with the docstring and test assertions
- Fixed `search()` — `likeness_score=0` was accepted by the guard `not (0 <= likeness_score <= 100)` but documented and tested as invalid (range is 1–100); changed bound to `not (1 <= likeness_score <= 100)`
- Fixed `search()` — list comprehension `[item.pop("Match Score", None) for item in search_results]` used for its side effects; replaced with a plain `for` loop
- Fixed `custom_update()` — calling `iso.custom_update("FR")` with no `custom_update_object` and no `change`/`date_issued` would silently add an empty record; added an upfront `ValueError` when `delete=False` and neither source of update data is provided
- Fixed `convert_to_alpha2()` docstring — `Returns` section referenced the removed `iso3166` package (`iso3166.countries_by_alpha3[alpha3_code].alpha2`); updated to reference `pycountry`
- Fixed `date_range()` — removed dead commented-out line `# if (start_date <= corrected_date.strftime("%Y-%m-%d") <= end_date):`
- Fixed `AsyncUpdates.check_for_updates()` — replaced deprecated `asyncio.get_event_loop().run_in_executor()` with `asyncio.to_thread()`; updated class docstring to match
- Fixed `Updates` class docstring — stale counts ("249 country's", "911 individual published updates") updated to reflect current dataset; stale entry removed
- Fixed `stats()` docstring — hardcoded example values (`'total_updates': 911`, `'last_updated': '2025-07-22'`) replaced with approximate placeholders to avoid staleness
- Fixed `test_updates_search_fuzzy` test #1 — `assertNotIn("Match Score", entry)` where `entry` was a `list` always passed vacuously; now correctly iterates into each update dict in the list
- Fixed `test_check_for_updates` — test made one or two live HTTP requests on every run; `requests.get` is now patched with `unittest.mock.MagicMock` so the test is fast, deterministic, and network-independent
- Fixed `test_updates_alpha`, `test_updates_year`, `test_updates_search`, `test_updates_date_range`, `test_custom_updates`, `test_change_type` — multiple calls inside single `with self.assertRaises()` blocks meant only the first call was ever exercised; each case now has its own `assertRaises` context
- Fixed `test_updates_date_range` — `test_error_date_range1` (`"2019-08-16"`) and `test_error_date_range2` (`"05-10-2008"`) were incorrectly asserted as `ValueError` cases; single-date and DD-MM-YYYY inputs are valid per the implementation and are now tested as such
- Corrected the version of `pycountry` used as a dependency
- Security issue with current version of requests library, version bumped to `2.33.0`
- Removed the legacy `iso3166` package from `pyproject.toml`; superseded by `pycountry`


## [1.8.6] - 2026-05-11

### Added
- Added `last_updated` property to the `Updates` class — returns the most recent `Date Issued` value across the entire dataset as a `YYYY-MM-DD` string, removing the need to manually maintain "last updated" dates in documentation
- Added `change_type(change_type)` method to the `Updates` class — filters the dataset by the structural type of change using keyword matching on the `Change` and `Description of Change` fields; supported types are `addition`, `deletion`, `correction`, and `amendment`; a comma-separated list of multiple types is also accepted (e.g. `"correction,amendment"`)
- Added `save_to_file(filepath)` method to the `Updates` class — writes the current in-memory dataset (including any `custom_update` changes) to a JSON file at the specified path, enabling persistence of custom updates across Python sessions; raises `TypeError` on a non-string path and `OSError` when the target directory does not exist
- Added `since_date` and `since_version` optional parameters to `check_for_updates()` — `since_date` (ISO 8601 `YYYY-MM-DD`) filters the diff to records published on or after that date; `since_version` (e.g. `"1.8.0"`) fetches the versioned JSON from the GitHub releases baseline and diffs against it; both raise `ValueError` on an invalid format
- Changed `check_for_updates()` return type from `None` to a structured `dict` with keys `updates_found` (bool), `total_updates` (int), `total_countries` (int), and `updates` (dict of new/changed records keyed by alpha-2 code)
- Added `AsyncUpdates` class — async-compatible wrapper around `Updates`; all synchronous properties and dunder methods are transparently proxied; `check_for_updates()` is an `async def` that executes the underlying blocking call in a thread-pool executor via `asyncio.get_event_loop().run_in_executor()`
- Added `Iso31663` class — read-only access to ISO 3166-3 formerly used country codes; loads the bundled `iso3166-3.json` data file on first use (cached); supports `__getitem__` by alpha-4 code (e.g. `iso3["DDDE"]`), `__contains__`, `__len__`, and an `.all` property; raises `ValueError` for unknown codes
- Added bundled `iso3166-3.json` data file to the `iso3166_updates/` package — 33 entries covering formerly used codes such as `DDDE` (German Democratic Republic), `YUCS` (Yugoslavia), `SUHH` (USSR), `CSHH` (Czechoslovakia), and `ZRCD` (Zaire), each with `Name`, `Former_Alpha2`, `Former_Alpha3`, `Withdrawal_Date`, `Current_Codes`, and `Remarks` fields
- Added `stats()` method to the `Updates` class (and `AsyncUpdates` proxy) — returns a high-level summary `dict` of the dataset with keys `total_updates` (int), `total_countries` (int), `year_range` (list), `most_updated_country` (str alpha-2), `most_common_change_type` (str), and `last_updated` (str); useful for data quality checks and dashboard widgets
- Added `asyncio` import to support the new `AsyncUpdates` class

### Fixed
- Fixed README "Staying up to date" section date being stale (`May 2025`) — now consistent with the "Last Updated" header (`August 2025`); the date is auto-populated programmatically via `iso.last_updated`
- Fixed ReadTheDocs version mismatch — `docs/conf.py` `release` was set to `1.8.2`; updated to `1.8.7` so the published documentation version reflects the current package release
- Fixed README `### Attributes` section header mislabelling `sortBy`, `likeness`, and `excludeMatchScore` as data attributes — these are query string parameters and are now listed only under the `### Query String Parameters` section; the `### Attributes` section now correctly describes the four data fields (`Change`, `Description of Change`, `Date Issued`, `Source`) only, and the stale `Date Issue` typo is corrected to `Date Issued`
- Fixed fragile URL encoding for the `<>` year exclusion syntax — `README.md` and `docs/api.rst` now document that `<` and `>` must be percent-encoded as `%3C` and `%3E` in HTTP clients that perform automatic URL encoding (e.g. `/api/year/%3C%3E2020`), and show the recommended approach of passing the value as a query string parameter

### Changed
- Renamed `search()` parameter `exclude_match_score` (default `False`) to `include_match_score` (default `True`) — positive-verb naming makes boolean logic clearer; old `exclude_match_score=True` is equivalent to new `include_match_score=False`; behaviour is identical: default returns a list sorted by descending match score, `False` returns a dict sorted alphabetically by country code
- Documented the HTTP retry/backoff policy in `iso3166_updates_export/get_updates_data.py` `get_session_with_retries()` — the docstring now states the policy explicitly: up to 5 total attempts with a backoff factor of 2 s (waits: 2 s, 4 s, 8 s, 16 s) on status codes 429, 500, 502, 503, 504; after the 5th failure the last exception is re-raised

### Removed
- Removed `rss(n=50)` method from the `Updates` class and its `AsyncUpdates` proxy — along with the `email.utils.format_datetime` and `xml.etree.ElementTree` imports that were introduced solely to support it

## [1.8.2] - 2026-05-16

### Added
- Added four new test cases to `tests/test_export_updates_parse_updates_data.py`: `test_parse_updates_table_tbd_swap` (verifies `(TBD).` Change rows are swapped with `Description of Change`), `test_parse_updates_table_source_normalization` (verifies empty source fields are replaced with the OBP URL for the given alpha code), `test_parse_updates_table_missing_optional_columns` (verifies missing `Change`, `Description of Change`, and `Source` columns are added with empty values), and `test_parse_remarks_table_partial_remarks` (verifies only the populated remark parts are set when fewer than four are present)

### Fixed
- Fixed `utils.py` `table_to_array()` link filter — previously only excluded internal wiki-relative links (`/wiki/...`); now also excludes protocol-relative Wikipedia article links (`//en.wikipedia.org/wiki/...`) which were being incorrectly appended to `Change` field values
- Fixed `get_updates_df_selenium()` in `get_updates_data.py` — double-quote characters (`"`) in scraped `Change` field values are now normalised to single quotes (`'`), consistent with the existing behaviour in the wiki scraping path in `utils.py`
- Fixed 76 entries in `iso3166-updates.json` where `Change` or `Description of Change` values contained trailing Wikipedia article links (`- //en.wikipedia.org/wiki/...`) that were included by the previous unpatched link filter

### Changed
- Lowercased all attribute names in `iso3166_updates_export/iso3166-3.json` — `Name` → `name`, `Former_Alpha2` → `former_alpha2`, `Former_Alpha3` → `former_alpha3`, `Withdrawal_Date` → `withdrawal_date`, `Current_Codes` → `current_codes`, `Remarks` → `remarks`
- `search()` with `include_match_score=False` now returns a dict where each country code maps to a **list** of matching update objects; previously a single dict object was returned per country, which silently discarded all but one result when a country had multiple matches for the search term

## [1.8.6] - 2026-03-25

### Added
- Added module-level `_load_updates_json` function with `@lru_cache` to cache the ISO 3166 updates JSON on first load, reducing repeated disk I/O when multiple `Updates` instances are created in long-running services
- Added `py.typed` PEP 561 marker file to `iso3166_updates/` package, enabling downstream type checkers to recognise the package as typed
- Added `pytest-cov` to dev dependencies in `pyproject.toml` and updated CI workflow to run tests with `--cov=iso3166_updates` coverage reporting
- Added Codecov upload step (`codecov/codecov-action@v4`) to the build and test workflow
- Added `Programming Language :: Python :: 3.9` to PyPI trove classifiers in `pyproject.toml`
- Added date validation to `custom_update` — the `date_issued` parameter and the `Date Issued` field of `custom_update_object` are now validated via `convert_date_format`, raising a `ValueError` on an unrecognised format
- Added `Note` section to `year()`, `date_range()`, and `search()` docstrings clarifying that results are scoped to the initialised `country_code` when that parameter was set at construction
- Added threading and parallelism to the export pipeline, allowing multiple country codes to be processed concurrently to reduce overall export time
- Added `macos-latest` to the OS matrix in the `build_test` CI workflow, expanding test coverage across platforms
- Added `.github/dependabot.yml` with weekly automated dependency updates for both `pip` and `github-actions` ecosystems
- Added fuzzy search parametrised tests (`test_updates_search_fuzzy`) covering `exclude_match_score` return types, `likeness_score` boundary behaviour, multi-term queries, country-scoped searches, and `ValueError` on out-of-range scores
- Added pip dependency caching (`actions/cache@v4`) to both the `build_test` and `security_check` jobs in the CI workflow

### Fixed
- Removed unreachable `except FileNotFoundError` branch in `__init__` — the preceding `os.path.isfile()` guard already raises before the `open()` call, making the `FileNotFoundError` handler dead code
- Removed commented-out dead code `# self.all = Map(self.all)` from `__init__`
- Fixed `delete`, `save_new` parameters of `custom_update` defaulting to integer `0` instead of `False`; fixed `exclude_match_score` parameter of `search` likewise — all bool parameters now default to `False`
- Added `_load_updates_json.cache_clear()` call after `custom_update` writes back to the original JSON file, ensuring subsequent instantiations reload the updated data rather than serving stale cached content
- Fixed mutable default argument bug in `custom_update`: `custom_update_object` parameter now defaults to `None` and is set to `{}` inside the function body, preventing unintended state sharing across calls
- Fixed unnecessary `list(self.all.keys())` conversion in `__getitem__` replaced with direct `in self.all` membership test, eliminating an O(n) allocation
- Fixed missing error guard in `year()` date parsing: a `try/except ValueError` now wraps the `datetime.strptime` calls so malformed `Date Issued` values are skipped gracefully rather than raising an unhandled exception
- Fixed `--no-sandbox` Chrome flag in `driver.py` being set unconditionally; it is now gated behind `os.getenv('CI')` so it only applies in containerised/CI environments
- Fixed `Map.__getattr__` silently returning `None` for missing attributes; it now raises `AttributeError` with a descriptive message, matching standard Python dict-subclass behaviour
- Fixed `convert_date_format()` docstring `Returns` description which incorrectly stated the function returned a formatted `YYYY-MM-DD` string; it returns a `datetime` object
- Fixed `auto_update_iso3166_updates.yml`: removed pinned `chromedriver-version: '125.0.6422.60'` so the action auto-detects the correct version matching the runner's Chrome installation
- Fixed `auto_update_iso3166_updates.yml`: `OPENAI_API_KEY` was not passed into the export step environment, causing a hard `ValueError` at runtime; it is now injected via `env: OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}`
- Fixed `auto_update_iso3166_updates.yml`: PR body referenced wrong workflow filename (`auto_update_iso3166.yml`); corrected to `auto_update_iso3166_updates.yml`
- Fixed `auto_update_iso3166_updates.yml`: updated JSON was being copied to `tests/iso3166-updates.json` (non-existent path); corrected target to `tests/test-iso3166-updates.json`
- Fixed broken variable references `input_country_name` → `input_name` in `docs/api.rst` `country_name` code examples; also corrected the Uganda variable assignment from `seychelles_updates_data` to `uganda_updates_data`
- Removed dead `include_remarks_data` parameter from `get_updates_df_selenium()` signature and docstring

### Changed
- Removed `selenium`, `chromedriver`, and `beautifulsoup` from PyPI keywords in `pyproject.toml` — these are implementation details of the export scripts and misleading for users of the installable `iso3166-updates` package
- Updated `actions/setup-python` from `v3` to `v5` in both the `build_test` and `security_check` jobs in the CI workflow
- Moved `CHANGELOG.md` from `.github/workflows/` to the repository root, its conventional location
- Added clarifying comment to `deploy_pypi.yml` trigger confirming the workflow is not triggered by direct pushes to `main`
- Refactored `auto_update_iso3166_updates.yml` country-code union from `sorted(set(list(...) + list(...)))` to `sorted(new_data.keys() | existing_data.keys())`, eliminating redundant allocations
- Enabled `--save_each_iteration` flag in `auto_update_iso3166_updates.yml` export step so partial results are persisted per country during long-running exports
- Removed `python-dateutil` from `pyproject.toml` dependencies as it is not used by the package
- Removed `iso3166` and `python-dateutil` from the main `README.md` requirements section; added `pycountry` which is the actual reverse-lookup dependency
- Deleted `iso3166_updates_export/remove_duplicates.py` — the file contained only commented-out draft code; the live `remove_duplicates` function lives in `utils.py`
- Pruned `TODO.md` to only the three remaining open items, removing hundreds of completed historical tasks

## [1.8.5] - 2025-08-01

### Added
- Added utilities function that exports input JSON to csv and xml
- Added new updates object for Bahamas: 2025-07-22. Total updates counter incremented and unit tests updated to incorporate new data
- Added iso3166-updates CSV and XML to main repo dir
- Added Vercel webhook to the workflow, this redeploys the API vercel app once new version of the software released from this repo
- Added version, cache and openapi endpoints to API
- Added additional verbose flags to several of the get functions to display useful logging info when exporting info

### Fixed
- Fixed recursive backoff
- Updated a few source url entries in data object from http -> https


## [1.8.0 - 1.8.4] - 2025-05-01

### Added
- New function in Updates class that checks for any new updates to the updates object, comparing against the current version installed and outputting the difference between the two if any are found. 
- New function in Updates class that allows you to search for updates via country name
- Added iso3166-updates-export directory which is a dedicated folder with all the files/modules/scripts for exporting all the ISO 3166 updates. Previously they were in a single script that was growing to 1000+ lines
- Added unit test that validates each source URL in updates object
- Added custom updates function to software that allows for a custom update to be appended to a country's list of Updates
- Search functionality within the software that allows you to search for any updates using country/subdivision name or subdivision code
- Incorporated the Python package fake-useragent which is a database of user agents to pass into chromedriver, allows for a larger selection of user agents
- Added additional column conversions to the correct_columns function e.g Publication -> Source, Changes made -> Changes
- Added functionality to main export script as well as main software script where you can exclude data for an input year/list of years
- Added unit tests that test the JSON schema of the updates output
- thefuzz Python package added to pyproject dependencies 
- In packaged software, you can now search for updates based on publication date, via a date range, inclusive, e.g "2011-11-09,2013-01-09", if only one date passed in then all updates from that specific date will be gotten
- Additional parameter for Updates class, user can now input a custom filepath to the updates JSON object
- Added new parameter to the custom_update function in Updates class to not overwrite original object with new changes
- Added a parameter in the export scripts: save_each_iteration. After each iteration of country updates data being exported, the individual country data is exported to JSON/CSV. This was created after experiencing Selenium crashing and the export progress being lost
- Additional utility function to export directory that iterates over updates objects and finds objects that are duplicate or nearly duplicates
- Search endpoint added to API, allowing you to search for specific keywords in update objects
- Added unit test that tests the individual total number of updates per country
- Added use_wiki bool parameter to main export pipeline function allowing user to just export the ISO page data by setting this to False
- Temporary manual updates function for get_script that temporary and manually makes changes to the output because of data source errors
- Added auxiliary function in some test instances that parse the original and corrected dates
- In the search function, if a date is explicitly input as the search term, the date issued column is also added to search space
- Added sort_by_date parameter to date_range function that allows you to sort the output of the function by date, latest first
- Added exclude_match_score parameter to search function which excludes the % match the updates are to the search terms. If not excluded a list of results returned, otherwise a dict is returned
- Added export to XML functionality, unit tests added
- Date range functionality added to export pipeline, allowing user to export updates from a specified date range
- __repr__ function added to iso3166-updates class
- Added patching to several unit test cases, suppressing any print statements that are generated from the module being tested. Patch code only required in one test module as its impact is global
- In software package in date_range function, an additional parameter allows you to sort by date descending or ascending
- Latest version of accompanying API pushed & unit tests added to /tests folder
- In extract updates script, optional proxy functionality added to wiki and ISO scraping functions to help avoid 429 errors and timeout errors
- Added country flag emoji to country name + country code in tqdm loop in extraction process
- Added empty XK updates object
- Added scheduled CRON workflow that exports the updates data on a schedule and exports to Google Drive, aimed at alleviating timeouts and errors when exporting all the updates data
- Added additional header to Selenium call

### Changed
- Class name changed from ISO3166_Updates to Updates
- Changed Edition/Newsletter attribute to Source
- Changed Code/Subdivision attribute to Change
- All alpha country codes are passed through convert_to_alpha function rather than just alpha-3 and numeric, for validation 
- The correct_columns in the get script was rewritten to remove redundancy and ensure consistency
- Export JSON and export CSV functionality now input into the same function with an input parameter er that specifies if its exporting csv or json
- Alpha codes range parameter alpha_codes_from_to changed to alpha_codes_range
- Remarks parsing function refactored to remove redundancy
- Any auxiliary function used in the get scripts moved to outside the functions for reusability and readability 
- Reformatted some of the auxiliary function in parse_updates_data script
- When exporting updates data, if Change attribute empty but Desc of Change not then swap the values such that Change is populated
- In the get script pipeline, the wiki parsing function no longer exports the Corrected Date Issued column, this is dropped before being returned
- The functionality that filters out input year/year ranges etc has been moved to a separate utilities function, rather than being in the parse functions
- For the export functionalities, they have been split up into individual modules/scripts, the unit tests have also been split up into their own test instances 
- Auxiliary function that removed any double spacing from a row/string now updated to remove any instances of multiple spaces in string
- Months function in software, to get the updates over the past number of months, removed in place of the date range function which gets the updates over a specified date range
- Any exported updates with no data, exported as [] instead of {}
- Any instances of findNext in BS4 changed to find_next to avoid deprecation error
- When calling the len() function on an object of the Updates class, it should return the number of individual updates objects not the number of country objects
- Made addition of the remarks data on the ISO pages optional with a parameter, by default they are added
- Functionality to convert date format into YYYY-MM-DD format moved to its own static method function
- Likeness score for search changed from float to an int between 1 and 100
- check-for-updates microservice updated with latest version of code 
- Updated alpha code error messages in software
- In check-for-updates script, if bucket doesn't exist, it is created
- Update api docs to include /country_name
- Removed the circleci Ci/CD
- Instead of creating a Selenium Chromedriver instance at each country code iteration, create instance once and pass into get_updates_df_selenium function

### Fixed
- Errors when running the get_updates script from the cmd line/terminal
- In get script when parsing the wiki page of the country's updates, the Changes section can be wrapped in a "span", "h2" or "h3", code changed to fix any errors with differing elements
- Error when renaming/reformating the column names in the correct_cols function of the get script, reordered them such that they don't override each other
- Error with citations/reference links on the wiki pages not being parsed correctly and just the html selector name being exported
- Typing hints for some functions were incorrect type 
- During testing all exported files should be exported to a folder within tests dir, not within main dir 
- Error when concatenating multiple Changes Section, the rows became out of order in terms of Date Issued column, need to resort after concatenation
- Error with some changes data exporting with "Changes" attribute empty and "Desc of Change" populated, it should be the other way around
- Some column names not being changed in correct_columns function, causing errors downstream in pipeline
- Any functions that accept a year input parameter would accept strings with multiple symbols in them e.g ">2009-2010<>" would be accepted with ">" symbol taking priority, an error is now raised if a similar input
- Error in export function where duplicate updates objects were being exported, they weren't being caught because the "corrected" date made it seem unique but the Change/Desc of change were the same
- In custom_update function in software, multiple duplicates of the new update being added to object
- In exported wiki updates table, newline/breakpoints replaced with full stops
- Better error handing in iso3166-updates module
- Issue with single & double quotes being excluded in the change text export
- Issue with the remarks info from the ISO page not being correctly added to all the attribute values
- Small fixes and changes to workflows
- Updates count total updated to 910
- Workflow throwing error when linting, bandit and or coverage checks executed on multiple versions
- Dependabot software upgrades
- Small fix to search pattern regex in search functionality
- Incorrect URL in check_for_updates function
- In the date_range function, when the sort_by parameter is set but there is only one output object, the correct object format is returned
- For multiple endpoints, if there was a trailing or leading comma in the input parameter, an error would be returned, this comma is now just removed 
- Several fixes to Dockerfile & scripts in check-for-updates app
- Small fix for issue with double spacing before some data in Change attribute " ." - utils function updated
- Layout fix for check-for-updates function 
- Fixed several module import errors when calling scripts from main dir
- Error raised when an invalid likeness score is input into the search function

## [1.7.1] - 2024-05-01


### Added 
- New version of updates JSON and CSV files exported with newly reordered attributes
- Added Chromedriver installation to workflow so the Selenium elements in get_all_iso3166_updates script can be tested
- Add export CSV functionality in check-for-updates code


### Changed
- Changed order of attributes per updates object. New order: Code/Subdivision change, Description of change, Date issued, Edition/Newsletter
- Transitioned to f strings
- Removed get_all_iso3166_update shell script which was previously used to pull all updates but no longer needed
- Upgrade checkout actions in workflows from @v3 to @v4


### Fixed
- Country output keys not in alphabetical order after exporting in get_all_iso3166_updates script
- In check-for-updates workflow, create, call and delete Cloud run app
- Fixed authentication issue in check-for-updates workflow


## [1.7.0] - 2024-04-01


### Added
- All new updates from 2024 added to updates object
- Added total number of updates currently in object to README and comments
- Added tqdm loop to get_all_iso3166_updates script to keep track of progress
- Additional error messages and success messages for some functionalities in check-for-updates code
- When exporting all data using get_all_iso3166_updates script, added the country name as well as its alpha-2 code to the print export
- In check-for-updates code, programmatically get the last updated date of the updates object on the repo, print out to logs
- Software and API can now accept a month range to search for e.g updates published from the last 12-36 months etc


### Changed
- Changed authentication method for using GCP in Github workflow
- Raise error if invalid alpha code input rather than just skipping and returning all data


### Fixed
- In get_all_iso3166_updates script, some country's ISO pages weren't being parsed and scraped by Chromedriver correctly, repositioned the recursive loop so that the page's html is pulled and after 3 failed attempts will raise error
- Error in check-for-updates for year parameter not being evaluated correctly, changed if year!=[] to if year!=['']
- Coverage report not working/uploading correctly
- Rewording on some function docstrings 
- Spell check on code
- Add platform module to software and unit tests so they can be run on Windows as well as Mac/Linux
- TestPyPI and PyPI workflows were executed even if the test workflow failed


## [1.6.0] - 2023-12-01


### Added
- In get_all_iso3166_updates script, added any "remarks" listed in the summary table on a country's ISO page, these are added to the "Description of change" attribute for each subdivision, if applicable
- All new updates from 2023 added to updates object
- Software and API can now accept a number of months to get the published updated from, e.g get all updates from the past 24 months etc
- Add support for other ISO 3166-1 alpha codes in functions that take alpha codes as input, including alpha-2, alpha-3 and numeric


### Changed
- Moved from using setup.py to pyproject.toml for software package distribution
- Reordered jobs in github workflow file
- Append OBP (Online Browsing Platform) URL for country's ISO page to Edition/Newsletter attribute
- Validate that all current updates object have some form of update change listed in attributes, else remove
- In check-for-updates return any missing data in general and not just missing data within the specified month/date range

### Fixed
- When inputting year range parameter, add extra validation such that the lesser number is on the left hand side of the '-' so that error not thrown
- Incorrect output JSON and CSV file names when duplicate alpha code input as parameter e.g python get_all_iso3166_updates.py --alpha=AD,AD, would export iso3166-updates-AD,AD.json rather than iso3166-updates-AD.json
- Runtime Error when occasionally running Selenium, added a recursive element to it such that the Selenium code is retried up to 3 times before an error is thrown
- Bug fix on year parameter for ISO3166_Updates class
- Drop rows of updates object if "Description of Change" and "Code/Subdivision Change" are duplicate
- When searching for an update by a year, some updates that had a "corrected" publication date weren't being returned
- For each attribute value in object, any double spacing removed

<!-- ## v1.5.0 - Dec 2023


### Added 
- Add paths-ignore to github workflow


### Changed
- Change "Description of change in newsletter" -> "Description of change" in updates object
- More info added to each error message


### Fixed
- When inputting less than year parameter, the year input itself should not be included in the output, only updates that are less than year -->

<!-- ## v1.4.5 - Oct 2023

### Added

### Changed

### Fixed -->

<!-- .. Latest Version: **1.6.1**.
.. ******
.. v1.6.1
.. ******
.. * Updating class instance encapsulation structure
.. * Update API index file class import
.. * Update package dependencies
.. * Update software and API docs to reflect new class import structure
.. * Update workflow actions to have validation that previous workflow created

.. ******
.. v1.6.0
.. ******
.. * Add readthedocs documentation
.. * Add remarks from ISO page to each update's description, if applicable
.. * Add tqdm loop in get_all script
.. * Adding demo, medium article and documentation links to readme
.. * Update library requirements
.. * Update workflow timeouts

.. ******
.. v1.5.0
.. ******
.. * Add UPDATES.md file that keeps track of all the ISO 3166 updates 
.. * Adding additional env vars (EXPORT, CREATE_ISSUE) to check_for_updates functionality
.. * Add OBP link to each update description
.. * Update usage examples in comments and readme's
.. * Update software package description
.. * Add additional unit tests for software and API
.. * Fix gcloud error in check_for_updates.yml workflow
.. * Rerun get_all script with latest data

.. ******
.. v1.4.5
.. ******
.. * Add API frontend with documentation and description about software & API
.. * Update check_for_updates functionality with archive folder create_issue functionality
.. * https://github.com/amckenna41/iso3166-updates/commit/2c5f6d0dc33939d7401efc27e725fedbad2ab27d#diff-28bf033b5cb718463e74964422b5de9a0ab07436c3a765363e7c6ceb8a421e8b -->