import ast
import os
import unittest
from unittest.mock import MagicMock, patch
import pandas as pd
from iso3166_updates_export import get_updates_data, main
from iso3166_updates_export.utils import manual_updates, normalise_newsletter, normalise_update, remove_duplicates, validate_updates
unittest.TestLoader.sortTestMethodsUsing = None

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#wiki page with the layouts found on the live pages: a stray row separator (CZ), the source split over 2 cells (PE), a
#former codes table in the Changes section, a table in a later section & the Changes section repeated (MS)
WIKI_PAGE = """
<div><h2 id="Changes">Changes</h2></div>
<table class="wikitable"><tr><th>Newsletter/OBP</th><th>Date issued</th><th>Description of change</th><th>Code/Subdivision change</th></tr>
<tr><td>Newsletter II-2</td><td>2010-06-30</td><td>Update of the list source</td><td>Subdivision added: PE-LMA Lima</td></tr>
<tr><td>Platform (OBP)</td><td><a href="https://www.iso.org/obp/ui/#iso:code:3166:PE">Online Browsing Platform (OBP)</a></td><td>2014-11-03</td><td>Update List Source</td><td></td></tr></table>
<table class="wikitable"><tr><th>Effective date of change</th><th>Short description of change (en)</th></tr>
<tr><td>2018-11-26</td><td>Deletion of districts</td></tr><tr></tr><tr><td>2020-11-24</td><td>Correction of the Code Source</td></tr></table>
<h3>Former codes</h3>
<table class="wikitable"><tr><th>Former code</th><th>Subdivision name</th></tr><tr><td>PE-XXX</td><td>Former</td></tr></table>
<table class="wikitable"><tr><th>Effective date of change</th><th>Short description of change</th></tr><tr><td>2022-11-29</td><td>Third table</td></tr></table>
<div><h2 id="Changes_2">Changes</h2></div>
<table class="wikitable"><tr><th>Date issued</th><th>Changes</th></tr><tr><td>1999-01-01</td><td>Other section</td></tr></table>"""

