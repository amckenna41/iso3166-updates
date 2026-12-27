from iso3166_updates import *
from pycountry import countries
from datetime import datetime
from importlib.metadata import metadata
from jsonschema import validate
import jsonschema
import shutil
import json
import requests
import sys
import os
import re
from datetime import date
import unittest
from unittest.mock import patch
import io
unittest.TestLoader.sortTestMethodsUsing = None

# @unittest.skip("Skipping main iso3166-updates package tests.")
class ISO3166_Updates_Tests(unittest.TestCase):
    """
    Test suite for testing the iso3166-updates Python software package. 

    Test Cases
    ==========
    test_iso3166_updates_metadata:
        testing correct software metadata for the iso3166-updates package. 
    test_updates_json_schema:
        testing correct schema for iso3166-updates JSON. 
    test_updates_all:
        testing correct functionality for 'all' attribute in Updates class.
    test_updates_individual_totals:
        testing individual country updates total. 
    test_updates_duplicates:
        testing there are no duplicate updates object. 
    test_updates_alpha:
        testing correct functionality for __getitem__ function in Updates class.
    test_updates_year:
        testing correct functionality for year() function in Updates class.
    test_search:
        testing correct functionality for search() function in Updates class
    test_date_range:
        testing correct functionality for date_range() function in Updates class.
    test_custom_updates:
        testing correct functionality for custom_updates() function in Updates class.
    test_check_for_updates:
        testing correct functionality for check_for_updates() function in Updates class.
    test_validate_updates_dates:
        testing correct format and validity for dates in updates object.
    test_updates_str:
        testing correct functionality for __str__ in-built function in class.
    test_updates_repr:
        testing correct functionality for __repr__ in-built function in class.
    test_updates_sizeof:
        testing size_mb & sys.getsizeof on the class.
    test_updates_len:
        testing correct functionality for __len__ in-built function in class.
    test_updates_contains:
        testing correct functionality for __contains__ in-built function in class.
    test_last_updated:
        testing correct functionality for last_updated property in class.
    test_change_type:
        testing correct functionality for change_type() method in class.
    test_history:
        testing history() returns every update mentioning a subdivision code, matched exactly.
    test_review_fixes:
        testing unpadded numeric codes, corrected dates in year(), empty search() results, custom_update()
        date order & warning, and check_for_updates() with a version that has no release tag.
    """
    def setUp(self):
        """ Initialise test variables. """                
        #instance of Updates() class
        self.all_updates = Updates(custom_updates_filepath=os.path.join("tests", "test-iso3166-updates.json"))

        #create temp test dir for storing any test class outputs
        self.test_export_folder = os.path.join("tests", "temp_test_dir")
        if not(os.path.isdir(self.test_export_folder)):
            os.makedirs(self.test_export_folder)

        #custom filepath for custom_update function tests
        self.custom_updates_filepath = os.path.join(self.test_export_folder, "custom_updates_test_iso3166_updates.json")

    # @unittest.skip("Skipping metadata unit tests.")    
    def test_iso3166_updates_metadata(self): 
        """ Testing correct iso3166-updates software version and metadata. """
        # self.assertEqual(metadata('iso3166-updates')['version'], "1.8.8",
        #     f"iso3166-updates version is not correct, expected 1.8.8, got {metadata('iso3166-updates')['version']}.")
        self.assertEqual(metadata('iso3166-updates')['name'], "iso3166-updates", 
            f"iso3166-updates software name is not correct, expected iso3166-updates, got {metadata('iso3166-updates')['name']}.")
        # self.assertEqual(metadata('iso3166-updates')['author'], "AJ McKenna", 
        #     f"iso3166-updates author is not correct, expected AJ McKenna, got {metadata('iso3166-updates')['author']}.")
        self.assertEqual(metadata('iso3166-updates')['author-email'], "amckenna41@qub.ac.uk", 
            f"iso3166-updates author email is not correct, expected amckenna41@qub.ac.uk, got {metadata('iso3166-updates')['author-email']}.")
        self.assertEqual(metadata('iso3166-updates')['summary'], "Get the latest updates & changes to all ISO 3166 listed countries, dependent territories, and special areas of geographical interest.", 
            f"iso3166-updates package summary is not correct, got: {metadata('iso3166-updates')['summary']}.")
        self.assertEqual(metadata('iso3166-updates')['keywords'], 
            "iso,iso3166,python,pypi,countries,country codes,csv,iso3166-2,subdivisions,iso3166-1,alpha-2,alpha-3", 
            f"iso3166-updates keywords are not correct, got:\n{metadata('iso3166-updates')['keywords']}.")
        # self.assertEqual(metadata('iso3166-updates')['home-page'], "https://iso3166-updates.vercel.app/api", 
        #     f"iso3166-updates home page url is not correct, expected https://iso3166-updates.vercel.app/api, got {metadata('iso3166-updates')['home-page']}.")
        self.assertEqual(metadata('iso3166-updates')['maintainer'], "AJ McKenna", 
            f"iso3166-updates maintainer is not correct, expected AJ McKenna, got {metadata('iso3166-updates')['maintainer']}.")
        self.assertEqual(metadata('iso3166-updates')['license'], "MIT", 
            f"iso3166-updates license type is not correct, expected MIT, got {metadata('iso3166-updates')['license']}.")
    
    # @unittest.skip("")
    def test_updates_json_schema(self):
        """ Testing the schema for the iso3166-updates JSON. """
        with open(os.path.join("tests", "test-iso3166-updates.json"), encoding="utf-8") as iso3166_updates_json:
            iso3166_updates_all = json.loads(iso3166_updates_json.read())
        schema = {
            "type": "object",
            "patternProperties": {
                "^[A-Z]{2}$": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "Change": {"type": "string"},
                            "Description of Change": {"type": "string"},
                            "Date Issued": {"type": "string"},
                            "Source": {"type": "string"},
                        },
                        "required": ["Change", "Date Issued", "Source"],
                    },
                }
            },
            "additionalProperties": False
        }
        try:
            validate(instance=iso3166_updates_all, schema=schema)
        except jsonschema.exceptions.ValidationError as e:
            self.fail(f"JSON schema validation failed: {e}")

    # @unittest.skip("")
    def test_updates_all(self):
        """ Testing 'all' attribute that should return all ISO 3166 updates data. """
#1.)
        test_all_updates = self.all_updates.all 

        self.assertIsInstance(test_all_updates, dict, 
            f"Expected output object to be of type dict, got {type(test_all_updates)}.")
        self.assertEqual(len(test_all_updates), 250, 
            f"Expected there to be 250 country keys in output object, got {len(test_all_updates)}.")
        for iso_code in list(test_all_updates.keys()):
            if iso_code == "XK":  # Kosovo is not in the pycountry/ISO 3166-1 dataset, skip
                continue
            self.assertIsNotNone(countries.get(alpha_2=iso_code),
                    f"Alpha-2 code {iso_code} not found in list of available codes.")
#2.)
        iso3166_updates_empty = ["GF", "MZ", "PY", "SK", "VU", "XK"]  #testing only these country updates objects have empty arrays
        for iso_code in test_all_updates:
             if (test_all_updates[iso_code] == []):
                  self.assertTrue(iso_code in iso3166_updates_empty, 
                        f"Expected country code's updates object {iso_code} to be empty:\n{test_all_updates[iso_code]}.")
    
    # @unittest.skip("")
    def test_updates_duplicates(self):
        """ Testing there are no duplicate country updates objects. """
#1.)
        for country_code, updates in self.all_updates.all.items():
            unique_updates = {frozenset(update.items()) for update in updates}
            self.assertEqual(len(unique_updates), len(updates), f"Duplicates found in updates for country {country_code}:\n{updates}")

    # @unittest.skip("")
    def test_updates_individual_totals(self):
        """ Testing the individual total number of updates per country. """
        #expected updates counts per country
        expected_counts = {'AD': 3, 'AE': 3, 'AF': 6, 'AG': 3, 'AI': 1, 'AL': 6, 'AM': 1, 'AO': 6, 'AQ': 1, 
                                'AR': 1, 'AS': 1, 'AT': 2, 'AU': 3, 'AW': 3, 'AX': 3, 'AZ': 3, 'BA': 5, 'BB': 3, 
                                'BD': 6, 'BE': 2, 'BF': 3, 'BG': 9, 'BH': 2, 'BI': 4, 'BJ': 3, 'BL': 5, 'BM': 1, 
                                'BN': 4, 'BO': 5, 'BQ': 7, 'BR': 2, 'BS': 4, 'BT': 5, 'BV': 3, 'BW': 3, 'BY': 5, 
                                'BZ': 2, 'CA': 4, 'CC': 1, 'CD': 3, 'CF': 3, 'CG': 4, 'CH': 2, 'CI': 4, 'CK': 1, 
                                'CL': 4, 'CM': 2, 'CN': 6, 'CO': 2, 'CR': 2, 'CU': 2, 'CV': 6, 'CW': 3, 'CX': 1, 
                                'CY': 5, 'CZ': 10, 'DE': 4, 'DJ': 6, 'DK': 1, 'DM': 3, 'DO': 6, 'DZ': 4, 'EC': 3, 
                                'EE': 3, 'EG': 4, 'EH': 1, 'ER': 7, 'ES': 9, 'ET': 7, 'FI': 3, 'FJ': 6, 'FK': 1, 
                                'FM': 4, 'FO': 1, 'FR': 11, 'GA': 2, 'GB': 13, 'GD': 4, 'GE': 5, 'GF': 2, 'GG': 4, 
                                'GH': 4, 'GI': 1, 'GL': 3, 'GM': 5, 'GN': 5, 'GP': 3, 'GQ': 3, 'GR': 8, 'GS': 1, 
                                'GT': 4, 'GU': 1, 'GW': 2, 'GY': 3, 'HK': 2, 'HM': 1, 'HN': 1, 'HR': 3, 'HT': 3, 
                                'HU': 4, 'ID': 14, 'IE': 4, 'IL': 5, 'IM': 2, 'IN': 8, 'IO': 1, 'IQ': 5, 'IR': 8, 
                                'IS': 6, 'IT': 7, 'JE': 3, 'JM': 2, 'JO': 2, 'JP': 2, 'KE': 4, 'KG': 5, 'KH': 7, 
                                'KI': 4, 'KM': 7, 'KN': 4, 'KP': 8, 'KR': 5, 'KW': 3, 'KY': 1, 'KZ': 7, 'LA': 9, 
                                'LB': 2, 'LC': 3, 'LI': 3, 'LK': 5, 'LR': 2, 'LS': 2, 'LT': 2, 'LU': 2, 'LV': 2, 
                                'LY': 7, 'MA': 8, 'MC': 2, 'MD': 11, 'ME': 11, 'MF': 5, 'MG': 3, 'MH': 4, 'MK': 7, 
                                'ML': 1, 'MM': 6, 'MN': 1, 'MO': 2, 'MP': 1, 'MQ': 2, 'MR': 4, 'MS': 1, 'MT': 3, 
                                'MU': 2, 'MV': 4, 'MW': 3, 'MX': 5, 'MY': 1, 'MZ': 0, 'NA': 3, 'NC': 1, 'NE': 1, 
                                'NF': 1, 'NG': 4, 'NI': 3, 'NL': 5, 'NO': 4, 'NP': 10, 'NR': 5, 'NU': 3, 'NZ': 6, 
                                'OM': 2, 'PA': 5, 'PE': 3, 'PF': 2, 'PG': 4, 'PH': 5, 'PK': 5, 'PL': 4, 'PM': 1, 
                                'PN': 1, 'PR': 1, 'PS': 5, 'PT': 2, 'PW': 2, 'PY': 0, 'QA': 2, 'RE': 3, 'RO': 4, 
                                'RS': 5, 'RU': 7, 'RW': 3, 'SA': 3, 'SB': 5, 'SC': 4, 'SD': 6, 'SE': 1, 'SG': 1, 
                                'SH': 3, 'SI': 8, 'SJ': 1, 'SK': 0, 'SL': 3, 'SM': 4, 'SN': 2, 'SO': 2, 'SR': 2, 
                                'SS': 4, 'ST': 1, 'SV': 1, 'SX': 5, 'SY': 4, 'SZ': 2, 'TC': 2, 'TD': 4, 'TF': 2, 
                                'TG': 2, 'TH': 1, 'TJ': 7, 'TK': 2, 'TL': 4, 'TM': 2, 'TN': 6, 'TO': 1, 'TR': 5, 
                                'TT': 2, 'TV': 4, 'TW': 5, 'TZ': 4, 'UA': 2, 'UG': 9, 'UM': 3, 'US': 3, 'UY': 2, 
                                'UZ': 3, 'VA': 3, 'VC': 4, 'VE': 8, 'VG': 1, 'VI': 1, 'VN': 7, 'VU': 0, 'WF': 2, 
                                'WS': 3, 'YE': 7, 'YT': 2, 'ZA': 4, 'ZM': 3, 'ZW': 1}
