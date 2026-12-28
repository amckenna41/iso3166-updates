import json
import csv
import os
import re
import unittest
import xml.etree.ElementTree as ET
from iso3166_check_for_updates.get_all_iso3166_updates import normalise_update, NEWSLETTERS
unittest.TestLoader.sortTestMethodsUsing = None

#path to repository root, tests are run from the repo root by default
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#all data exports carrying the same updates records
JSON_DATA_FILEPATHS = [
    os.path.join(REPO_ROOT, "iso3166_updates", "iso3166-updates.json"),
    os.path.join(REPO_ROOT, "tests", "test-iso3166-updates.json")
]
CSV_DATA_FILEPATH = os.path.join(REPO_ROOT, "iso3166_updates_export", "export_files", "iso3166-updates.csv")
XML_DATA_FILEPATH = os.path.join(REPO_ROOT, "iso3166_updates_export", "export_files", "iso3166-updates.xml")

#regex to extract the ISO 3166-1 alpha-2 code embedded in an ISO OBP source URL,
#non-OBP sources (newsletters/archive links) carry no country code and are skipped
OBP_URL_CODE = re.compile(r"iso:code:3166:([A-Z]{2})")

#the Unicode hyphen/dash family that the ISO OBP renders subdivision codes with,
#e.g U+2010 "‐" (MH‐ALK instead of MH-ALK), which breaks any downstream matching
#on the subdivision codes (XX-YY)
UNICODE_HYPHEN_CHARACTERS = "\u2010\u2011\u2012\u2013\u2014\u2212\uFE63\uFF0D"

#update attributes that can carry subdivision codes/source URLs
TEXT_ATTRIBUTES = ("Change", "Description of Change", "Source")

