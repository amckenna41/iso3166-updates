# try:
from iso3166_updates_export.get_updates_data import *
from iso3166_updates_export.driver import *
from pycountry import countries
import requests
import pandas as pd
import warnings
from fake_useragent import UserAgent
from pandas.testing import assert_frame_equal
import unittest
from unittest.mock import patch
unittest.TestLoader.sortTestMethodsUsing = None
warnings.simplefilter("ignore", ResourceWarning)

# @unittest.skip("Skipping get_updates_data tests.")
class ISO3166_Export_Updates_Get_Updates_Data_Tests(unittest.TestCase):
    """
    Test suite for testing the get_updates_data module in the ISO 3166
    updates export directory. The module exports the updates data from 
    the wiki and ISO data sources.

    Test Cases
    ==========
    test_data_sources_url:
        testing all of the data source urls, validating that each alpha code
        has the respective data sources.
    test_get_updates_df_wiki:
        testing function that exports the updates data from the respective
        wiki pages.
    test_get_updates_df_selenium:
        testing function that exports the updates data from the respective
        ISO pages.
    """
    def setUp(self):
        """ Initialise test variables, import json. """
        #initalise User-agent header for requests library 
        self.user_agent_header = UserAgent().random
        
        #base URL for ISO 3166-2 wiki and ISO pages
        self.wiki_base_url = "https://en.wikipedia.org/wiki/ISO_3166-2:"
        self.iso_base_url = "https://www.iso.org/obp/ui/en/#iso:code:3166:"
        
        #output columns from various functions
        self.expected_output_columns = ["Change", "Description of Change", "Date Issued", "Source"]

        #turn off tqdm progress bar functionality when running tests
        os.environ["TQDM_DISABLE"] = "1"

        #configure pandas to display full dataframes without truncation
        pd.set_option('display.max_columns', None)
        pd.set_option('display.max_colwidth', None)
        pd.set_option('display.width', None)

        #create Selenium Chromedriver instance for get_updates_df_selenium function
        self.driver = create_driver()

    def normalize_text(self, text):
        """Remove all whitespace and normalize special characters for comparison."""
        if isinstance(text, str):
            import unicodedata
            # Remove all whitespace and newlines
            text = ''.join(text.split()).lower()
            # Decompose accented characters and remove diacritics
            text = ''.join(c for c in unicodedata.normalize('NFD', text) 
                          if unicodedata.category(c) != 'Mn')
            # Normalize different apostrophe types to straight apostrophe
            text = text.replace('\u2019', "'").replace('\u2018', "'").replace('\u00b4', "'")
            # Remove quotes and other special characters
            text = text.replace('"', '').replace('"', '').replace('"', '').replace("'", '')
            return text
        return text
    
    def normalize_dataframe(self, df):
        """Normalize all string values in a DataFrame by removing whitespace and special chars."""
        return df.map(lambda x: self.normalize_text(x) if isinstance(x, str) else x)

    @unittest.skip("Skipping to not overload Wiki or ISO servers on test suite run.")
    def test_data_sources_url(self):
        """ Test each ISO 3166-2 wiki URL and ISO endpoint to check valid status code 200 is returned. """
        #get list of alpha-2 codes from pycountry library
        alpha2_codes = [country.alpha_2 for country in countries]
#1.)
        #iterate over each ISO 3166 alpha-2 code, testing response code using request library for wiki and ISO pages
        for code in alpha2_codes:
            request = requests.get(self.wiki_base_url + code, headers={"headers": self.user_agent_header}, timeout=15)
            self.assertEqual(request.status_code, 200, f"Expected status code 200, got {request.status_code}.")

            request = requests.get(self.iso_base_url + code, headers={"headers": self.user_agent_header}, timeout=15)
            self.assertEqual(request.status_code, 200, f"Expected status code 200, got {request.status_code}.")

    # @unittest.skip("")
    def test_get_iso3166_updates_wiki_df(self): 
        """ Test function that pulls the updates data from the country's wiki page. """
        test_alpha_az = "AZ" #Azerbaijan 
        test_alpha_fi = "FI" #Finland
        test_alpha_gh = "gha" #Ghana
        test_alpha_ke = "KEN" #Kenya
        test_alpha_py = "600" #Paraguay {}
        test_alpha_error_1 = "ZZ"
        test_alpha_error_2 = "abcdef"
        test_alpha_error_3 = "AA"
        test_alpha_error_4 = 1234
        test_alpha_error_5 = False
        test_alpha_error_6 = ["AZ,FI,GH"]