class Wiki_Extraction_Tests(unittest.TestCase):
    """ Offline tests of the wiki extraction, using the table layouts found on the live ISO 3166-2 wiki pages. """

    @patch("iso3166_updates_export.get_updates_data.time.sleep")
    @patch("iso3166_updates_export.get_updates_data.requests.Session.get")
    def test_changes_section(self, mock_get, _):
        """ Every updates table of the Changes section is read, and nothing else, with malformed rows aligned to the header. """
        mock_get.return_value.content = WIKI_PAGE.encode()
        updates = get_updates_data.get_updates_df_wiki("PE")
        self.assertEqual(updates[["Date Issued", "Change", "Description of Change"]].values.tolist(), [
            ["2022-11-29", "", "Third table."],
            ["2020-11-24", "", "Correction of the Code Source."],
            ["2018-11-26", "", "Deletion of districts."],
            ["2014-11-03", "", "Update List Source."],
            ["2010-06-30", "Subdivision added: PE-LMA Lima.", "Update of the list source."]])
        self.assertEqual(updates["Source"][3], "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:PE.")
        #Wikipedia blocks requests posing as a browser
        self.assertNotIn("Mozilla", mock_get.call_args.kwargs["headers"]["User-Agent"])

    def test_update_split_over_tables(self):
        """ An update's code changes & description listed in separate wiki tables (NO) are 1 update, 2 descriptions (ME) are 2. """
        rows = lambda *pairs: pd.DataFrame([{"Change": change, "Description of Change": desc, "Date Issued": "2019-04-09",
            "Source": "Online Browsing Platform (OBP)", "_origin": origin} for change, desc, origin in pairs])
        output = lambda df: remove_duplicates(df)[["Change", "Description of Change"]].values.tolist()

        self.assertEqual(output(rows(("NO-23 -> NO-50.", "", "wiki"), ("", "Change of code.", "wiki"))), [["NO-23 -> NO-50.", "Change of code."]])
        self.assertEqual(output(rows(("NO-23 -> NO-50.", "", "wiki"), ("", "Change of code.", "wiki"), ("Change of code NO-23.", "", "iso"))),
            [["NO-23 -> NO-50.", "Change of code NO-23."]])
        self.assertEqual(len(output(rows(("", "Addition of cnr.", "wiki"), ("", "Deletion of remark.", "wiki")))), 2)

    def test_wiki_data_not_overridden(self):
        """ The corrected IN & TZ wiki data is exported as is, it was previously replaced by manual updates. """
        updates = {code: [{"Change": "X.", "Description of Change": "", "Date Issued": "2019-02-14", "Source": "Y."}] for code in ("IN", "TZ")}
        self.assertEqual(manual_updates({code: list(entries) for code, entries in updates.items()}, [""]), updates)

    def test_manual_corrections(self):
        """ A correction is applied to the wiki's error, and does nothing once the wiki is corrected. """
        for change in ("Name change: Satakunda -> Satakunta.", "Name change: FI-17 Satakunda -> Satakunta."):
            updates = {"FI": [{"Change": change, "Description of Change": "", "Date Issued": "2022-11-29", "Source": "Y."}]}
            self.assertEqual(manual_updates(updates, [""])["FI"][0]["Change"], "Name change: FI-17 Satakunda -> Satakunta.")

    def test_text_cleanup(self):
        """ Malformed codes, citations & newsletter dates/links are corrected, years next to a country code aren't. """
        clean = lambda text, code, source="": normalise_update({"Change": text, "Description of Change": "", "Source": source}, code)
        self.assertEqual(clean("CZ-621 to CZ 641, KH24; UG- 124.", "CZ")["Change"], "CZ-621 to CZ-641, KH24; UG- 124.")
        self.assertEqual(clean("KH-18, KH24 ; list.", "KH")["Change"], "KH-18, KH-24; list.")
        self.assertEqual(clean("Source of UG 2014.", "UG")["Change"], "Source of UG 2014.")
        self.assertEqual(clean("YE-SA Şan‘ā’ [city].", "YE")["Change"], "YE-SA Şan‘ā’ [city].")
        self.assertEqual(clean("Category ‘region’ to ‘department’; ‘alāqah.", "CG")["Change"], "Category 'region' to 'department'; ‘alāqah.")
        update = clean("Name changed. - 'Change History' - http://www.statoids.com/w.html.", "VA", "Newsletter IV-1.")
        self.assertEqual((update["Change"], update["Source"]), ("Name changed.", "Newsletter IV-1 - https://www.statoids.com/w.html."))
        update = normalise_newsletter({"Date Issued": "2007-09-21", "Source": "Newsletter I-9 - https://example.com."})
        self.assertEqual(update["Date Issued"], "2007-11-28")

    def test_validate_updates(self):
        """ Missing updates & a code both deleted and added are reported, a code reused by a new subdivision isn't. """
        export = {"MA": [{"Change": "Subdivisions deleted: MA-01 - MA-16. MA-MDF. Subdivisions added: MA-01 - MA-12. MA-MDF.", "Date Issued": "2018-04-20"}],
            "RU": [{"Change": "Subdivisions added: RU-PER Kray. Subdivisions deleted: RU-PER Oblast.", "Date Issued": "2007-04-17"}]}
        warnings = validate_updates(export, {"MA": [{"Date Issued": "2010-06-30"}]})
        self.assertEqual([warning.split(":")[0] for warning in warnings], ["MA 2010-06-30", "MA 2018-04-20"])

    @patch("iso3166_updates_export.get_updates_data.WebDriverWait")
    @patch("iso3166_updates_export.get_updates_data.time.sleep")
    @patch("iso3166_updates_export.main.get_updates_df_wiki", return_value=pd.DataFrame())
    @patch("iso3166_updates_export.main.create_driver")
    def test_iso_website_blocked(self, mock_driver, *_):
        """ The ISO website is tried once if it returns a bot check, then its snapshot is used for every country. """
        mock_driver.return_value = MagicMock(title="Just a moment...", page_source="<html></html>")
        updates = main.get_iso3166_updates("TW,MF", export_json=False, export_csv=False, export_xml=False, save_each_iteration=False, verbose=False)
        self.assertIn("2018-11-26", [update["Date Issued"] for update in updates["TW"]])
        self.assertIn("2007-09-21", [update["Date Issued"] for update in updates["MF"]])
        self.assertEqual(mock_driver.return_value.get.call_count, 1)

    def test_cloud_run_copy_in_sync(self):
        """ The Cloud Run script can't import the export package, so its copies of the wiki parsing functions must be identical. """
        def functions(*path):
            with open(os.path.join(REPO_ROOT, *path), encoding="utf-8") as f:
                return {node.name: ast.dump(node) for node in ast.parse(f.read()).body if isinstance(node, ast.FunctionDef)}

        cloud = functions("iso3166_check_for_updates", "get_all_iso3166_updates.py")
        package = {name: func for module in ("get_updates_data", "parse_updates_data", "utils")
            for name, func in functions("iso3166_updates_export", module + ".py").items()}
        for name in ("get_updates_df_wiki", "parse_updates_table", "correct_columns", "table_to_array", "remove_duplicates",
            "parse_date", "normalise_newsletter", "normalise_update", "manual_updates", "get_iso_snapshot"):
            with self.subTest(function=name):
                self.assertEqual(cloud[name], package[name])

if __name__ == "__main__":
    unittest.main(verbosity=2)