#1.)
        for code, expected_count in expected_counts.items():
            actual_count = len(self.all_updates.all.get(code, []))
            self.assertEqual(actual_count, expected_count, 
                f"Incorrect updates total for country code {code}. Expected {expected_count}, got {actual_count}.")

    # @unittest.skip("")
    def test_updates_alpha(self):
        """ Testing __getitem__ function that allows the updates class to be subscriptable, using a variety of alpha-2 country codes. """
        test_alpha_bt = "BT" #Bhutan
        test_alpha_dj = "DJ" #Djibouti
        test_alpha_hn = "HND" #Honduras
        test_alpha_yt = "175" #Mayotte
        test_alpha_fj_gh_gn = "FJ, GHA, 324" #Fiji, Ghana and Guinea
        test_alpha_error_1 = "XX" #should raise value error
        test_alpha_error_2 = "abcdefg" #should raise value error
        test_alpha_error_3 = "aa" #should raise value error
        test_alpha_error_4 = False #should raise type error
        test_alpha_error_5 = 1234 #should raise type error
        test_alpha_error_6 = 1.06 #should raise type error
#1.) 
        test_alpha_bt_updates = self.all_updates[test_alpha_bt] #Bhutan
        test_alpha_bt_updates_expected = {"BT": [{"Change": "Change of spelling of BT-43; Update List Source.", "Description of Change": "", "Date Issued": "2020-11-24", 
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BT."}, 
            {"Change": "Correction of the romanization system label.", "Description of Change": "", "Date Issued": "2018-11-26", 
             "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BT."},
            {"Change": "Change of spelling of BT-13, BT-45; update list source.", "Description of Change": "", "Date Issued": "2016-11-15",
             "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BT."},
            {"Change": "Update List Source.", "Description of Change": "", "Date Issued": "2015-11-27",
             "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BT."},
            {"Change": "Update List Source.", "Description of Change": "", "Date Issued": "2014-11-03",
             "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BT."}]}
        
        self.assertEqual(test_alpha_bt_updates, test_alpha_bt_updates_expected, 
            f"Expected and observed output objects for get function do not match:\n{test_alpha_bt_updates}")
#2.) 
        test_alpha_dj_updates = self.all_updates[test_alpha_dj] #Djibouti
        test_alpha_dj_updates_expected = {"DJ": [{"Change": "Correction of the Code Source.", "Description of Change": "", "Date Issued": "2020-11-24", 
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:DJ."},
            {"Change": "Change of spelling of DJ-OB in ara.", "Description of Change": "", "Date Issued": "2016-11-15", 
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:DJ."},
            {"Change": "Add romanization system for Arabic; typographical correction of DJ-AS; update List Source.", "Description of Change": "", "Date Issued": "2015-11-27",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:DJ."},
            {"Change": "Update List Source.", "Description of Change": "", "Date Issued": "2014-11-03",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:DJ."},
            {"Change": "Language adjustment and source list update.", "Description of Change": "", "Date Issued": "2011-12-13 (corrected 2011-12-15)",
            "Source": "Newsletter II-3 - https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-3_2011-12-13.pdf."},
            {"Change": "Subdivisions added: DJ-AR Arta.", "Description of Change": "Change of generic term for administrative divisions. Addition of new region 'Arta'. New list source and code source.",
            "Date Issued": "2005-09-13", "Source": "Newsletter I-7 - https://web.archive.org/web/20081218103217/http://www.iso.org/iso/iso_3166-2_newsletter_i-7_en.pdf."}]}     

        self.assertEqual(test_alpha_dj_updates, test_alpha_dj_updates_expected, 
            f"Expected and observed output objects for get function do not match:\n{test_alpha_dj_updates}")
#3.) 
        test_alpha_hn_updates = self.all_updates[test_alpha_hn] #Honduras
        test_alpha_hn_updates_expected = {"HN": [{"Change": "Comment taken into account and source list update.", "Description of Change": "",
            "Date Issued": "2011-12-13 (corrected 2011-12-15)", "Source": "Newsletter II-3 - https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-3_2011-12-13.pdf."}]}
        
        self.assertEqual(test_alpha_hn_updates, test_alpha_hn_updates_expected, 
            f"Expected and observed output objects for get function do not match:\n{test_alpha_hn_updates}")
#4.) 
        test_alpha_yt_updates = self.all_updates[test_alpha_yt] #Mayotte
        test_alpha_yt_updates_expected = {"YT": [{"Change": "Modification of remark part 2.",
            "Description of Change": "", "Date Issued": "2022-11-29", "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:YT."}, 
            {"Change": "Modification of remark part 2.", 
             "Description of Change": "", "Date Issued": "2018-11-26", "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:YT."}]}

        self.assertEqual(test_alpha_yt_updates, test_alpha_yt_updates_expected, 
            f"Expected and observed output objects for get function do not match:\n{test_alpha_yt_updates}")
#5.)
        test_alpha_fj_gh_gn_updates = self.all_updates[test_alpha_fj_gh_gn] #Fiji, Ghana, Guinea
        test_alpha_fj_gh_gn_updates_expected_1 = {
            "Change": "Reinstatement of provinces deleted due to a technical glitch.",
            "Description of Change": "",
            "Date Issued": "2016-11-22",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:FJ."
            }
        test_alpha_fj_gh_gn_updates_expected_2 = {
            "Change": "Correction of the Code Source.",
            "Description of Change": "",
            "Date Issued": "2020-11-24",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GH."
            }
        test_alpha_fj_gh_gn_updates_expected_3 = {
            "Change": "Correction of the Code Source.",
            "Description of Change": "",
            "Date Issued": "2020-11-24",
            "Source": "Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GN."
            }
        
        self.assertEqual(len(test_alpha_fj_gh_gn_updates), 3, 
            f"Expected there to be 3 updates in output object, got {len(test_alpha_fj_gh_gn_updates)}.")
        self.assertEqual(list(test_alpha_fj_gh_gn_updates), ["FJ", "GH", "GN"])
        for code in test_alpha_fj_gh_gn_updates:
            for row in test_alpha_fj_gh_gn_updates[code]:
                self.assertEqual(list(row.keys()), ["Change", "Description of Change", "Date Issued", "Source"], f"Columns from output do not match expected\n{list(row.keys())}.")
                self.assertIsInstance(row, dict, f"Output object should be of type dict, got {type(row)}.")
        self.assertEqual(test_alpha_fj_gh_gn_updates["FJ"][0], test_alpha_fj_gh_gn_updates_expected_1, "Expected and observed outputs do not match.")
        self.assertEqual(test_alpha_fj_gh_gn_updates["GH"][0], test_alpha_fj_gh_gn_updates_expected_2, "Expected and observed outputs do not match.")
        self.assertEqual(test_alpha_fj_gh_gn_updates["GN"][0], test_alpha_fj_gh_gn_updates_expected_3, "Expected and observed outputs do not match.")
#6.)
        with self.assertRaises(ValueError):
            self.all_updates[test_alpha_error_1]
        with self.assertRaises(ValueError):
            self.all_updates[test_alpha_error_2]
        with self.assertRaises(ValueError):
            self.all_updates[test_alpha_error_3]
#7.)
        with self.assertRaises(TypeError):
            self.all_updates[test_alpha_error_4]
        with self.assertRaises(TypeError):
            self.all_updates[test_alpha_error_5]
        with self.assertRaises(TypeError):
            self.all_updates[test_alpha_error_6]

    # @unittest.skip("")
    def test_updates_year(self):
        """ Testing year function that returns all ISO 3166 updates for input year/years, year range or greater than/less than input year. """
        test_year_2019 = "2019"
        test_year_2003 = "2003"
        test_year_2000_2001_2002 = "2000,2001,2002"
        test_year_gt_2021 = ">2021"
        test_year_2004_2008 = "2004-2008"
        test_year_1999_2002 = "2002-1999"
        test_year_not_equal_2019 = "<>2019"
        test_year_not_equal_2005_2009 = "<>2005,2009"
        test_year_error1 = "1234" #ValueError
        test_year_error2 = "abcdef" #ValueError
        test_year_error3 = ">2009<>" #ValueError
        test_year_error4 = 8.99 #TypeError
        test_year_error5 = 12345 #TypeError
        test_year_error6 = True #TypeError
#1.)
        test_year_2019_updates = self.all_updates.year(test_year_2019)
        test_year_2019_expected_keys = ["BN", "BQ", "CN", "ET", "GB", "GH", "GR", "IN", "IT", "LA", "LK", "MA", "MD", "ME", "MH", "MK", 
                                        "MR", "NO", "NP", "PK", "SB", "SL", "SY", "TZ"]

        #ponytail: floor not exact count - the data file is refreshed automatically, entries only ever get added
        self.assertGreaterEqual(len(test_year_2019_updates), 24,
            f"Expected at least 24 updates in output object, got {len(test_year_2019_updates)}.")
        self.assertLessEqual(set(test_year_2019_expected_keys), set(test_year_2019_updates),
            f"Expected country codes missing from output:\n{set(test_year_2019_expected_keys) - set(test_year_2019_updates)}.")
        for update in test_year_2019_updates:
            for row in range(0, len(test_year_2019_updates[update])):
                self.assertEqual(datetime.strptime(test_year_2019_updates[update][row]["Date Issued"], '%Y-%m-%d').year, 2019, 
                    f"Expected year of updates output to be 2019, got {test_year_2019_updates[update][row]['Date Issued']}.")
#2.)
        test_year_2003_updates = self.all_updates.year(test_year_2003)
        test_year_2003_expected_keys = ["BW", "CH", "CZ", "LY", "MY", "SN", "TN", "TZ", "UG", "VE"]

        self.assertGreaterEqual(len(test_year_2003_updates), 10,
            f"Expected at least 10 updates in output object, got {len(test_year_2003_updates)}.")
        self.assertLessEqual(set(test_year_2003_expected_keys), set(test_year_2003_updates),
            f"Expected country codes missing from output:\n{set(test_year_2003_expected_keys) - set(test_year_2003_updates)}.")
        for update in test_year_2003_updates:
            for row in range(0, len(test_year_2003_updates[update])):
                self.assertEqual(datetime.strptime(test_year_2003_updates[update][row]['Date Issued'], '%Y-%m-%d').year, 2003, 
                    f"Expected year of updates output to be 2003, got {test_year_2003_updates[update][row]['Date Issued']}.")  
#3.) 
        test_year_2000_2001_2002_updates = self.all_updates.year(test_year_2000_2001_2002)
        test_year_2000_2001_2002_expected_keys = ['AE', 'AL', 'AO', 'AZ', 'BD', 'BG', 'BI', 'BJ', 'BY', 'CA', 'CD', 'CN', 'CV', 'CZ', 
                                                  'DO', 'EC', 'ER', 'ES', 'ET', 'FR', 'GB', 'GE', 'GN', 'GT', 'HR', 'ID', 'IN', 'IR', 
                                                  'IT', 'KG', 'KH', 'KP', 'KR', 'KZ', 'LA', 'MA', 'MD', 'MO', 'MU', 'MW', 'NG', 'NI', 
                                                  'PH', 'PL', 'PS', 'RO', 'RU', 'SI', 'TJ', 'TL', 'TM', 'TR', 'TW', 'UG', 'UZ', 'VE', 
                                                  'VN', 'YE']
        
        self.assertGreaterEqual(len(test_year_2000_2001_2002_updates), 58,
            f"Expected at least 58 updates in output object, got {len(test_year_2000_2001_2002_updates)}.")
        self.assertLessEqual(set(test_year_2000_2001_2002_expected_keys), set(test_year_2000_2001_2002_updates),
            f"Expected country codes missing from output:\n{set(test_year_2000_2001_2002_expected_keys) - set(test_year_2000_2001_2002_updates)}.")
        for update in test_year_2000_2001_2002_updates:
            for row in range(0, len(test_year_2000_2001_2002_updates[update])):
                self.assertIn(datetime.strptime(test_year_2000_2001_2002_updates[update][row]["Date Issued"], '%Y-%m-%d').year, [2000,2001,2002], 
                    f"Expected year of updates output to be either 2000, 2001 or 2002, got {test_year_2000_2001_2002_updates[update][row]['Date Issued']}.")    
#4.)
        test_year_gt_2021_updates = self.all_updates.year(test_year_gt_2021)
        test_year_gt_2021_expected_keys = ['BO', 'BS', 'CI', 'CN', 'DZ', 'ET', 'FI', 'FM', 'FR', 'GB', 'GP', 'GT', 'HU', 'ID', 'IN', 'IQ', 'IR', 'IS', 'KH', 
                                           'KP', 'KR', 'KZ', 'LT', 'LV', 'ME', 'MQ', 'MX', 'NL', 'NP', 'NZ', 'PA', 'PH', 'PL', 'RE', 'RU', 'SI', 'SS', 'TR', 'VE', 'YT']

        self.assertGreaterEqual(len(test_year_gt_2021_updates), 40,
            f"Expected at least 40 updates in output object, got {len(test_year_gt_2021_updates)}.")
        self.assertLessEqual(set(test_year_gt_2021_expected_keys), set(test_year_gt_2021_updates),
            f"Expected country codes missing from output:\n{set(test_year_gt_2021_expected_keys) - set(test_year_gt_2021_updates)}.")
        for update in test_year_gt_2021_updates:
            for row in range(0, len(test_year_gt_2021_updates[update])):
                self.assertTrue(datetime.strptime(test_year_gt_2021_updates[update][row]['Date Issued'], '%Y-%m-%d').year >= 2021, 
                    f"Expected year of updates output to be greater than or equal to 2021, got {test_year_gt_2021_updates[update][row]['Date Issued']}.")
#5.)
        test_year_2004_2008_updates = self.all_updates.year(test_year_2004_2008)
        test_year_2004_2008_updates_expected_keys = ['AD', 'AF', 'AG', 'AL', 'AU', 'BA', 'BB', 'BG', 'BH', 'BL', 'CI', 'CN', 'CO', 'CZ', 'DJ', 'DM', 'DO', 'EG', 
                                                     'FR', 'GB', 'GD', 'GE', 'GG', 'GL', 'GN', 'GP', 'HT', 'ID', 'IM', 'IR', 'IT', 'JE', 'KE', 'KN', 'KP', 'KW', 
                                                     'LB', 'LC', 'LI', 'LR', 'MA', 'MD', 'ME', 'MF', 'MG', 'MK', 'MT', 'NG', 'NP', 'NR', 'PF', 'PS', 'PW', 'RE', 
                                                     'RS', 'RU', 'RW', 'SB', 'SC', 'SD', 'SG', 'SI', 'SM', 'TD', 'TF', 'TN', 'TO', 'TV', 'UG', 'VC', 'VN', 'YE', 
                                                     'ZA']

        self.assertGreaterEqual(len(test_year_2004_2008_updates), 73,
            f"Expected at least 73 updates in output object, got {len(test_year_2004_2008_updates)}.")
        self.assertLessEqual(set(test_year_2004_2008_updates_expected_keys), set(test_year_2004_2008_updates),
            f"Expected country codes missing from output:\n{set(test_year_2004_2008_updates_expected_keys) - set(test_year_2004_2008_updates)}.")
        for update in test_year_2004_2008_updates:
            for row in range(0, len(test_year_2004_2008_updates[update])):
                self.assertTrue((datetime.strptime(test_year_2004_2008_updates[update][row]["Date Issued"], '%Y-%m-%d').year >= 2004) and \
                                (datetime.strptime(test_year_2004_2008_updates[update][row]["Date Issued"], '%Y-%m-%d').year <= 2008), 
                            f"Expected year of updates output to be between 2004 and 2008, got {test_year_2004_2008_updates[update][row]['Date Issued']}.")
#6.)
        test_year_1999_2002_updates = self.all_updates.year(test_year_1999_2002)
        test_year_1999_2002_updates_expected_keys = ['AE', 'AL', 'AO', 'AZ', 'BD', 'BG', 'BI', 'BJ', 'BY', 'CA', 'CD', 'CN', 'CV', 'CZ', 'DO', 'EC', 'ER', 'ES', 'ET', 
                                                     'FR', 'GB', 'GE', 'GN', 'GT', 'HR', 'ID', 'IN', 'IR', 'IT', 'KG', 'KH', 'KP', 'KR', 'KZ', 'LA', 'MA', 'MD', 'MO', 
                                                     'MU', 'MW', 'NG', 'NI', 'PH', 'PL', 'PS', 'RO', 'RU', 'SI', 'TJ', 'TL', 'TM', 'TR', 'TW', 'UG', 'UZ', 'VE', 'VN', 
                                                     'YE']

        self.assertGreaterEqual(len(test_year_1999_2002_updates), 58,
            f"Expected at least 58 updates in output object, got {len(test_year_1999_2002_updates)}.")
        self.assertLessEqual(set(test_year_1999_2002_updates_expected_keys), set(test_year_1999_2002_updates),
            f"Expected country codes missing from output:\n{set(test_year_1999_2002_updates_expected_keys) - set(test_year_1999_2002_updates)}.")
        for update in test_year_1999_2002_updates:
            for row in range(0, len(test_year_1999_2002_updates[update])):
                self.assertTrue((datetime.strptime(test_year_1999_2002_updates[update][row]["Date Issued"], '%Y-%m-%d').year >= 1999) and \
                                (datetime.strptime(test_year_1999_2002_updates[update][row]["Date Issued"], '%Y-%m-%d').year <= 2002), 
                            f"Expected year of updates output to be between 1999 and 2002, got {test_year_1999_2002_updates[update][row]['Date Issued']}.")
#7.)  
        test_year_not_equal_2019_updates = self.all_updates.year(test_year_not_equal_2019)
        test_year_not_equal_2019_updates_total = 0

        for update in test_year_not_equal_2019_updates:
            for row in range(0, len(test_year_not_equal_2019_updates[update])):
                #convert year in Date Issued column to string of year, remove "corrected" date if applicable
                current_updates_year = extract_date(test_year_not_equal_2019_updates[update][row]["Date Issued"]).year
                test_year_not_equal_2019_updates_total+=1
                self.assertTrue(current_updates_year != 2019, f"Expected year of updates output to not equal 2019, got {test_year_not_equal_2019_updates[update][row]['Date Issued']}.")
        
        self.assertEqual(test_year_not_equal_2019_updates_total, 885, f"Expected 885 updates in output object, got {test_year_not_equal_2019_updates_total}.")
#8.)
        test_year_not_equal_2005_2009_updates = self.all_updates.year(test_year_not_equal_2005_2009)
        test_year_not_equal_2005_2009_updates_total = 0

        for update in test_year_not_equal_2005_2009_updates:
            for row in range(0, len(test_year_not_equal_2005_2009_updates[update])):
                #convert year in Date Issued column to string of year, remove "corrected" date if applicable
                current_updates_year = extract_date(test_year_not_equal_2005_2009_updates[update][row]["Date Issued"]).year
                test_year_not_equal_2005_2009_updates_total+=1
                self.assertTrue(current_updates_year != 2005 and current_updates_year != 2009, f"Expected year of updates output to not equal 2005 or 2009, got {test_year_not_equal_2005_2009_updates[update][row]['Date Issued']}.")

        self.assertEqual(test_year_not_equal_2005_2009_updates_total, 896, f"Expected 896 updates in output object, got {test_year_not_equal_2005_2009_updates_total}.")
#9.)
        with self.assertRaises(ValueError):
            self.all_updates.year(test_year_error1) #1234
        with self.assertRaises(ValueError):
            self.all_updates.year(test_year_error2) #abcdef
        with self.assertRaises(ValueError):
            self.all_updates.year(test_year_error3) #>2009<>
#10.)
        with self.assertRaises(TypeError):
            self.all_updates.year(test_year_error4) #8.99
        with self.assertRaises(TypeError):
            self.all_updates.year(test_year_error5) #12345
        with self.assertRaises(TypeError):
            self.all_updates.year(test_year_error6) #True

    # @unittest.skip("")
    @patch('iso3166_updates.iso3166_updates.sys.stdout', new_callable=io.StringIO)
    def test_updates_search(self, mock_stdout):
        """ Testing the search function that returns the updates per input search terms. """
        test_search_australia = "AU-NSW"
        test_search_parishes = "parishes"
        test_search_governorates = "governorates"
        test_search_date = "2024-02-29"
        test_search_date_2 = "2021-11-25,2023-11-23"
        test_search_addition_deletion = "Addition,Deletion"
        test_search_subdivision = "subdivision,region"
        test_search_zzz = "zzz"
        test_search_blahblah = "blahblahstan"
        test_search_error1 = ["Belfast,Dublin,Donegal"]
        test_search_error2 = 12345
        test_search_error3 = True
#1.)
        test_search_australia_updates = self.all_updates.search(test_search_australia)
        expected_search_australia_updates = [{'Country Code': 'AU', 'Change': 'Codes: New South Wales: AU-NS -> AU-NSW. Queensland: AU-QL -> AU-QLD. Tasmania: AU-TS -> AU-TAS. Victoria: AU-VI -> AU-VIC. Australian Capital Territory: AU-CT -> AU-ACT.', 
                                            'Description of Change': 'Change of subdivision code in accordance with Australian Standard AS 4212-1994.', 'Date Issued': '2004-03-08', 
                                            'Source': 'Newsletter I-6 - https://web.archive.org/web/20120112041245/http://www.iso.org/iso/iso_3166-2_newsletter_i-6_en.pdf.', 'Match Score': 100}]

        self.assertEqual(test_search_australia_updates, expected_search_australia_updates, f"Expected and observed search output do not match:\n{test_search_australia_updates}")
#2.)
        test_search_parishes_updates = self.all_updates.search(test_search_parishes, likeness_score=80)
        expected_search_parishes_updates = [{'Country Code': 'AD', 'Change': 'Subdivisions added: 7 parishes.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 'Date Issued': '2007-04-17', 
                                             'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                             {'Country Code': 'AG', 'Change': 'Subdivisions added: 6 parishes, 1 dependency.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 
                                             'Date Issued': '2007-04-17', 'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                             {'Country Code': 'BB', 'Change': 'Subdivisions added: 11 parishes.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 'Date Issued': '2007-04-17', 
                                             'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                             {'Country Code': 'DM', 'Change': 'Subdivisions added: 10 parishes.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 'Date Issued': '2007-04-17', 
                                             'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                             {'Country Code': 'GD', 'Change': 'Subdivisions added: 6 parishes, 1 dependency.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 'Date Issued': '2007-04-17', 
                                             'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                             {'Country Code': 'KN', 'Change': 'Subdivisions added: 2 states, 14 parishes.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 'Date Issued': '2007-04-17', 
                                             'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                             {'Country Code': 'VC', 'Change': 'Subdivisions added: 6 parishes.', 'Description of Change': 'Addition of the administrative subdivisions and of their code elements.', 'Date Issued': '2007-04-17', 
                                             'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}]

        self.assertEqual(test_search_parishes_updates, expected_search_parishes_updates, f"Expected and observed search output do not match:\n{test_search_parishes_updates}")
#3.)
        test_search_governorates_updates = self.all_updates.search(test_search_governorates)
        expected_search_governorates_updates = [{'Country Code': 'BH', 'Change': 'Subdivision layout: 12 regions -> 5 governorates.', 'Description of Change': 'Modification of the administrative structure.', 'Date Issued': '2007-04-17', 
                                                 'Source': 'Newsletter I-8 - https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf.', 'Match Score': 100}, 
                                                 {'Country Code': 'GN', 'Change': 'Change Subdivision category special zone to governorate (GN-C); change governorates to administrative regions; update List Source.', 
                                                 'Description of Change': '', 'Date Issued': '2014-10-30', 'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:GN.', 'Match Score': 100}, 
                                                 {'Country Code': 'OM', 'Change': 'Change of subdivision category from region to governorate for OM-BA, OM-DA, OM-SH, OM-WU, OM-ZA; change of subdivision code from OM-BA to OM-BJ, from OM-SH to OM-SJ; change of spelling of OM-BJ, OM-SJ; addition of governorates OM-BS, OM-SS; addition of local variations of OM-MA, OM-ZU; update List Source.', 
                                                 'Description of Change': '', 'Date Issued': '2015-11-27', 'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:OM.', 'Match Score': 100}, 
                                                 {'Country Code': 'PS', 'Change': 'Subdivisions added: 16 governorates.', 'Description of Change': 'Administrative division taken into account.', 'Date Issued': '2011-12-13 (corrected 2011-12-15)', 
                                                 'Source': 'Newsletter II-3 - https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-3_2011-12-13.pdf.', 'Match Score': 100}, 
                                                 {'Country Code': 'YE', 'Change': "Subdivisions added: YE-DA Aḑ Ḑāli'. YE-AM 'Amrān.", 'Description of Change': 'Addition of two governorates.', 'Date Issued': '2002-12-10', 
                                                 'Source': 'Newsletter I-4 - https://web.archive.org/web/20081218103210/http://www.iso.org/iso/iso_3166-2_newsletter_i-4_en.pdf.', 'Match Score': 100}]

        self.assertEqual(test_search_governorates_updates, expected_search_governorates_updates, f"Expected and observed search output do not match:\n{test_search_governorates_updates}")
#4.)
        test_search_date_updates = self.all_updates.search(test_search_date, include_match_score=False) 
        expected_search_date_updates = {'BO': [{'Change': 'Change of short name upper case: replace the parentheses with a comma.', 'Description of Change': '', 'Date Issued': '2024-02-29', 
                                              'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:BO.'}], 
                                        'FM': [{'Change': 'Change of short name upper case: replace the parentheses with a comma and correct the remark in English of the entry of Micronesia (Federated States of) (removing duplicated text).', 
                                              'Description of Change': '', 'Date Issued': '2024-02-29', 'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:FM.'}], 
                                        'IR': [{'Change': 'Change of short name upper case: replace the parentheses with a comma.', 'Description of Change': '', 'Date Issued': '2024-02-29', 
                                              'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:IR.'}], 
                                        'KP': [{'Change': 'Change of short name upper case in eng: replace the parentheses with a comma.', 'Description of Change': '', 'Date Issued': '2024-02-29', 
                                              'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:KP.'}], 
                                        'VE': [{'Change': 'Change of short name upper case: replace the parentheses with a comma.', 'Description of Change': '', 'Date Issued': '2024-02-29', 
                                              'Source': 'Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:VE.'}]}

        self.assertEqual(test_search_date_updates, expected_search_date_updates, f"Expected and observed search output do not match:\n{test_search_date}")
#5.)
        test_search_date_updates_2 = self.all_updates.search(test_search_date_2)
        self.assertGreaterEqual(len(test_search_date_updates_2), 23, f"Expected at least 23 search outputs, got {len(test_search_date_updates_2)}")
#6.)
        test_search_addition_deletion_updates = self.all_updates.search(test_search_addition_deletion)
        #updates matching both terms are returned once
        self.assertGreaterEqual(len(test_search_addition_deletion_updates), 282, f"Expected at least 282 search outputs, got {len(test_search_addition_deletion_updates)}")
#7.)
        test_search_subdivision_region_updates = self.all_updates.search(test_search_subdivision)
        self.assertGreaterEqual(len(test_search_subdivision_region_updates), 183, f"Expected at least 183 search outputs, got {len(test_search_subdivision_region_updates)}")
#8.)
        test_search_zzz_updates = self.all_updates.search(test_search_zzz)
        self.assertEqual(test_search_zzz_updates, [], f"Expected no search outputs, got {test_search_zzz_updates}")
#9.)
        test_search_blah_updates = self.all_updates.search(test_search_blahblah)
        self.assertEqual(test_search_blah_updates, [], f"Expected no search outputs, got {test_search_blah_updates}")
#10.)
        with self.assertRaises(TypeError):
            self.all_updates.search(test_search_error1) #["Belfast,Dublin,Donegal"]
        with self.assertRaises(TypeError):
            self.all_updates.search(test_search_error2) #12345
        with self.assertRaises(TypeError):
            self.all_updates.search(test_search_error3) #True
#11.)
        with self.assertRaises(ValueError):
            self.all_updates.search(test_search_australia, likeness_score=150) #likeness_score=150
        with self.assertRaises(ValueError):
            self.all_updates.search(test_search_australia, likeness_score=0) #likeness_score=0

    # @unittest.skip("")
    @patch('iso3166_updates.iso3166_updates.sys.stdout', new_callable=io.StringIO)
    def test_updates_search_fuzzy(self, mock_stdout):
        """ Testing fuzzy/partial search behaviour and edge cases for the search() function. """
#1.) include_match_score=False returns a dict keyed by country code with no "Match Score" key in values
        result_no_score = self.all_updates.search("governorates", include_match_score=False)
        self.assertIsInstance(result_no_score, dict, "Expected dict return when include_match_score=False.")
        for country_code, entries in result_no_score.items():
            for entry in entries:
                self.assertNotIn("Match Score", entry, f"Match Score key should not be present in entry for {country_code}.")
#2.) include_match_score=True (default) returns a list sorted by Match Score descending
        result_with_score = self.all_updates.search("parishes", likeness_score=80)
        self.assertIsInstance(result_with_score, list, "Expected list return when include_match_score=True.")
        scores = [entry["Match Score"] for entry in result_with_score]
        self.assertEqual(scores, sorted(scores, reverse=True), "Results should be sorted by Match Score descending.")
#3.) lower likeness_score threshold yields >= results than higher threshold for same fuzzy term
        results_low = self.all_updates.search("governorate", likeness_score=70)
        results_high = self.all_updates.search("governorate", likeness_score=95)
        self.assertGreaterEqual(len(results_low), len(results_high),
            "Lower likeness_score should return at least as many results as a higher one.")
#4.) multi-term where one term matches nothing: only results for matching term are returned
        results_mixed = self.all_updates.search("zzzzz,parishes", likeness_score=80)
        results_parishes_only = self.all_updates.search("parishes", likeness_score=80)
        self.assertEqual(results_mixed, results_parishes_only,
            "Multi-term search with one no-match term should return same results as single matching term.")
#5.) country-scoped Updates instance restricts search results to that country
        au_updates = Updates("AU", custom_updates_filepath=os.path.join("tests", "test-iso3166-updates.json"))
        au_results = au_updates.search("NSW")
        for entry in au_results:
            self.assertEqual(entry["Country Code"], "AU",
                f"Country-scoped search should return only AU entries, got: {entry['Country Code']}.")
#6.) likeness_score=101 raises ValueError
        with self.assertRaises(ValueError):
            self.all_updates.search("parishes", likeness_score=101)

    # @unittest.skip("")
    def test_updates_date_range(self):
        """ Testing the date range function that returns all updates within a specified date range. """
        test_date_range1 = "2002-10-05,2004-12-15"
        test_date_range2 = "2007-01-01,2007-12-25"
        test_date_range3 = "2013-09-11"
        test_date_range4 = "12/04/2015,07/05/2010" 
        test_date_range5 = "1996-04-03,1996-05-03"
        test_error_date_range1 = "2019-08-16"
        test_error_date_range2 = "05-10-2008"
        test_error_date_range3 = "2002-10-05,2004-12-15,2019-08-16"
#1.)
        test_date_range1_updates = self.all_updates.date_range(test_date_range1) #2002-10-05,2004-12-15
        test_date_range1_updates_expected = ['AF', 'AL', 'AU', 'BI', 'BW', 'CA', 'CH', 'CN', 'CO', 'CZ', 'EC', 'ES', 'ET', 'GE', 'ID', 
                                             'IN', 'KG', 'KH', 'KP', 'KZ', 'LA', 'LY', 'MA', 'MD', 'MU', 'MY', 'RO', 'SI', 'SN', 'TJ', 
                                             'TL', 'TM', 'TN', 'TW', 'TZ', 'UG', 'UZ', 'VE', 'YE', 'ZA']
        
        for country_code, updates in test_date_range1_updates.items():
            for update in updates:
                current_updates_date = extract_date(update["Date Issued"])
                self.assertTrue(datetime.strptime("2002-10-05", "%Y-%m-%d") <= current_updates_date <= datetime.strptime("2004-12-15", "%Y-%m-%d"), 
                    f"Expected update of object to be between the dates 2002-10-05 and 2004-12-15, got date {current_updates_date}.")        
        self.assertEqual(list(test_date_range1_updates), test_date_range1_updates_expected, 
            f"Expected and observed country code objects do not match:\n{list(test_date_range1_updates)}.")
#2.)
        test_date_range2_updates = self.all_updates.date_range(test_date_range2) #2007-01-01,2007-12-25
        test_date_range2_updates_expected = ['AD', 'AG', 'BA', 'BB', 'BG', 'BH', 'BL', 'CI', 'CZ', 'DM', 'DO', 'EG', 'FR', 'GB', 'GD', 'GE', 'GG', 
                                             'GN', 'GP', 'HT', 'IM', 'IR', 'IT', 'JE', 'KE', 'KN', 'KW', 'LB', 'LC', 'LI', 'LR', 'ME', 'MF', 'MK', 
                                             'MT', 'NR', 'PF', 'PW', 'RE', 'RS', 'RU', 'RW', 'SB', 'SC', 'SD', 'SG', 'SM', 'TD', 'TF', 'TO', 'TV', 
                                             'UG', 'VC', 'YE', 'ZA']

        for country_code, updates in test_date_range2_updates.items():
            for update in updates:
                current_updates_date = extract_date(update["Date Issued"])
                self.assertTrue(datetime.strptime("2007-01-01", "%Y-%m-%d") <= current_updates_date <= datetime.strptime("2007-12-25", "%Y-%m-%d"), 
                    f"Expected update of object to be between the dates 2005-08-09 and 2005-09-19, got date {current_updates_date}.")    
        self.assertEqual(list(test_date_range2_updates), test_date_range2_updates_expected, 
            f"Expected and observed country code objects do not match:\n{list(test_date_range2_updates)}.")
#3.)
        test_date_range3_updates = self.all_updates.date_range(test_date_range3) #2013-09-11
        test_date_range3_updates_expected = ['AD', 'AE', 'AF', 'AG', 'AI', 'AL', 'AM', 'AO', 'AQ', 'AS', 'AT', 'AU', 'AW', 'AX', 'AZ', 'BA', 'BB', 'BD', 'BE', 'BF', 'BG', 'BH', 'BI', 
                                             'BJ', 'BL', 'BM', 'BN', 'BO', 'BQ', 'BR', 'BS', 'BT', 'BV', 'BW', 'BY', 'BZ', 'CA', 'CC', 'CD', 'CG', 'CH', 'CI', 'CK', 'CL', 'CM', 'CN', 
                                             'CO', 'CR', 'CU', 'CV', 'CW', 'CX', 'CY', 'CZ', 'DE', 'DJ', 'DM', 'DO', 'DZ', 'EC', 'EE', 'EG', 'EH', 'ER', 'ES', 'ET', 'FI', 'FJ', 'FK', 
                                             'FM', 'FO', 'FR', 'GA', 'GB', 'GD', 'GE', 'GF', 'GG', 'GH', 'GI', 'GL', 'GM', 'GN', 'GP', 'GQ', 'GR', 'GS', 'GT', 'GU', 'GW', 'GY', 'HK', 
                                             'HM', 'HT', 'HU', 'ID', 'IE', 'IL', 'IM', 'IN', 'IO', 'IQ', 'IR', 'IS', 'IT', 'JE', 'JM', 'JO', 'JP', 'KE', 'KG', 'KH', 'KI', 'KM', 'KN', 
                                             'KP', 'KR', 'KW', 'KY', 'KZ', 'LA', 'LB', 'LC', 'LI', 'LK', 'LR', 'LS', 'LT', 'LU', 'LV', 'LY', 'MA', 'MC', 'MD', 'ME', 'MF', 'MG', 'MH', 
                                             'MK', 'ML', 'MM', 'MN', 'MO', 'MP', 'MQ', 'MR', 'MS', 'MT', 'MU', 'MV', 'MW', 'MX', 'NA', 'NC', 'NE', 'NF', 'NG', 'NI', 'NL', 'NO', 'NP', 
                                             'NR', 'NU', 'NZ', 'OM', 'PA', 'PE', 'PF', 'PG', 'PH', 'PK', 'PL', 'PM', 'PN', 'PR', 'PS', 'PT', 'PW', 'QA', 'RE', 'RO', 'RS', 'RU', 'RW', 
                                             'SA', 'SB', 'SC', 'SD', 'SI', 'SJ', 'SL', 'SM', 'SO', 'SR', 'SS', 'ST', 'SV', 'SX', 'SY', 'SZ', 'TC', 'TD', 'TF', 'TG', 'TH', 'TJ', 'TK', 
                                             'TL', 'TN', 'TR', 'TT', 'TV', 'TW', 'TZ', 'UA', 'UG', 'UM', 'US', 'UY', 'UZ', 'VA', 'VC', 'VE', 'VG', 'VI', 'VN', 'WF', 'WS', 'YE', 'YT', 
                                             'ZA', 'ZM', 'ZW']

        for country_code, updates in test_date_range3_updates.items():
            for update in updates:
                current_updates_date = extract_date(update["Date Issued"])
                self.assertTrue(datetime.strptime("2013-09-11", "%Y-%m-%d") <= current_updates_date <= datetime.today(), 
                    f"Expected update of object to be between the dates 2013-09-11 and today's date, got date {current_updates_date}.")   
        self.assertEqual(list(test_date_range3_updates), test_date_range3_updates_expected, 
            f"Expected and observed country code objects do not match:\n{list(test_date_range3_updates)}.")
#4.)
        test_date_range4_updates = self.all_updates.date_range(test_date_range4, sort_by_date="dateAsc") #12/04/2015,07/05/2010, sort output ascending
        test_date_range4_updates_country_codes_expected = ['AD', 'AF', 'AG', 'AL', 'AO', 'AR', 'AT', 'AW', 'AX', 'AZ', 'BA', 'BB', 'BD', 
                                                           'BE', 'BF', 'BG', 'BI', 'BL', 'BN', 'BO', 'BQ', 'BS', 'BT', 'BV', 'BW', 'BY', 
                                                           'BZ', 'CA', 'CF', 'CG', 'CL', 'CM', 'CR', 'CU', 'CV', 'CW', 'CY', 'DE', 'DJ', 
                                                           'DK', 'DM', 'DO', 'DZ', 'EC', 'EE', 'EG', 'ER', 'ES', 'ET', 'FI', 'FJ', 'FM', 
                                                           'FR', 'GA', 'GB', 'GD', 'GH', 'GL', 'GM', 'GN', 'GQ', 'GR', 'GT', 'GY', 'HN', 
                                                           'HR', 'HT', 'HU', 'ID', 'IE', 'IL', 'IN', 'IQ', 'IR', 'IT', 'JE', 'JM', 'JO', 
                                                           'KE', 'KG', 'KH', 'KI', 'KM', 'KN', 'KP', 'KR', 'KW', 'LA', 'LC', 'LI', 'LK', 
                                                           'LS', 'LT', 'LU', 'LV', 'LY', 'MA', 'MC', 'MD', 'ME', 'MF', 'MG', 'MH', 'MK', 
                                                           'MM', 'MR', 'MV', 'MW', 'MX', 'NA', 'NE', 'NG', 'NL', 'NO', 'NP', 'NR', 'NU', 
                                                           'NZ', 'OM', 'PA', 'PE', 'PG', 'PH', 'PK', 'PL', 'PS', 'PT', 'QA', 'RO', 'RS', 
                                                           'RU', 'SA', 'SB', 'SC', 'SD', 'SE', 'SH', 'SI', 'SM', 'SN', 'SO', 'SR', 'SS', 
                                                           'SV', 'SX', 'SY', 'TC', 'TD', 'TJ', 'TL', 'TM', 'TN', 'TR', 'TZ', 'UA', 'UG', 
                                                           'UM', 'US', 'UY', 'VA', 'VC', 'VE', 'VN', 'WS', 'YE', 'ZM']
        test_date_range4_updates_country_codes_observed = []

        for updates in test_date_range4_updates:
            #append country code of each object
            test_date_range4_updates_country_codes_observed.append(updates["Country Code"])

            current_updates_date = extract_date(updates["Date Issued"])
            self.assertTrue(datetime.strptime("2010-05-07", "%Y-%m-%d") <= current_updates_date <= datetime.strptime("2015-04-12", "%Y-%m-%d"), 
                f"Expected update of object to be between the dates 2010-05-07 and 2015-04-12, got date {current_updates_date}.")   
            self.assertEqual(list(updates), ["Country Code", "Change", "Description of Change", "Date Issued", "Source"], f"Expected and observed attributes list do not match\n{list(updates)}.")

        #sort observed list of country codes
        test_date_range4_updates_country_codes_observed = sorted(set(test_date_range4_updates_country_codes_observed))

        self.assertEqual(test_date_range4_updates_country_codes_observed, test_date_range4_updates_country_codes_expected, 
            f"Expected and observed country code objects do not match:\n{test_date_range4_updates_country_codes_observed}.")
#5.)
        test_date_range5_updates = self.all_updates.date_range(test_date_range5, sort_by_date="dateDesc") #1996-04-03,1996-05-03, sort output descending
        test_date_range5_updates_expected = ['VA']

        #sorting returns a flat list even when only one country matches
        self.assertIsInstance(test_date_range5_updates, list, f"Expected sorted output to be a list, got {type(test_date_range5_updates)}.")
        for update in test_date_range5_updates:
            current_updates_date = extract_date(update["Date Issued"])
            self.assertTrue(datetime.strptime("1996-04-03", "%Y-%m-%d") <= current_updates_date <= datetime.strptime("1996-05-03", "%Y-%m-%d"), 
                f"Expected update of object to be between the dates 1996-04-03 and 1996-05-03, got date {current_updates_date}.")   
        self.assertEqual(sorted({update["Country Code"] for update in test_date_range5_updates}), test_date_range5_updates_expected, 
            f"Expected and observed country code objects do not match:\n{test_date_range5_updates}.")
#6.) test_error_date_range1 and test_error_date_range2 are NOT errors — single date and DD-MM-YYYY are valid
        test_date_range_single = self.all_updates.date_range(test_error_date_range1)
        self.assertIsInstance(test_date_range_single, dict, "Expected single date input to return a dict of results.")
        test_date_range_ddmmyyyy = self.all_updates.date_range(test_error_date_range2)
        self.assertIsInstance(test_date_range_ddmmyyyy, dict, "Expected DD-MM-YYYY date input to return a dict of results.")
        with self.assertRaises(ValueError):
            self.all_updates.date_range(test_error_date_range3)
#7.)
        with self.assertRaises(TypeError):
            self.all_updates.date_range(False)
        with self.assertRaises(TypeError):
            self.all_updates.date_range(10.5)
        with self.assertRaises(TypeError):
            self.all_updates.date_range(2390)

    # @unittest.skip("")
    def test_custom_updates(self):
        """ Testing custom updates object are correctly added to main iso3166-updates.json object. """
        test_custom_updates_japan = {"Change": "New change for Japan!", "Date Issued": "2025-01-01", "Description of Change": "Blahblahblah", "Source": ""}
        test_custom_updates_mali = {"Change": "Subdivision deletion for Mali.", "Date Issued": "16-08-2025", "Description of Change": "Very important ISO 3166 deletion."}
        test_custom_updates_nauru = {"Change": "New change for Nauru!", "Date Issued": "01/01/2026", "Description of Change": "Very important ISO 3166 changes."}
        test_custom_updates_serbia = {"Change": "Brand new subdivision added.", "Date Issued": "2027-02-02", "Description of Change": "Just a lil small change, no biggie.", "Source": "https://example.rs"}
        test_custom_updates_sudan = {"Change": "Change without Date Issued. Error should be raised."}
        test_custom_updates_tajikistan = {"Date Issued": "Date Issued without Change. Error should be raised."}
#1.)    
        self.all_updates.custom_update("JP", custom_update_object=test_custom_updates_japan, save_new=True, save_new_filename=self.custom_updates_filepath)
        self.assertIn(test_custom_updates_japan, self.all_updates.all["JP"], "Expected new custom update for JP to be in main updates JSON.")
#2.)
        self.all_updates.custom_update("ML", custom_update_object=test_custom_updates_mali, save_new=True, save_new_filename=self.custom_updates_filepath)
        self.assertIn(test_custom_updates_mali, self.all_updates.all["ML"], "Expected new custom update for ML to be in main updates JSON.")
#3.)
        self.all_updates.custom_update("NRU", custom_update_object=test_custom_updates_nauru, save_new=True, save_new_filename=self.custom_updates_filepath)
        self.assertIn(test_custom_updates_nauru, self.all_updates.all["NR"], "Expected new custom update for NR to be in main updates JSON.")
#4.)
        self.all_updates.custom_update("688", change=test_custom_updates_serbia["Change"], date_issued=test_custom_updates_serbia["Date Issued"], 
            description_of_change=test_custom_updates_serbia["Description of Change"], source=test_custom_updates_serbia["Source"], save_new=True, save_new_filename=self.custom_updates_filepath)
        self.assertIn(test_custom_updates_serbia, self.all_updates.all["RS"], "Expected new custom update for RS to be in main updates JSON.")
#5.)
        self.all_updates.custom_update("JP", custom_update_object=test_custom_updates_japan, delete=1, save_new=True, save_new_filename=self.custom_updates_filepath)
        self.all_updates.custom_update("ML", custom_update_object=test_custom_updates_mali, delete=1, save_new=True, save_new_filename=self.custom_updates_filepath)
        self.all_updates.custom_update("NRU", custom_update_object=test_custom_updates_nauru, delete=1, save_new=True, save_new_filename=self.custom_updates_filepath)
        self.all_updates.custom_update("688", custom_update_object=test_custom_updates_serbia, delete=1, save_new=True, save_new_filename=self.custom_updates_filepath)
#6.)
        with self.assertRaises(ValueError):
            self.all_updates.custom_update("AA")
        with self.assertRaises(ValueError):
            self.all_updates.custom_update("TV", change="Brand new change", date_issued="2025-2025-2025")
        with self.assertRaises(ValueError):
            self.all_updates.custom_update("SD", custom_update_object=test_custom_updates_sudan, save_new=True, save_new_filename=self.custom_updates_filepath)
        with self.assertRaises(ValueError):
            self.all_updates.custom_update("TJ", custom_update_object=test_custom_updates_tajikistan, save_new=True, save_new_filename=self.custom_updates_filepath)
        with self.assertRaises((ValueError, TypeError)):
            self.all_updates.custom_update(123)
#7.)
        with self.assertRaises(TypeError):
            self.all_updates.custom_update("SD", change=test_custom_updates_sudan)
        with self.assertRaises(TypeError):
            self.all_updates.custom_update("BE", change=123)
        with self.assertRaises(TypeError):
            self.all_updates.custom_update("BE", change="Valid change", date_issued=False)
        with self.assertRaises(TypeError):
            self.all_updates.custom_update("BE", change="Valid change", date_issued="Valid date", description_of_change=9.02)
        with self.assertRaises(TypeError):
            self.all_updates.custom_update("BE", change="Valid change", date_issued="Valid date", description_of_change="Valid desc", source=100)

    # @unittest.skip("")
    def test_validate_updates_dates(self):
        """ Testing each date and corrected date in updates JSON is in valid YYYY-MM-DD format. """
#1.)
        for country in self.all_updates.all:
            for update in range(0, len(self.all_updates.all[country])):
                current_date = self.all_updates.all[country][update]["Date Issued"]

                #extract the original and corrected date from attribute, if applicable
                match = re.search(r"\d{4}-\d{2}-\d{2}", current_date)  
                corrected_match = re.search(r"\(corrected (\d{4}-\d{2}-\d{2})\)", current_date) 

                #find matching date and corrected date
                if match:
                    original_date = match.group(0) 
                else:
                    original_date = None  
                if corrected_match:
                    corrected_date = corrected_match.group(1)  # Extract corrected date
                else:
                    corrected_date = None  # No corrected date found

                #auxiliary function to validate date format
                def is_valid_date(date_str):
                    try:
                        datetime.strptime(date_str, "%Y-%m-%d")
                        return True
                    except ValueError:
                        return False

                #validate original date
                if original_date:
                    self.assertTrue(is_valid_date(original_date), f"Date in country {country} is not in valid YYYY-MM-DD format: {original_date}.")
                    self.assertLessEqual(datetime.strptime(original_date, "%Y-%m-%d").date(), date.today(), f"Expected no future publication dates, got: {original_date}.") #*****

                #validate corrected date, if applicable
                if corrected_date:
                    self.assertTrue(is_valid_date(corrected_date), f"Corrected date in country {country} is not in valid YYYY-MM-DD format: {corrected_date}.")
                    self.assertLessEqual(datetime.strptime(corrected_date, "%Y-%m-%d").date(), date.today(), f"Expected no future publication dates, got: {corrected_date}.")

    # @unittest.skip("")
    @patch('iso3166_updates.iso3166_updates.requests.get')
    @patch('iso3166_updates.iso3166_updates.sys.stdout', new_callable=io.StringIO)
    def test_check_for_updates(self, mock_stdout, mock_get): 
        """ Testing functionality that pulls the latest object from repo and compares with object in current version of software. """
        #build a minimal fake response that matches the shape expected by check_for_updates()
        fake_json = {code: entries for code, entries in self.all_updates.all.items()}
        mock_response = unittest.mock.MagicMock()
        mock_response.json.return_value = fake_json
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.all_updates.check_for_updates()
        
#1.) Return type is a dict with the expected keys
        self.assertIsInstance(result, dict,
            f"Expected check_for_updates() to return a dict, got {type(result)}.")
        for key in ("updates_found", "total_updates", "total_countries", "updates"):
            self.assertIn(key, result,
                f"Expected key '{key}' to be present in check_for_updates() result.")
#2.) Field types
        self.assertIsInstance(result["updates_found"], bool,
            "Expected 'updates_found' to be a bool.")
        self.assertIsInstance(result["total_updates"], int,
            "Expected 'total_updates' to be an int.")
        self.assertIsInstance(result["total_countries"], int,
            "Expected 'total_countries' to be an int.")
        self.assertIsInstance(result["updates"], dict,
            "Expected 'updates' to be a dict.")
#3.) since_date parameter: invalid format should raise ValueError
        with self.assertRaises(ValueError):
            self.all_updates.check_for_updates(since_date="2024/01/01")
        with self.assertRaises(ValueError):
            self.all_updates.check_for_updates(since_date="not-a-date")
#4.) since_version parameter: invalid format should raise ValueError
        with self.assertRaises(ValueError):
            self.all_updates.check_for_updates(since_version="abc")
        with self.assertRaises(ValueError):
            self.all_updates.check_for_updates(since_version="1.2.3.4")
#5.) since_date filters records — no results expected for a future date
        future_result = self.all_updates.check_for_updates(since_date="2099-01-01")
        self.assertFalse(future_result["updates_found"],
            "Expected no updates found for a future since_date.")
        self.assertEqual(future_result["total_updates"], 0,
            "Expected total_updates to be 0 for a future since_date.")

    # @unittest.skip("")
    def test_updates_str(self):
        """ Testing __str__ function returns correct string representation for class object. """
        self.assertEqual(str(self.all_updates), f"Instance of ISO 3166 Updates class: Version {self.all_updates.__version__}.", 
                f"Expected and observed string output for class instance do not match:\n{str(self.all_updates)}.")

    def test_updates_repr(self):
        """ Testing __repr__ function returns correct object representation for class object. """
        #version read from the instance, so the test doesn't depend on which release is installed
        self.assertEqual(repr(self.all_updates), f"<Updates(version={self.all_updates.__version__!r}, countries_loaded=250, total_updates=910, source_file='test-iso3166-updates.json')>",
                f"Expected and observed object representation for class instance do not match:\n{repr(self.all_updates)}.")

    # @unittest.skip("")
    def test_updates_sizeof(self):
        """ Testing size_mb returns the data file's size & sys.getsizeof works on the class object. """
        self.assertGreaterEqual(self.all_updates.size_mb, 0.319, f"Expected size_mb to be at least 0.319 MB, got {self.all_updates.size_mb}.")
        self.assertIsInstance(sys.getsizeof(self.all_updates), int)
        
    def test_history(self):
        """ history() returns every update mentioning a subdivision code, matched exactly. """
        updates = [{"Change": "Subdivisions added: FR-75C Paris.", "Description of Change": "", "Date Issued": "2016-11-15", "Source": ""},
                   {"Change": "Name change: FR-75 Paris.", "Description of Change": "", "Date Issued": "2014-11-03", "Source": ""},
                   {"Change": "Deletion of FR-751.", "Description of Change": "Code FR-75 kept.", "Date Issued": "2010-06-30", "Source": ""}]
        self.all_updates.all = {"FR": updates, "DE": [{"Change": "Addition of DE-BY.", "Description of Change": "", "Date Issued": "2011-01-01", "Source": ""}]}
        self.assertEqual(self.all_updates.history("fr-75"), {"FR": [updates[1], updates[2]]})
        self.assertEqual(self.all_updates.history("FR-75C"), {"FR": [updates[0]]})
        self.assertEqual(self.all_updates.history("ES-M"), {})
        with self.assertRaises(ValueError):
            self.all_updates.history("FR")
        with self.assertRaises(TypeError):
            self.all_updates.history(75)

    def test_review_fixes(self):
        """ Unpadded numeric codes, corrected dates in year(), empty search() type, custom_update() order/warning & missing release tags. """
        #numeric codes don't need zero padding
        self.assertEqual(list(self.all_updates["4"]), ["AF"])
        #year() matches an update on its corrected date's year, like date_range()
        corrected = {"Change": "C.", "Description of Change": "", "Date Issued": "2011-12-13 (corrected 2012-01-05)", "Source": ""}
        self.all_updates.all = {"VN": [corrected]}
        self.assertEqual(self.all_updates.year("2012"), {"VN": [corrected]})
        self.assertEqual(self.all_updates.year("2011"), {"VN": [corrected]})
        self.assertEqual(self.all_updates.year("<>2011,2012"), {})
        #an empty search result has the same type as a non-empty one
        self.assertEqual(self.all_updates.search("zzzzqqq", include_match_score=False), {})
        self.assertEqual(self.all_updates.search("zzzzqqq"), [])
        #a new update is placed in date order, and saving the bundled data file warns
        iso = Updates(custom_updates_filepath=os.path.join("tests", "test-iso3166-updates.json"))
        iso.custom_update("FR", change="Test change.", date_issued="2016-01-01", save_new=True, save_new_filename=self.custom_updates_filepath)
        dates = [update["Date Issued"][:10] for update in iso.all["FR"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        bundled = Updates()
        with patch("iso3166_updates.iso3166_updates._write_json_atomic"), self.assertWarns(UserWarning):
            bundled.custom_update("FR", change="Test change.", date_issued="2016-01-01")
        #a version with no release tag is an error, not "no updates"
        response = requests.Response()
        response.status_code = 404
        with patch("iso3166_updates.iso3166_updates._fetch_remote_json", side_effect=requests.exceptions.HTTPError(response=response)):
            with self.assertRaises(ValueError):
                self.all_updates.check_for_updates(since_version="1.8.8")

    # @unittest.skip("")
    def test_updates_len(self):
        """ Testing __len__ function returns the correct length for the updates object. """
        self.assertGreaterEqual(len(self.all_updates), 910, f"Expected the length of updates object to be at least 910, got {len(self.all_updates)}.")

    # @unittest.skip("")
    def test_updates_contains(self):
        """ Testing __contains__ function returns the correct output for object. """
        self.assertTrue("US" in self.all_updates, "Expected US updates data to be in object.")
        self.assertTrue("LU" in self.all_updates, "Expected LU updates data to be in object.")
        self.assertTrue("VU" in self.all_updates, "Expected VU updates data to be in object.")
        self.assertFalse("AA" in self.all_updates, "Expected AA updates data to be in object.")
        self.assertFalse("ZZ" in self.all_updates, "Expected ZZ updates data to be in object.")

    # @unittest.skip("")
    def test_last_updated(self):
        """ Testing last_updated property returns the most recent Date Issued across the dataset. """
#1.)
        result = self.all_updates.last_updated

        self.assertIsInstance(result, str,
            f"Expected last_updated to return a string, got {type(result)}.")
        self.assertRegex(result, r"^\d{4}-\d{2}-\d{2}$",
            f"Expected last_updated to be in YYYY-MM-DD format, got {result}.")
#2.)
        # Confirm the returned date is >= every other Date Issued in the dataset
        for code, entries in self.all_updates.all.items():
            for update in entries:
                raw = update["Date Issued"].split("(")[0].strip().split(" ")[0].strip()
                if re.match(r"^\d{4}-\d{2}-\d{2}$", raw):
                    self.assertGreaterEqual(result, raw,
                        f"last_updated {result} should be >= {raw} (country {code}).")
#3.)
        # Value should match the known most-recent record in the test dataset
        self.assertEqual(result, "2026-08-26",
            f"Expected last_updated to be '2026-08-26', got {result}.")

    # @unittest.skip("")
    def test_change_type(self):
        """ Testing change_type() method filters updates correctly by type. """
#1.) Return type is dict (Map)
        additions = self.all_updates.change_type("addition")
        deletions = self.all_updates.change_type("deletion")
        corrections = self.all_updates.change_type("correction")
        amendments = self.all_updates.change_type("amendment")

        for result, label in [(additions, "addition"), (deletions, "deletion"),
                               (corrections, "correction"), (amendments, "amendment")]:
            self.assertIsInstance(result, dict,
                f"Expected change_type('{label}') to return a dict, got {type(result)}.")
#2.) All keys are valid alpha-2 codes; values are non-empty lists
        for code, entries in additions.items():
            self.assertIsNotNone(countries.get(alpha_2=code),
                f"Expected alpha-2 key {code} in additions to be a valid country code.")
            self.assertIsInstance(entries, list, "Expected each value to be a list.")
            self.assertGreater(len(entries), 0, f"Expected non-empty list for {code}.")
#3.) Each matched entry for 'addition' actually contains addition-related text
        addition_keywords = re.compile(
            r"(subdivisions? added|addition|added)", re.IGNORECASE
        )
        for code, entries in additions.items():
            for update in entries:
                combined = f"{update.get('Change','')} {update.get('Description of Change','')}"
                self.assertTrue(addition_keywords.search(combined),
                    f"Expected addition keyword in update for {code}: {combined[:100]}.")
#4.) Dot-notation access via Map
        if "AF" in additions:
            self.assertIsInstance(additions["AF"], list,
                "Expected Map dot-notation access to work for additions['AF'].")
#5.) Combined types return >= either individual type
        combined = self.all_updates.change_type("correction,amendment")
        combined_count = sum(len(v) for v in combined.values())
        correction_count = sum(len(v) for v in corrections.values())
        amendment_count = sum(len(v) for v in amendments.values())
        self.assertGreaterEqual(combined_count, correction_count,
            "Combined correction+amendment count should be >= corrections alone.")
        self.assertGreaterEqual(combined_count, amendment_count,
            "Combined correction+amendment count should be >= amendments alone.")
#6.) Case-insensitive input
        upper_result = self.all_updates.change_type("ADDITION")
        self.assertEqual(sorted(upper_result.keys()), sorted(additions.keys()),
            "Expected change_type() to be case-insensitive.")
#7.) Error cases
        with self.assertRaises(TypeError):
            self.all_updates.change_type(123)
        with self.assertRaises(TypeError):
            self.all_updates.change_type(["addition"])
        with self.assertRaises(ValueError):
            self.all_updates.change_type("unknown_type")
        with self.assertRaises(ValueError):
            self.all_updates.change_type("addition,badtype")

    # @unittest.skip("")
    def test_stats(self):
        """ Testing stats() method returns a correct high-level summary of the dataset. """
#1.) Return type and keys
        result = self.all_updates.stats()

        self.assertIsInstance(result, dict,
            f"Expected stats() to return a dict, got {type(result)}.")
        for key in ("total_updates", "total_countries", "year_range", "most_updated_country",
                    "most_common_change_type", "last_updated"):
            self.assertIn(key, result, f"Expected key '{key}' to be present in stats() result.")
#2.) total_updates matches len()
        self.assertEqual(result["total_updates"], len(self.all_updates),
            f"Expected total_updates {result['total_updates']} to match len() {len(self.all_updates)}.")
#3.) total_countries matches the number of countries with at least one update
        self.assertEqual(result["total_countries"], sum(1 for entries in self.all_updates.all.values() if entries),
            "Expected total_countries to match the number of countries with at least one update.")
#4.) year_range is a two-element list of ints with min <= max
        self.assertIsInstance(result["year_range"], list,
            f"Expected year_range to be a list, got {type(result['year_range'])}.")
        self.assertEqual(len(result["year_range"]), 2,
            f"Expected year_range to have 2 elements, got {len(result['year_range'])}.")
        self.assertIsInstance(result["year_range"][0], int, "Expected year_range[0] to be int.")
        self.assertIsInstance(result["year_range"][1], int, "Expected year_range[1] to be int.")
        self.assertLessEqual(result["year_range"][0], result["year_range"][1],
            "Expected year_range[0] <= year_range[1].")
        # Dataset covers from 1996 onwards
        self.assertGreaterEqual(result["year_range"][0], 1990,
            f"Expected earliest year >= 1990, got {result['year_range'][0]}.")
#5.) most_updated_country is a valid alpha-2 code
        self.assertIsNotNone(countries.get(alpha_2=result["most_updated_country"]),
            f"Expected most_updated_country '{result['most_updated_country']}' to be a valid alpha-2 code.")
#6.) most_common_change_type is one of the known types
        self.assertIn(result["most_common_change_type"],
            {"addition", "deletion", "correction", "amendment", "unknown"},
            f"Unexpected most_common_change_type: {result['most_common_change_type']}.")
#7.) last_updated is consistent with last_updated property
        self.assertEqual(result["last_updated"], self.all_updates.last_updated,
            "Expected stats()['last_updated'] to equal .last_updated property.")
#8.) Country-scoped instance yields stats restricted to that country
        au_updates = Updates("AU", custom_updates_filepath=os.path.join("tests", "test-iso3166-updates.json"))
        au_stats = au_updates.stats()
        self.assertEqual(au_stats["total_countries"], 1,
            f"Expected 1 country for AU-scoped Updates, got {au_stats['total_countries']}.")
        self.assertEqual(au_stats["most_updated_country"], "AU",
            f"Expected most_updated_country to be 'AU', got {au_stats['most_updated_country']}.")

    # @unittest.skip("")
    def test_save_to_file(self):
        """ Testing save_to_file() method persists the in-memory dataset to a JSON file. """
        os.makedirs(self.test_export_folder, exist_ok=True)
        output_path = os.path.join(self.test_export_folder, "test_output.json")
#1.) Basic write — file should be created and parseable JSON
        self.all_updates.save_to_file(output_path)
        self.assertTrue(os.path.isfile(output_path),
            f"Expected output file to be created at {output_path}.")
        with open(output_path, "r", encoding="utf-8") as f:
            saved_data = json.load(f)
        self.assertIsInstance(saved_data, dict,
            f"Expected saved JSON to be a dict, got {type(saved_data)}.")
#2.) The saved content matches the in-memory dataset
        self.assertEqual(sorted(saved_data.keys()), sorted(self.all_updates.all.keys()),
            "Expected saved JSON keys to match in-memory dataset keys.")
#3.) Overwrite works without error
        self.all_updates.save_to_file(output_path)
        self.assertTrue(os.path.isfile(output_path),
            "Expected file to still exist after overwrite.")
#4.) TypeError on non-string filepath
        with self.assertRaises(TypeError):
            self.all_updates.save_to_file(123)
        with self.assertRaises(TypeError):
            self.all_updates.save_to_file(None)
#5.) OSError when directory does not exist
        with self.assertRaises(OSError):
            self.all_updates.save_to_file("/nonexistent_dir/abc/output.json")

    # @unittest.skip("")
    def test_async_updates(self):
        """ Testing AsyncUpdates class initialises correctly and proxies synchronous methods. """
        import asyncio
        from iso3166_updates import AsyncUpdates
#1.) Instantiate
        async_iso = AsyncUpdates()
        self.assertIsNotNone(async_iso, "Expected AsyncUpdates to instantiate without error.")
#2.) Synchronous attributes are accessible via pass-through
        self.assertEqual(len(async_iso), len(self.all_updates),
            "Expected AsyncUpdates.__len__ to match Updates.__len__.")
        self.assertIn("US", async_iso,
            "Expected 'US' to be accessible via AsyncUpdates.__contains__.")
        self.assertIsInstance(async_iso.all, dict,
            "Expected AsyncUpdates.all to return a dict.")
        self.assertEqual(async_iso.size_mb, Updates().size_mb)
        self.assertEqual(async_iso.history("FR-75"), Updates().history("FR-75"))
#3.) async check_for_updates() returns the same structured dict
        result = asyncio.run(async_iso.check_for_updates())
        self.assertIsInstance(result, dict,
            f"Expected async check_for_updates() to return a dict, got {type(result)}.")
        for key in ("updates_found", "total_updates", "total_countries", "updates"):
            self.assertIn(key, result,
                f"Expected key '{key}' in async check_for_updates() result.")

    # @unittest.skip("")
    def test_iso31663(self):
        """ Testing Iso31663 class provides read-only access to ISO 3166-3 formerly used country codes. """
        from iso3166_updates import Iso31663
        iso3 = Iso31663()
#1.) Instantiation succeeds and .all returns a dict
        self.assertIsNotNone(iso3, "Expected Iso31663 to instantiate without error.")
        self.assertIsInstance(iso3.all, dict,
            f"Expected Iso31663.all to return a dict, got {type(iso3.all)}.")
#2.) Known entries are present
        for code in ("DDDE", "YUCS", "CSHH", "SUHH", "ZRCD"):
            self.assertIn(code, iso3,
                f"Expected '{code}' to be in Iso31663 dataset.")
#3.) Lookup by alpha-4 code returns a Map with expected fields
        ddde = iso3["DDDE"]
        self.assertIsInstance(ddde, dict,
            f"Expected Iso31663['DDDE'] to return a dict, got {type(ddde)}.")
        for field in ("Name", "Former_Alpha2", "Former_Alpha3", "Withdrawal_Date", "Current_Codes"):
            self.assertIn(field, ddde,
                f"Expected field '{field}' to be present in DDDE entry.")
        self.assertEqual(ddde["Former_Alpha2"], "DD",
            f"Expected DDDE Former_Alpha2 to be 'DD', got {ddde['Former_Alpha2']}.")
        self.assertIn("DE", ddde["Current_Codes"],
            "Expected 'DE' in DDDE Current_Codes.")
#4.) __len__ - bundled dataset contains exactly 31 formerly used codes
        self.assertEqual(len(iso3), 31,
            f"Expected Iso31663 to contain 31 entries, got {len(iso3)}.")
#5.) Invalid code raises ValueError (or KeyError)
        with self.assertRaises((ValueError, KeyError)):
            _ = iso3["XXXX"]
        with self.assertRaises((ValueError, KeyError)):
            _ = iso3[""]

    def test_package_exports(self):
        """ Testing `from iso3166_updates import *` only exports the public API and does not leak internal imports. """
        import iso3166_updates
#1.) __all__ is defined with exactly the public classes
        self.assertEqual(sorted(iso3166_updates.iso3166_updates.__all__),
            ["AsyncUpdates", "Iso31663", "Map", "Updates"],
            "Expected __all__ to list only the public classes.")
#2.) internal imports must NOT be leaked into the package namespace by star import
        for leaked in ("os", "sys", "re", "json", "copy", "asyncio", "requests", "fuzz", "lru_cache"):
            self.assertNotIn(leaked, iso3166_updates.__dict__.get("__all__", []),
                f"Internal name '{leaked}' should not be part of the public API.")

    def test_date_range_malformed_date(self):
        """ Testing date_range() skips records with an unparseable Date Issued instead of raising. """
        iso = Updates(custom_updates_filepath=os.path.join("tests", "test-iso3166-updates.json"))
        #inject records with a malformed Date Issued alongside valid ones, across two countries
        #(two countries ensures the sort branch, which only runs for >1 country, is exercised)
        iso.all = {
            "FR": [
                {"Change": "bad date row", "Description of Change": "", "Date Issued": "not-a-date", "Source": ""},
                {"Change": "valid row FR", "Description of Change": "", "Date Issued": "2020-06-15", "Source": ""},
            ],
            "DE": [
                {"Change": "valid row DE", "Description of Change": "", "Date Issued": "2020-03-01", "Source": ""},
            ],
        }
#1.) unsorted call should not raise and should return only the valid, in-range records
        result = iso.date_range("2020-01-01,2020-12-31")
        self.assertIn("FR", result, "Expected FR to be present in date_range output.")
        self.assertEqual(len(result["FR"]), 1,
            "Expected only the valid-dated FR record to be returned.")
        self.assertEqual(result["FR"][0]["Change"], "valid row FR",
            "Expected the malformed-date record to be skipped.")
#2.) the sort branch (triggered with >1 country) should also tolerate the malformed record without raising
        sorted_result = iso.date_range("2020-01-01,2020-12-31", sort_by_date="dateDesc")
        self.assertIsInstance(sorted_result, list,
            "Expected a sorted list when sort_by_date is set with multiple countries.")
        self.assertTrue(all(r["Change"] != "bad date row" for r in sorted_result),
            "Expected the malformed-date record to be excluded from the sorted output.")

    # @unittest.skip("")
    # @unittest.skip("")
    @patch('iso3166_updates.iso3166_updates.requests.get')
    @patch('iso3166_updates.iso3166_updates.sys.stdout', new_callable=io.StringIO)
    def test_check_for_updates_detects_new(self, mock_stdout, mock_get):
        """ Testing check_for_updates() reports records in the repo JSON missing from the local copy, and reuses the ETag cache on a 304. """
        import iso3166_updates.iso3166_updates as module
        module._remote_json_cache.clear()
        new_update = {"Change": "Brand new change.", "Description of Change": "", "Date Issued": "2099-01-01", "Source": ""}
        remote_json = json.loads(json.dumps(self.all_updates.all))
        remote_json["FR"].append(new_update)
        mock_response = unittest.mock.MagicMock(status_code=200, headers={"ETag": '"abc"'})
        mock_response.json.return_value = remote_json
        mock_get.return_value = mock_response
#1.)
        result = self.all_updates.check_for_updates()
        self.assertTrue(result["updates_found"], "Expected new remote update to be found.")
        self.assertEqual(result["updates"], {"FR": [new_update]})
#2.)
        mock_get.return_value = unittest.mock.MagicMock(status_code=304)
        self.assertEqual(self.all_updates.check_for_updates()["updates"], {"FR": [new_update]},
            "Expected cached JSON to be reused on a 304 Not Modified.")
        self.assertEqual(mock_get.call_args.kwargs["headers"], {"If-None-Match": '"abc"'})
        module._remote_json_cache.clear()

    # @unittest.skip("")
    def test_custom_update_filtered_instance_keeps_all_countries(self):
        """ Testing custom_update() on an instance created with country_code doesn't drop other countries from the saved file. """
        test_filepath = os.path.join(self.test_export_folder, "filtered-updates.json")
        shutil.copy(os.path.join("tests", "test-iso3166-updates.json"), test_filepath)
        filtered = Updates("FR", custom_updates_filepath=test_filepath)
        filtered.custom_update("FR", change="Custom FR change.", date_issued="2025-01-01")
        with open(test_filepath, encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(len(saved), len(self.all_updates.all), "Expected all countries to be kept in the saved file.")
        self.assertIn("Custom FR change.", [update["Change"] for update in saved["FR"]])
        with self.assertRaises(ValueError):
            filtered.custom_update("DE", change="Not loaded.", date_issued="2025-01-01")

    # @unittest.skip("")
    @patch('iso3166_updates.iso3166_updates.sys.stdout', new_callable=io.StringIO)
    def test_search_regressions(self, mock_stdout):
        """ Testing search() drops empty terms, de-duplicates multi-term matches and matches subdivision codes exactly. """
#1.)
        self.assertEqual(self.all_updates.search("zzzqqq,"), [], "Expected trailing comma not to match every update.")
        with self.assertRaises(ValueError):
            self.all_updates.search(" , ")
#2.)
        results = self.all_updates.search("addition,deletion")
        keys = [json.dumps(result, sort_keys=True) for result in results]
        self.assertEqual(len(keys), len(set(keys)), "Expected no duplicate search results.")
#3.)
        self.assertEqual([r["Country Code"] for r in self.all_updates.search("AU-NSW")], ["AU"])
        self.assertEqual(self.all_updates.search("AU-NS", likeness_score=50), self.all_updates.search("AU-NS"),
            "Expected subdivision code search to ignore the likeness score.")

    # @unittest.skip("")
    def test_kosovo(self):
        """ Testing Kosovo (XK/XKX) data is accessible even though it isn't in pycountry. """
        self.assertEqual(Updates.convert_to_alpha2("XKX"), "XK")
        self.assertIn("XK", self.all_updates["XK"])
        self.assertEqual(list(Updates("XK", custom_updates_filepath=os.path.join("tests", "test-iso3166-updates.json")).all), ["XK"])

    # @unittest.skip("")
    def test_year_and_date_range_regressions(self):
        """ Testing year() rejects ambiguous combined filters and date_range() doesn't mutate its input list. """
        with self.assertRaises(ValueError):
            self.all_updates.year(">2020,2010")
        with self.assertRaises(ValueError):
            self.all_updates.year("2005-2010,2015")
        dates = ["2020-01-01"]
        self.all_updates.date_range(dates)
        self.assertEqual(dates, ["2020-01-01"], "Expected input list not to be mutated.")

    # @unittest.skip("")
    def test_flatten(self):
        """ Testing flatten() converts a country-keyed object into a list with Country Code attributes. """
        year_2022 = self.all_updates.year("2022")
        flat = Updates.flatten(year_2022)
        self.assertEqual(len(flat), sum(len(updates) for updates in year_2022.values()))
        self.assertTrue(all(list(update)[0] == "Country Code" for update in flat))

    # @unittest.skip("")
    @patch('sys.stdout', new_callable=io.StringIO)
    def test_cli(self, mock_stdout):
        """ Testing the iso3166-updates command-line entry point outputs JSON. """
        from iso3166_updates.iso3166_updates import main
        main(["FR"])
        self.assertEqual(list(json.loads(mock_stdout.getvalue())), ["FR"])
        with self.assertRaises(SystemExit), patch('sys.stderr', new_callable=io.StringIO):
            main(["--year", "abc"])

    def tearDown(self):
        """ Delete instance of Updates class. """
        del self.all_updates
        shutil.rmtree(self.test_export_folder)
    
def extract_date(date_str: str) -> datetime:
    """
    Extract the original and corrected date from the Date Issued column,
    return Datetime object.

    Parameters
    ==========
    :date_str: str
        input publication date.

    Returns
    =======
    :parsed_date: datetime
        converted date as a datetime object.
    """
    #if date is 'corrected', parse new date 
    if "corrected" in date_str:
        cleaned = re.sub(r"[(].*[)]", "", date_str)
        cleaned = cleaned.replace(' ', '').replace('.', '').replace('\n', '')
        return datetime.strptime(cleaned, "%Y-%m-%d")
    #parse original date
    else:
        return datetime.strptime(date_str.replace('\n', ''), "%Y-%m-%d")
    
if __name__ == '__main__':
    #run all unit tests
    unittest.main(verbosity=2)