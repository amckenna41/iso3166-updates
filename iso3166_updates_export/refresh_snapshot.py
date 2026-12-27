"""
Refresh iso-obp-snapshot.json from country pages saved by hand from the ISO Online Browsing Platform (OBP).

The OBP is behind a bot check, so the export can't always read it and falls back to this snapshot.
To refresh it, open each country's page in a browser (https://www.iso.org/obp/ui/#iso:code:3166:FR),
wait for the "Change history of country code" table to load, save the page as HTML, then run:

    python3 iso3166_updates_export/refresh_snapshot.py capture/FR.html capture/DE.html
    python3 iso3166_updates_export/refresh_snapshot.py capture/*.html --dry-run

Each saved country's rows replace that country's rows in the snapshot, the other countries are kept.
Name each file after its alpha-2 code (FR.html), or keep the browser's "saved from url" comment in it.
"""
import argparse
import json
import os
import re
import sys
from datetime import date
from bs4 import BeautifulSoup

#adding previous dir to sys path so script can be called from main dir or iso3166_updates_export dir
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from iso3166_updates_export.get_updates_data import parse_obp_change_history

SNAPSHOT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iso-obp-snapshot.json")

def country_code(filepath: str, html: str) -> str:
    """
    Get the alpha-2 code of the country a saved ISO OBP page is for, from the file name (e.g
    FR.html) or, failing that, from the "saved from url" comment the browser adds to the page.

    Parameters
    ==========
    :filepath: str
        path to the saved OBP country page.
    :html: str
        HTML contents of the saved page.

    Returns
    =======
    :code: str
        2 letter ISO 3166-1 alpha-2 country code of the page.

    Raises
    ======
    ValueError:
        If the country can't be found from the file name or the page's "saved from url" comment.
    """
    stem = os.path.splitext(os.path.basename(filepath))[0].upper()
    if re.fullmatch(r"[A-Z]{2}", stem):
        return stem
    saved_from = re.search(r"saved from url=\(\d+\)\S*iso:code:3166:([A-Z]{2})", html)
    if saved_from:
        return saved_from[1]
    raise ValueError(f"Can't tell which country {filepath} is, name the file after its alpha-2 code e.g FR.html.")

def snapshot_rows(html: str) -> list | None:
    """
    Get a saved ISO OBP page's "Change history of country code" table as snapshot rows of
    [date, text]. The final full stop is removed from each text, matching the rest of the
    snapshot.

    Parameters
    ==========
    :html: str
        HTML contents of the saved OBP country page.

    Returns
    =======
    :rows: list | None
        list of [date, text] rows, or None if the page has no change history table.
    """
    change_history = parse_obp_change_history(BeautifulSoup(html, "html.parser"))
    if change_history is None:
        return None
    return [[date_issued, text.rstrip(".")] for date_issued, text in change_history]

def dump_snapshot(snapshot: dict) -> str:
    """
    Convert the snapshot to JSON with one row per line, the layout iso-obp-snapshot.json is
    kept in, so a refresh only shows the changed rows in a git diff.

    Parameters
    ==========
    :snapshot: dict
        snapshot object, with its "captured" date, optional "refreshed" dates and "updates"
        rows keyed by alpha-2 code.

    Returns
    =======
    :snapshot_json: str
        snapshot as a JSON string, ready to be written to iso-obp-snapshot.json.
    """
    countries = []
    for code, rows in snapshot["updates"].items():
        lines = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows)
        countries.append(f"{json.dumps(code)}: [\n{lines}\n]" if rows else f"{json.dumps(code)}: []")
    header = ",\n".join(f"{json.dumps(key)}: {json.dumps(value, ensure_ascii=False, sort_keys=True)}" for key, value in snapshot.items() if key != "updates")
    return "{\n" + header + ',\n"updates": {\n' + ",\n".join(countries) + "\n}\n}\n"

def refresh(filepaths: list, snapshot: dict, refreshed_on: str) -> list:
    """
    Replace each saved country's rows in the snapshot with the rows from its saved ISO OBP
    page, and record the date it was refreshed. The other countries' rows are kept. A page
    saved before its table loaded is skipped, so it can't wipe a country's rows.

    Parameters
    ==========
    :filepaths: list
        paths to the saved OBP country pages, e.g ["capture/FR.html", "capture/DE.html"].
    :snapshot: dict
        snapshot object loaded from iso-obp-snapshot.json, edited in place.
    :refreshed_on: str
        date of the refresh in YYYY-MM-DD format, recorded per country under "refreshed".

    Returns
    =======
    :summary: list
        summary lines per page: the number of rows, the new or changed rows and the rows no
        longer listed, or why the page was skipped.

    Raises
    ======
    ValueError:
        If the country of a saved page can't be found.
    """
    summary = []
    for filepath in filepaths:
        with open(filepath, encoding="utf-8") as f:
            html = f.read()
        code = country_code(filepath, html)
        rows = snapshot_rows(html)
        #a page saved before its table loaded would wipe the country's rows, so it's skipped
        if not rows:
            summary.append(f"{code}: no change history table in {filepath}, skipped (save the page once the table has loaded)")
            continue
        old_rows = snapshot["updates"].get(code, [])
        added = [row for row in rows if row not in old_rows]
        removed = [row for row in old_rows if row not in rows]
        snapshot["updates"][code] = rows
        snapshot.setdefault("refreshed", {})[code] = refreshed_on
        summary.append(f"{code}: {len(rows)} rows, {len(added)} new or changed, {len(removed)} no longer listed")
        summary.extend(f"    + {row[0]} {row[1]}" for row in added)
        summary.extend(f"    - {row[0]} {row[1]}" for row in removed)
    snapshot["updates"] = dict(sorted(snapshot["updates"].items()))
    return summary

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Refresh iso-obp-snapshot.json from OBP country pages saved as HTML.")
    parser.add_argument("pages", nargs="+", help="saved OBP country pages, e.g capture/FR.html.")
    parser.add_argument("--dry-run", action="store_true", help="print the changes without writing the snapshot.")
    args = parser.parse_args()

    with open(SNAPSHOT_PATH, encoding="utf-8") as f:
        snapshot = json.load(f)
    print("\n".join(refresh(args.pages, snapshot, date.today().isoformat())))
    if not args.dry_run:
        with open(SNAPSHOT_PATH, "w", encoding="utf-8") as f:
            f.write(dump_snapshot(snapshot))
        print(f"Snapshot written to {SNAPSHOT_PATH}.")