class ISO3166_Updates_Data_Integrity_Tests(unittest.TestCase):
    """
    Test suite for checking the integrity of the iso3166-updates data exports,
    guarding against two data defects previously found in the dataset:

    1. An update's Source url pointing at another country's ISO OBP page, e.g the
       HU update of 2021-11-25 carried https://www.iso.org/obp/ui/#iso:code:3166:ET.
    2. The ISO OBP rendering subdivision codes with Unicode hyphens e.g U+2010 "‐"
       (MH‐ALK, KZ‐AST, CZ‐625) instead of ASCII "-", breaking any downstream
       matching on the subdivision codes (XX-YY).

    Test Cases
    ==========
    test_release_gates:
        testing countries are in alphabetical order, quotes are paired straight quotes & the CSV matches the JSON.
    test_release_gates_urls_and_newsletter_dates:
        testing there are no plain http URLs & every newsletter update is dated on its newsletter's issue date.
    test_obp_source_urls_match_parent_country:
        testing every OBP Source url references its own country's ISO 3166-1 code.
    test_no_unicode_hyphens_in_updates_text:
        testing no Unicode hyphens exist in any update's text attributes.
    """
    def iterate_updates(self):
        """
        Yield (origin, country_code, update) tuples for every update across the
        JSON, CSV and XML data exports, with each update as a plain dict.
        """
        for filepath in JSON_DATA_FILEPATHS:
            with open(filepath, encoding="utf-8") as f:
                data = json.load(f)
            for country_code, updates in data.items():
                for update in updates:
                    yield os.path.relpath(filepath, REPO_ROOT), country_code, update

        with open(CSV_DATA_FILEPATH, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                yield os.path.relpath(CSV_DATA_FILEPATH, REPO_ROOT), row["Country Code"], row

        #XML attribute elements use underscores instead of spaces e.g Description_of_Change
        root = ET.parse(XML_DATA_FILEPATH).getroot()
        for country in root.findall("Country"):
            for update in country.findall("Update"):
                update_dict = {child.tag.replace("_", " "): (child.text or "") for child in update}
                yield os.path.relpath(XML_DATA_FILEPATH, REPO_ROOT), country.get("code"), update_dict

    def test_release_gates(self):
        """ Countries are in alphabetical order, quotes are paired straight quotes & the CSV has the JSON's updates in its order. """
        with open(JSON_DATA_FILEPATHS[0], encoding="utf-8") as f:
            updates = json.load(f)
        self.assertEqual(list(updates), sorted(updates))
        for code, entries in updates.items():
            for update in entries:
                for attribute in ("Change", "Description of Change"):
                    for quote in re.finditer(r"(?<!\w)(['‘])([^'‘’]+)(['’])(?!\w)", update[attribute]):
                        self.assertEqual(quote[1] + quote[3], "''", f"{code} {update['Date Issued']}: {quote[0]}")
        with open(CSV_DATA_FILEPATH, encoding="utf-8") as f:
            rows = [[row["Country Code"], row["Change"], row["Description of Change"], row["Date Issued"], row["Source"]] for row in csv.DictReader(f)]
        self.assertEqual(rows, [[code, *update.values()] for code, entries in updates.items() for update in entries])

    def test_release_gates_urls_and_newsletter_dates(self):
        """ No plain http URLs outside web.archive.org links, and every newsletter update is dated on its newsletter's issue date. """
        problems = []
        for origin, country_code, update in self.iterate_updates():
            for attribute in TEXT_ATTRIBUTES:
                #archived links embed the original http url, e.g https://web.archive.org/web/2008.../http://www.iso.org/...
                if re.search(r"(?<![/\w])http://", update.get(attribute) or ""):
                    problems.append(f"{origin}: {country_code} {update['Date Issued']} has a plain http URL in {attribute}")
            newsletter = re.match(r"Newsletter ([IV]+-\d+) ", update.get("Source") or "")
            if newsletter and newsletter[1] in NEWSLETTERS and update["Date Issued"][:10] != NEWSLETTERS[newsletter[1]][0][:10]:
                problems.append(f"{origin}: {country_code} {update['Date Issued']} isn't on Newsletter {newsletter[1]}'s issue date {NEWSLETTERS[newsletter[1]][0][:10]}")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_obp_source_urls_match_parent_country(self):
        """ Every OBP Source url in the JSON, CSV and XML exports must reference its own country's ISO 3166-1 code. """
        mismatches = []

        for origin, country_code, update in self.iterate_updates():
            source = update.get("Source") or ""
            for match in OBP_URL_CODE.finditer(source):
                if (match.group(1) != country_code):
                    mismatches.append(
                        f"{origin}: {country_code} update's Source url contains iso:code:3166:{match.group(1)} "
                        f"instead of iso:code:3166:{country_code}"
                    )

        self.assertEqual(mismatches, [],
            "OBP Source urls referencing the wrong country:\n" + "\n".join(mismatches))

    def test_no_unicode_hyphens_in_updates_text(self):
        """ No Unicode hyphens can exist in any update's Change, Description of Change or Source attributes in the JSON, CSV and XML exports. """
        problems = []

        for origin, country_code, update in self.iterate_updates():
            for attribute in TEXT_ATTRIBUTES:
                if (any(char in str(update.get(attribute) or "") for char in UNICODE_HYPHEN_CHARACTERS)):
                    problems.append(f"{origin}: {country_code} update of {update.get('Date Issued')} has a Unicode hyphen in {attribute}")

        self.assertEqual(problems, [],
            "Unicode hyphens in updates data:\n" + "\n".join(problems))

class ISO3166_Updates_Normalise_Update_Tests(unittest.TestCase):
    """
    Test suite for testing the normalise_update function in the updates export
    pipeline, which converts any Unicode hyphens in an update's text attributes
    to ASCII and enforces the update's own country code in any OBP source url.

    Test Cases
    ==========
    test_normalise_update_converts_unicode_hyphens:
        testing Unicode hyphens in an update's attributes are converted to ASCII.
    test_normalise_update_fixes_wrong_country_source_url:
        testing an OBP source url pointing at another country is corrected.
    test_normalise_update_preserves_clean_update:
        testing an already clean update is left unchanged (round-trip safe).
    """
    def test_normalise_update_converts_unicode_hyphens(self):
        """ Unicode hyphens e.g U+2010 in Change/Description of Change/Source are converted to ASCII hyphens. """
        #mirrors the Marshall Islands update of 2017-11-23 that carried 17 U+2010 hyphens
        update = {
            "Change": "Change of spelling of subdivision name in mah of MH\u2010ALK, MH\u2010ALL; update List Source.",
            "Description of Change": "Change of subdivision name of KZ\u2010AST; en dash separator GB-BDF \u2013 Bedford.",
            "Date Issued": "2017-11-23",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:MH."
        }

        normalised_update = normalise_update(update, "MH")

        self.assertEqual(normalised_update["Change"],
            "Change of spelling of subdivision name in mah of MH-ALK, MH-ALL; update List Source.")
        self.assertEqual(normalised_update["Description of Change"],
            "Change of subdivision name of KZ-AST; en dash separator GB-BDF - Bedford.")
        self.assertNotIn("\u2010", normalised_update["Change"])
        self.assertNotIn("\u2013", normalised_update["Description of Change"])

    def test_normalise_update_fixes_wrong_country_source_url(self):
        """ An OBP source url pointing at another country's page is rewritten to the update's own country. """
        #mirrors the Hungary update of 2021-11-25 that carried an Ethiopia OBP url
        update = {
            "Change": "Subdivision renamed: HU-CS Csongr\u00e1d -> Csongr\u00e1d-Csan\u00e1d.",
            "Description of Change": "Change of name of HU-CS; Update List Source.",
            "Date Issued": "2021-11-25",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:ET."
        }

        normalised_update = normalise_update(update, "HU")

        self.assertEqual(normalised_update["Source"],
            "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:HU.")

    def test_normalise_update_preserves_clean_update(self):
        """ An already clean update passes through unchanged, so a regeneration round-trip preserves ASCII hyphens. """
        update = {
            "Change": "Change of subdivision code: CZ-621 -> CZ-641.",
            "Description of Change": "Change of subdivision code from CZ-621 to CZ-641; update List Source.",
            "Date Issued": "2016-11-15",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:CZ."
        }

        self.assertEqual(normalise_update(update, "CZ"), update)
        #the original input object is not mutated
        self.assertEqual(update["Source"],
            "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:CZ.")

if __name__ == '__main__':
    #run all unit tests
    unittest.main(verbosity=2)