#1.)
        az_updates_df = get_updates_df_wiki(test_alpha_az) #Azerbaijan
        az_expected_df = pd.DataFrame(
            [
                ['', 'Deletion of the romanization system; update List Source.', '2015-11-27', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:AZ.'],
                ['Subdivisions added: AZ-KAN Kǝngǝrli. AZ-NV Naxçıvan (municipality). Subdivisions deleted: AZ-SS Şuşa. Codes: AZ-AB Əli Bayramlı -> AZ-SR Şirvan. AZ-DAV Dəvəçi -> AZ-SBN Şabran. AZ-XAN Xanlar -> AZ-GYG Göygöl.',
                'Alphabetical re-ordering, name change of administrative places, first level prefix addition and source list update.', '2011-12-13 (corrected 2011-12-15)',
                'Newsletter II-3 - https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-3_2011-12-13.pdf.'],
                ['Codes: Naxçıvan: AZ-MM -> AZ-NX.', 'Correction of one code and four spelling errors. Notification of the rayons belonging to the autonomous republic.',
                '2002-05-21', 'Newsletter I-2 - https://web.archive.org/web/20120131102127/http://www.iso.org/iso/iso_3166-2_newsletter_i-2_en.pdf.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )

        try:
            assert_frame_equal(az_updates_df, az_expected_df)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of AZ updates data does not match:\n{az_updates_df}")
#2.)
        fi_updates_df = get_updates_df_wiki(test_alpha_fi) #Finland
        fi_expected_df = pd.DataFrame(
            [
                ['Name change: Satakunda -> Satakunta.', 'Change of spelling of FI-17; Update List Source.', '2022-11-29', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:FI.'],
                ['', 'Update Code Source.', '2016-11-15', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:FI.'],
                ['Subdivision layout: 6 provinces -> 19 regions.', 'Administrative re-organization, deletion of useless information and the region names in English and French, source list and source code update.',
                '2011-12-13 (corrected 2011-12-15)', "Newsletter II-3 - https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-3_2011-12-13.pdf."]
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )

        try:
            assert_frame_equal(fi_updates_df, fi_expected_df)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of FI updates data does not match:\n{fi_updates_df}")
#3.)
        gh_updates_df = get_updates_df_wiki(test_alpha_gh) #Ghana
        gh_expected_df = pd.DataFrame(
            [
                ['', 'Correction of the Code Source.', '2020-11-24', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GH.'],
                ['', 'Deletion of region GH-BA; Addition of regions GH-AF, GH-BE, GH-BO, GH-NE, GH-OT, GH-SV, GH-WN; Update List Source.', '2019-11-22', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GH.'],
                ['', 'Update List Source.', '2015-11-27', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GH.'],
                ['', 'Update List Source.', '2014-11-03', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GH.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )

        try:
            assert_frame_equal(gh_updates_df, gh_expected_df)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of GH updates data does not match:\n{gh_updates_df}")
#4.)
        ke_updates_df = get_updates_df_wiki(test_alpha_ke) #Kenya
        ke_expected_df = pd.DataFrame(
            [
                ['', 'Update Code Source.', '2016-11-15', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:KE.'],
                ['Deleted codes: KE-110, KE-200, KE-300, KE-400, KE-500, KE-600, KE-700, KE-800. Added codes: KE-01 through KE-47.', 'Delete provinces; add 47 counties; update List Source.', '2014-10-30', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:KE.'],
                ['', 'Update of the list source.', '2010-06-30', 'Newsletter II-2 - https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-2_2010-06-30.pdf.'],
                ['Codes: Western: KE-900 -> KE-800.', "Second edition of ISO 3166-2 (this change was not announced in a newsletter) - 'Statoid Newsletter January 2008' - https://www.statoids.com/n0801.html.", '2007-12-13', 'ISO 3166-2:2007 - https://www.iso.org/standard/39718.html.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )       

        try:
            assert_frame_equal(ke_updates_df, ke_expected_df)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of KE updates data does not match:\n{ke_updates_df}")
#5.)
        py_updates_df = get_updates_df_wiki(test_alpha_py) #Paraguay

        self.assertIsInstance(py_updates_df, pd.DataFrame, f"Output of function should be a dataframe, got {type(py_updates_df)}.")
        self.assertTrue(py_updates_df.empty, "Expected output dataframe to be empty.")
#6.)    
        with self.assertRaises(ValueError):
            get_updates_df_wiki(test_alpha_error_1)
            get_updates_df_wiki(test_alpha_error_2)
            get_updates_df_wiki(test_alpha_error_3)
#7.)
        with self.assertRaises(TypeError):
            get_updates_df_wiki(test_alpha_error_4)
            get_updates_df_wiki(test_alpha_error_5)
            get_updates_df_wiki(test_alpha_error_6)

    # @unittest.skip("Skipping to save having to go through process of installing Selenium and Chromedriver - tested locally.")
    # @patch('iso3166_updates_export.get_updates_data.sys.stdout', new_callable=io.StringIO)
    def test_get_iso3166_updates_selenium_df(self):
        """ Test function that pulls the updates data from the country's ISO page, using Selenium and Chromedriver. """
        test_alpha_bs = "BS" #Barbados
        test_alpha_cm = "CM" #Cameroon
        test_alpha_mn = "MNG" #Mongolia
        test_alpha_si = "svn" #Slovenia
        test_alpha_vu = "548" #Vanuatu
        test_alpha_error_1 = "abcdef"
        test_alpha_error_2 = "zz"
        test_alpha_error_3 = "muu"
        test_alpha_error_4 = ["FI,JA,JO"]
        test_alpha_error_5 = 1234
        test_alpha_error_6 = False
#1.)
        #the ISO website is behind a bot check, which can't be passed from CI, so skip rather than fail
        try:
            bs_updates_df, bs_remarks = get_updates_df_selenium(test_alpha_bs, driver=self.driver) #Barbados
        except ISOWebsiteBlockedError as e:
            self.skipTest(f"ISO website unavailable: {e}.")
        bs_expected_df = pd.DataFrame(
            [
                ['By a letter dated 10 April 2025, the Permanent Representative of The Bahamas confirmed the name of the country, which should be styled with a capital T.', '', '2025-07-22', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BS.'],
                ['Addition of island BS-NP; Addition of Remark; Update List Source.', '', '2018-11-26', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BS.'],
                ['Correction of NL II-2 for toponyms and typographical errors, one deletion and source list update.', '', '2011-12-13', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BS.'],
                ['Update of the administrative structure and of the list source.', '', '2010-06-30', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BS.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )   
        bs_expected_remarks = {'part1': 'Source UNTERM - United Nations', 'part2': 'The island of New Providence, where the capital Nassau is located, is administered directly by the national government', 'part3': '', 'part4': ''}
        
        # Normalize for comparison (removes whitespace and special characters)
        bs_updates_df_normalized = self.normalize_dataframe(bs_updates_df)
        bs_expected_df_normalized = self.normalize_dataframe(bs_expected_df)
        
        try:
            assert_frame_equal(bs_updates_df_normalized, bs_expected_df_normalized)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of BS updates data does not match:\n{bs_updates_df}")
        
        # Normalize remarks for comparison
        bs_remarks_normalized = {k: self.normalize_text(v) for k, v in bs_remarks.items()}
        bs_expected_remarks_normalized = {k: self.normalize_text(v) for k, v in bs_expected_remarks.items()}
        self.assertEqual(bs_remarks_normalized, bs_expected_remarks_normalized, f"Expected and observed remarks object for BS do not match:\n{bs_remarks}")
#2.)
        cm_updates_df, cm_remarks = get_updates_df_selenium(test_alpha_cm, driver=self.driver) #Cameroon
        cm_expected_df = pd.DataFrame(
            [
                ['Update List Source.', '', '2015-11-27', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:CM.'],
                ['Update List Source.', '', '2014-11-03', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:CM.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )    
        cm_expected_remarks = {'part1': '', 'part2': '', 'part3': '', 'part4': ''}

        cm_updates_df_normalized = self.normalize_dataframe(cm_updates_df)
        cm_expected_df_normalized = self.normalize_dataframe(cm_expected_df)
        
        try:
            assert_frame_equal(cm_updates_df_normalized, cm_expected_df_normalized)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of CM updates data does not match:\n{cm_updates_df}")
        
        cm_remarks_normalized = {k: self.normalize_text(v) for k, v in cm_remarks.items()}
        cm_expected_remarks_normalized = {k: self.normalize_text(v) for k, v in cm_expected_remarks.items()}
        self.assertEqual(cm_remarks_normalized, cm_expected_remarks_normalized, f"Expected and observed remarks object for CM do not match:\n{cm_remarks}")
#3.)
        mn_updates_df, mn_remarks = get_updates_df_selenium(test_alpha_mn, driver=self.driver) #Mongolia
        mn_expected_df = pd.DataFrame(
            [
                ['Correction of the romanization system label.', '', '2018-11-26', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:MN.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        )   
        mn_expected_remarks = {'part1': '', 'part2': '', 'part3': '', 'part4': ''}

        mn_updates_df_normalized = self.normalize_dataframe(mn_updates_df)
        mn_expected_df_normalized = self.normalize_dataframe(mn_expected_df)
        
        try:
            assert_frame_equal(mn_updates_df_normalized, mn_expected_df_normalized)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of MN updates data does not match:\n{mn_updates_df}")
        
        mn_remarks_normalized = {k: self.normalize_text(v) for k, v in mn_remarks.items()}
        mn_expected_remarks_normalized = {k: self.normalize_text(v) for k, v in mn_expected_remarks.items()}
        self.assertEqual(mn_remarks_normalized, mn_expected_remarks_normalized, f"Expected and observed remarks object for MN do not match:\n{mn_remarks}")
#4.)
        si_updates_df, si_remarks = get_updates_df_selenium(test_alpha_si, driver=self.driver) #Slovenia
        si_expected_df = pd.DataFrame(
            [
                ['Change of spelling of SI-044, SI-197; Addition of category urban municipality; Change of category name from municipality to urban municipality for SI-011, SI-050, SI-052, SI-054, SI-061, SI-070, SI-080, SI-084, SI-085, SI-096, SI-112, SI-133; Update List Source.', '', '2022-11-29', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:SI.'],
                ['Addition of remark part 2.', '', '2021-11-25', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:SI.'],
                ['Correction of spelling for SI-065, SI-116, SI-169, SI-182, SI-204, SI-210; Deletion of asterisk from SI-212; Update List Source.', '', '2020-11-24', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:SI.'],
                ['Change of subdivision category from commune to municipality; addition of municipality SI-213.', '', '2016-11-15', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:SI.'],
                ['Add 1 commune SI-212; update List Source.', '', '2014-11-03', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:SI.'],
                ['Update of the administrative structure and languages and update of the list source.', '', '2010-06-30', 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:SI.']
            ],
            columns=['Change', 'Description of Change', 'Date Issued', 'Source']
        ) 
        si_expected_remarks = {'part1': '', 'part2': "The Italian and Hungarian languages are locally official in those municipalities where Italian or Hungarian national communities reside. For these municipalities the Hungarian or Italian subdivision name is provided under local variation", 
                               'part3': "Formerly part of Yougoslavia (YU, YUG, 891) before its split. See code element YUCS", 'part4': ''}
        
        try:
            si_updates_df_normalized = self.normalize_dataframe(si_updates_df)
            si_expected_df_normalized = self.normalize_dataframe(si_expected_df)
            assert_frame_equal(si_updates_df_normalized, si_expected_df_normalized)
        except AssertionError:
            self.fail(f"Expected and actual dataframe of SI updates data does not match:\n{si_updates_df}")
        
        si_remarks_normalized = {k: self.normalize_text(v) for k, v in si_remarks.items()}
        si_expected_remarks_normalized = {k: self.normalize_text(v) for k, v in si_expected_remarks.items()}
        self.assertEqual(si_remarks_normalized, si_expected_remarks_normalized, f"Expected and observed remarks object for SI do not match:\n{si_remarks}")
#5.)
        vu_updates_df, vu_remarks = get_updates_df_selenium(test_alpha_vu, driver=self.driver) #Vanuatu
        vu_expected_remarks = {'part1': 'Principal islands: Efate, Santo', 'part2': '', 'part3': 'Name changed from New Hebrides (NH, NHB, --) to Vanuatu. See also code element NHVU', 'part4': ''}

        self.assertIsInstance(vu_updates_df, pd.DataFrame, f"Output of function should be a dataframe, got {type(vu_updates_df)}.")
        self.assertTrue(vu_updates_df.empty, "Expected output to be an empty dataframe.")
        
        vu_remarks_normalized = {k: self.normalize_text(v) for k, v in vu_remarks.items()}
        vu_expected_remarks_normalized = {k: self.normalize_text(v) for k, v in vu_expected_remarks.items()}
        self.assertEqual(vu_remarks_normalized, vu_expected_remarks_normalized, f"Expected and observed remarks object for VU do not match:\n{vu_remarks}")
#6.)
        with self.assertRaises(ValueError):
            get_updates_df_selenium(test_alpha_error_1, driver=self.driver)
            get_updates_df_selenium(test_alpha_error_2, driver=self.driver)
            get_updates_df_selenium(test_alpha_error_3, driver=self.driver)
#7.)
        with self.assertRaises(ValueError):        
            get_updates_df_selenium(test_alpha_error_4, driver=self.driver)
            get_updates_df_selenium(test_alpha_error_5, driver=self.driver)
            get_updates_df_selenium(test_alpha_error_6, driver=self.driver)
#8.)
        # Note: Function creates its own driver if one isn't provided,
        # so these should succeed (not raise RuntimeError)
        try:
            bs_df_internal_driver, _ = get_updates_df_selenium(test_alpha_bs)
            self.assertIsInstance(bs_df_internal_driver, pd.DataFrame, "Should return DataFrame even with internal driver")
        except RuntimeError:
            self.fail("Function should create internal driver if none provided, not raise RuntimeError")

if __name__ == '__main__':
    #run all unit tests
    unittest.main(verbosity=2)
class ISO3166_Refresh_Snapshot_Tests(unittest.TestCase):
    """ Testing refresh_snapshot.py rebuilds a country's ISO snapshot rows from an OBP page saved by hand. """
    def test_refresh_snapshot(self):
        import json, tempfile, os
        from iso3166_updates_export.refresh_snapshot import refresh, dump_snapshot, SNAPSHOT_PATH
        page = """<html><h3>Change history of country code</h3><table>
            <tr><th>Effective date of change</th><th>Short description of change (en)</th><th>Short description of change (fr)</th></tr>
            <tr><td>2026-11-30</td><td>Change of name of<br>FR-75C; update List Source.</td><td>Modification du nom</td></tr>
            <tr><td>2016-11-15</td><td>Deletion of regions</td><td>Suppression</td></tr></table></html>"""
        with open(SNAPSHOT_PATH, encoding="utf-8") as f:
            raw = f.read()
        snapshot = json.loads(raw)
        #the snapshot file is written back in the same layout
        self.assertEqual(dump_snapshot(json.loads(raw)), raw)
        with tempfile.TemporaryDirectory() as folder:
            saved, empty = os.path.join(folder, "FR.html"), os.path.join(folder, "DE.html")
            with open(saved, "w", encoding="utf-8") as f:
                f.write(page)
            with open(empty, "w", encoding="utf-8") as f:
                f.write("<html><p>Loading...</p></html>")
            old_de = snapshot["updates"]["DE"]
            summary = refresh([saved, empty], snapshot, "2026-12-27")
        #nested elements keep their space, the English column is used & the final full stop is dropped
        self.assertEqual(snapshot["updates"]["FR"], [["2026-11-30", "Change of name of FR-75C; update List Source"], ["2016-11-15", "Deletion of regions"]])
        self.assertEqual(snapshot["refreshed"], {"FR": "2026-12-27"})
        #a page saved before its table loaded doesn't wipe the country's rows
        self.assertEqual(snapshot["updates"]["DE"], old_de)
        self.assertIn("skipped", summary[-1])

class FakeDriver:
    """ Stand-in for a Selenium driver that serves a saved OBP page, so the scraper runs without Chrome or the network. """
    def __init__(self, page_source, title="Andorra"):
        self.page_source, self.title, self.urls, self.quit_called = page_source, title, [], False
    def get(self, url):
        self.urls.append(url)
    def execute_script(self, script):
        return "complete"
    def find_element(self, by, value):
        return object()
    def quit(self):
        self.quit_called = True

class ISO3166_Selenium_Offline_Tests(unittest.TestCase):
    """ Testing get_updates_df_selenium parses a country's OBP page, using a fake driver. """
    page = """<html><h3>Change history of country code</h3><table>
        <tr><th>Effective date of change</th><th>Short description of change (en)</th><th>Short description of change (fr)</th></tr>
        <tr><td>2015-11-27</td><td>Update "List Source"</td><td>Mise à jour</td></tr>
        <tr><td>2014-11-03</td><td>Change of name of AD-02 (remark part 1).</td><td>Modification</td></tr></table>
        <div class="core-view-summary">
        <div class="core-view-line"><div class="core-view-field-name">Remark part 1</div><div class="core-view-field-value">Remark   text.</div></div>
        <div class="core-view-line"><div class="core-view-field-name">Short name</div><div class="core-view-field-value">ANDORRA</div></div>
        </div></html>"""

    def setUp(self):
        patcher = patch("iso3166_updates_export.get_updates_data.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_get_updates_df_selenium_offline(self):
        """ Testing the parsed updates, remarks & driver handling of the Selenium scraper. """
        source = "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:AD."
#1.) updates & remarks parsed from the page of a driver passed in, which is left open
        driver = FakeDriver(self.page)
        df, remarks = get_updates_df_selenium("AND", driver, verbose=True)
        self.assertEqual(driver.urls, ["https://www.iso.org/obp/ui/en/#iso:code:3166:AD"])
        self.assertEqual(df["Change"].tolist(), ["Update 'List Source'.", "Change of name of AD-02 (remark part 1)."])
        self.assertEqual(df["Date Issued"].tolist(), ["2015-11-27", "2014-11-03"])
        self.assertEqual(set(df["Source"]), {source})
        self.assertEqual(set(df["Description of Change"]), {""})
        self.assertEqual(remarks["part1"], "Remark text")
        self.assertFalse(driver.quit_called, "Expected a driver passed in to be left open.")
#2.) a driver it creates itself is closed afterwards
        created = FakeDriver(self.page)
        with patch("iso3166_updates_export.get_updates_data.create_driver", return_value=created):
            df, _ = get_updates_df_selenium("AD")
        self.assertEqual(len(df), 2)
        self.assertTrue(created.quit_called, "Expected the driver it created to be closed.")
#3.) a page without a change history gives an empty dataframe
        df, remarks = get_updates_df_selenium("AD", FakeDriver("<html><p>No table</p></html>"))
        self.assertTrue(df.empty)
        self.assertEqual(list(df.columns), ["Change", "Description of Change", "Date Issued", "Source"])
        self.assertEqual(remarks, {})
#4.) a bot check page raises ISOWebsiteBlockedError, still closing a driver it created
        blocked = FakeDriver(self.page, title="Just a moment...")
        with patch("iso3166_updates_export.get_updates_data.create_driver", return_value=blocked):
            with self.assertRaises(ISOWebsiteBlockedError):
                get_updates_df_selenium("AD")
        self.assertTrue(blocked.quit_called)
#5.) invalid country code
        with self.assertRaises(ValueError):
            get_updates_df_selenium("ZZZZ", FakeDriver(self.page))
