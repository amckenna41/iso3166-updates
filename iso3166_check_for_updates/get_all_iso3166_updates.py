import re
import os 
import unicodedata
from itertools import product
from difflib import SequenceMatcher
from datetime import datetime
import iso3166
from bs4 import BeautifulSoup, Tag
import pandas as pd
import time
import requests
import json
import random
import flag
from typing import Dict, List, Union, Tuple
from fake_useragent import UserAgent
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from fp.fp import FreeProxy
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from tqdm import tqdm
import xml.etree.ElementTree as ET
from xml.dom import minidom
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

#translation table converting the Unicode hyphen/dash family to an ASCII hyphen - the
#ISO Online Browsing Platform (OBP) renders subdivision codes with non-ASCII hyphens
#e.g U+2010 "‐" (MH‐ALK instead of MH-ALK), which breaks any downstream matching
#on the subdivision codes (XX-YY)
UNICODE_HYPHENS = str.maketrans({
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2212": "-", "\uFE63": "-", "\uFF0D": "-"
})

#issue date & canonical link of each ISO 3166-2 newsletter, wiki pages link the same newsletter in different ways & can misdate it (e.g MF)
NEWSLETTERS = {
    "I-1": ("2000-06-21", "https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_i-1_en.pdf"),
    "I-2": ("2002-05-21", "https://web.archive.org/web/20120131102127/http://www.iso.org/iso/iso_3166-2_newsletter_i-2_en.pdf"),
    "I-3": ("2002-08-20", "https://web.archive.org/web/20081218103236/http://www.iso.org/iso/iso_3166-2_newsletter_i-3_en.pdf"),
    "I-4": ("2002-12-10", "https://web.archive.org/web/20081218103210/http://www.iso.org/iso/iso_3166-2_newsletter_i-4_en.pdf"),
    "I-5": ("2003-09-05", "https://web.archive.org/web/20081218103244/http://www.iso.org/iso/iso_3166-2_newsletter_i-5_en.pdf"),
    "I-6": ("2004-03-08", "https://web.archive.org/web/20120112041245/http://www.iso.org/iso/iso_3166-2_newsletter_i-6_en.pdf"),
    "I-7": ("2005-09-13", "https://web.archive.org/web/20081218103217/http://www.iso.org/iso/iso_3166-2_newsletter_i-7_en.pdf"),
    "I-8": ("2007-04-17", "https://web.archive.org/web/20081218103230/http://www.iso.org/iso/iso_3166-2_newsletter_i-8_en.pdf"),
    "I-9": ("2007-11-28", "https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/newsletter_i-9.pdf"),
    "II-1": ("2010-02-03 (corrected 2010-02-19)", "https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-1_corrected_2010-02-19.pdf"),
    "II-2": ("2010-06-30", "https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-2_2010-06-30.pdf"),
    "II-3": ("2011-12-13 (corrected 2011-12-15)", "https://www.iso.org/files/live/sites/isoorg/files/archive/pdf/en/iso_3166-2_newsletter_ii-3_2011-12-13.pdf")
}

def normalise_newsletter(update: dict) -> dict:
    """ Set the issue date & link of an update sourced from an ISO 3166-2 newsletter, or the link of the 2007 second edition. """
    newsletter = re.match(r"Newsletter (I{1,2}-\d+)\b", update["Source"])
    if newsletter and newsletter[1] in NEWSLETTERS:
        date_issued, url = NEWSLETTERS[newsletter[1]]
        update["Date Issued"], update["Source"] = date_issued, f"{newsletter[0]} - {url}."
    elif update["Source"].startswith("ISO 3166-2:2007"):
        update["Source"] = "ISO 3166-2:2007 - https://www.iso.org/standard/39718.html."
    return update

def normalise_update(update: dict, country_code: str) -> dict:
    """
    Normalise a single ISO 3166-2 updates record, prior to it being exported or
    added to the updates object: any Unicode hyphens/dashes in its text attributes
    are converted to their ASCII equivalent, and any ISO OBP source URL is
    corrected to reference the update's own country code. Malformed subdivision codes
    (e.g "CZ 110", "KH24", "UG- 124") are corrected, and citations & editorial notes
    are removed from its text; the wording is otherwise left as published. The ISO OBP renders
    subdivision codes with non-ASCII hyphens e.g U+2010 "‐" (MH‐ALK instead of
    MH-ALK), which breaks any downstream matching on the subdivision codes, while
    OBP source URLs have previously pointed at another country's OBP page e.g
    https://www.iso.org/obp/ui/#iso:code:3166:ET filed under "HU".

    Parameters
    ==========
    :update: dict
        individual updates object with some/all of the attributes "Change",
        "Description of Change", "Date Issued" and "Source".
    :country_code: str
        ISO 3166-1 alpha-2 country code that the update is filed under.

    Returns
    =======
    :normalised_update: dict
        normalised copy of the input updates object.
    """
    normalised_update = dict(update)

    #convert any Unicode hyphens/dashes in the update's text attributes to ASCII
    for attribute in ("Change", "Description of Change", "Source"):
        if (isinstance(normalised_update.get(attribute), str)):
            normalised_update[attribute] = unicodedata.normalize("NFC", normalised_update[attribute].translate(UNICODE_HYPHENS))

    for attribute in ("Change", "Description of Change"):
        text = normalised_update.get(attribute)
        if not isinstance(text, str):
            continue
        #remove citations e.g " - 'Statoid Newsletter January 2008' - http://...", its link is only kept if the Source has none (e.g VA)
        citation = re.search(r"\s*-\s*'[^']*'\s*-\s*(https?://\S+?)\.?(?=\s|$)", text)
        if citation:
            text = text.replace(citation[0], "" if text[:citation.start()].endswith(".") else ".")
            source = normalised_update.get("Source", "")
            if source and "http" not in source:
                normalised_update["Source"] = f"{source.rstrip('.')} - {citation[1].replace('http://', 'https://')}."
        #remove notes by wiki editors e.g "(ISO's Online Browsing Platform dates this change 2007-09-21)"
        text = re.sub(r"\s*\(ISO's Online Browsing Platform[^)]*\)", "", text)
        #correct malformed codes of the country's subdivisions
        text = re.sub(rf"\b{country_code}(?:\s|-\s+)?(?=\d{{1,3}}\b)", f"{country_code}-", text)
        text = re.sub(rf",(?={country_code}-)", ", ", text)
        #1 quote style & no space before punctuation, ISO's text mixes them
        #quotes are paired so transliteration marks for ʿayn & hamza (e.g YE Şan‘ā’, PK ‘alāqah) are left as is
        text = re.sub(r"[“”\"]", "'", text)
        text = re.sub(r"(?<!\w)['‘]([^'‘’]+)['’](?!\w)", r"'\1'", text)
        normalised_update[attribute] = re.sub(r"\s+(?=[;,])", "", text)

    #enforce the update's own country code in any OBP source URL
    if (isinstance(normalised_update.get("Source"), str)):
        normalised_update["Source"] = re.sub(r"(iso:code:3166:)[A-Z]{2}",
            rf"\g<1>{country_code}", normalised_update["Source"])

    return normalised_update

def get_iso3166_updates(alpha_codes: str="", year: str="", export_filename: str="iso3166-updates", export_folder: str="iso3166-updates-output",
        alpha_codes_range: str="", concat_updates: bool=True, export_json: bool=True, export_csv: bool=True, export_xml: bool=False, verbose: bool=True, 
        use_selenium: bool=True, use_wiki: bool=True, include_remarks_data: bool=False, save_each_iteration=False, use_proxy: bool=False) -> Dict[str, Union[List[Dict], pd.DataFrame]]:
    """
    Get all listed changes/updates to a country's ISO 3166-2 subdivision codes/names. The two data
    sources for the updates data are via the "Changes" section on its wiki page as well as any listed
    updates on the official ISO website. A country's wiki page and section on ISO website follow the
    convention https://en.wikipedia.org/wiki/ISO_3166-2:XX and https://www.iso.org/obp/ui#iso:code:3166:XX,
    respectively, where XX is the 2 letter alpha-2 code for a country listed in the ISO 3166-1. The
    "Changes" section lists updates or changes to any ISO 3166-2 codes, including historical changes,
    according to the ISO newsletters which were released up until July 2013 but now are communicated
    via their online catalogue/Online Browsing Platform (OBP), or via a database, which usually costs
    money to subscribe to. The ISO newsletters are not easily discoverable and accessible online and 
    may require a subscription to the ISO 3166-2 database (https://www.iso.org/iso/updating_information.pdf), 
    with the ISO 3166 dataset itself costing around $330!

    Some countries have missing and or not up-to-date updates data on their wiki pages, so the
    country data from the official ISO website is also gathered using Selenium Chromedriver, prior
    to being scraped using BeautifulSoup, as the page requires Javascript to be run on page load.
    Some country updates mention a change to their remarks which are additional notes/supplementary
    info about changes to a country. These remarks are appended to the country description from
    the ISO page, depending on the value of the include_remarks_data parameter. Similarly, not all 
    the historic updates for a code are listed on the ISO site hence the combination of the wiki 
    and ISO pages, to get a full comprehensive dataset. 

    The earliest available changes are from the year 1996 and the latest changes are from the 
    current year.

    The updates data from the wiki page and ISO website are converted to a DataFrame with the
    columns: Change, Description of Change, Date Issued, and Source. These are concatenated before 
    being exported to a CSV and or JSON for further analysis. You can also get the updates from a 
    particular year, list of years, year range or updates greater than or less than a specified 
    year or not equal to a year, using the year parameter. All of the updates are ordered 
    alphabetically by their 2 letter ISO 3166-1 country code.

    Parameters
    ==========
    :alpha_codes: str (default="")
        single string or comma separated list of ISO 3166-1 alpha-2, alpha-3 or numeric country codes,
        to get the latest ISO 3166 updates from. Any alpha-3 or numeric codes input are converted to their
        alpha-2 equivalent. If no value passed into param then all updates for all ISO 3166-1 countries are retrieved.
    :year: str (default="")
        single string or comma separated list of 1 or more years to get the specific ISO 3166 updates from,
        per country. By default the year param will be empty meaning all changes/updates for all years
        will be retrieved. You can also pass in a year range (e.g 2010-2015) or a year to get all updates
        less than or greater than that specified year (e.g >2007, <2021), as well as all updates except
        for a specific year (e.g <>2009).
    :export_filename: str (default="iso3166-updates")
        filename for JSON and CSV output files of inputted country's ISO 3166 updates.
    :export_folder: str (default="iso3166-updates-output")
        folder name to store all csv and json outputs for all country's ISO 3166 updates.
    :alpha_codes_range: str (default="")
        a range of 2 ISO 3166-1 alpha-2, alpha-3 or numeric country codes to export the updates data from, 
        separated by a '-'. The code on the left hand side will be the starting alpha code and the code on 
        the right hand side will be the final alpha code to which the data is exported from, e.g AD-LV, 
        will export all updates data from Andorra to Latvia, alphabetically. Useful if a subset of codes 
        are required. If only a single alpha code input then it will serve as the starting country.
    :concat_updates: bool (default=True)
        if multiple alpha codes input, concatenate updates into one JSON and or CSV file (concat_updates=True) 
        or into separately named files in export folder (concat_updates=False). By default all country's 
        updates will be compiled into the same files.
    :export_json: bool (default=True)
        export all ISO 3166 updates for inputted countries into JSON format in export folder.
    :export_csv: bool (default=True)
        export all ISO 3166 updates for inputted countries into CSV format in export folder.
    :export_xml: bool (default=False)
        export all ISO 3166 updates for inputted countries into XML format in export folder.
    :verbose: bool (default=False)
        Set to 1 to print out progress of updates functionality, 0 will not print progress.
    :use_selenium: bool (default=True)
        Gather all updates data for each country from its official page on the ISO website which
        requires Python Selenium and Chromedriver. By default this data is pulled.
    :use_wiki: bool (default=True)
        Gather all updates data for each country from its official wiki page. By default this 
        data is pulled.
    :include_remarks_data: bool (default=False)
        whether to include the remarks text in country updates export. Remarks are additional 
        notes on the change published by the ISO and are prevalent throughout the ISO pages;
        sometimes the remarks may be split up until parts (1 to 4). If True then the remarks 
        data will be parsed and added in brackets after their mention. By default the remarks
        are added to ensure all the info is captured from the updates data.
    :save_each_iteration: bool (default=False)
        if this parameter is set then during each country code iteration, the exported data will be 
        saved to the export dir, rather than at the end all in one go. This was implemented as 
        sometimes the Selenium session would timeout, loosing all the progress of the previous 
        iterations. This is only for the JSON export. The exported JSON on each iteration will 
        contain all the exported data up to and including the current iteration and not just 
        the current iteration's data. 
    :use_proxy: bool (default=False)
        if set to True then use a proxy IP when creating the Chromedriver via the create_driver
        module/function. This was implemented to help the Chromedriver stop getting blocked via 
        429 errors.

    Returns
    =======
    :all_iso3166_updates: dict
        dictionary of all found ISO 3166 updates from user's inputted alpha codes and or year
        parameter values.

    Raises
    ======
    TypeError:
        Invalid data types for input parameters.
    """
    year_range = False
    year_greater_than = False
    year_less_than = False
    year_not_equal = False

    #raise error if input alpha codes param is not a str
    if not (isinstance(alpha_codes, str)):
      raise TypeError(f"Expected input alpha_codes parameter to be a string, got {type(alpha_codes)}.")

    #keep track of original input alpha codes list 
    input_alpha_codes = alpha_codes

    #validate and convert inputted alpha codes and alpha codes range, if applicable
    alpha_codes_list, alpha_codes_range = get_alpha_codes_list(alpha_codes, alpha_codes_range)

    #validate input year 
    #a '-' separating 2 years implies a year range of sought country updates
    #a ',' separating 2 years implies a list of years
    #a '>' before year means get all country updates greater than or equal to specified year
    #a '<' before year means get all country updates less than specified year
    #a '<>' before the year means don't include year/list of years in export 
    year, year_range, year_greater_than, year_less_than, year_not_equal = validate_year(year)

    #object to store all country updates/changes
    all_iso3166_updates = {}

    #by default, set proxy to None
    proxy = None

    #only use a proxy IP when explicitly requested via the use_proxy parameter; a random
    #free proxy is an untrusted third party that all scraped traffic would transit, so it
    #should never be the default for data that feeds the published dataset
    if (use_proxy):
        #create instance of Free Proxy class & get random proxy; fall back to no proxy if unavailable
        try:
            proxy = FreeProxy().get()
        except Exception as e:
            print(f"Warning: failed to get a free proxy IP, continuing without one: {e}")
            proxy = None

    #create webdriver instance if using Selenium, pass in proxy IP, if applicable
    if (use_selenium):
        driver = create_driver(proxy)
    else:
        driver = None

    #start elapsed time counter
    start = time.time()
    
    #create a lock for thread-safe driver access if using Selenium
    driver_lock = threading.Lock() if use_selenium else None
    iso_blocked = threading.Event()
    
    #helper function to process a single country's updates
    def process_country(alpha2: str) -> Tuple[str, List[Dict]]:
        """
        Process updates for a single country.
        Returns tuple of (alpha2 code, updates list)
        """
        try:
            #web scrape country's wiki data, convert html table/2D array to dataframe
            #a page that can't be read or parsed only loses that country's wiki data, not its ISO data too
            iso3166_df_wiki = pd.DataFrame()
            if use_wiki:
                try:
                    iso3166_df_wiki = get_updates_df_wiki(alpha2)
                except Exception as e:
                    print(f"WARNING: Wikipedia data unavailable for {alpha2}, using the ISO data only: {e}")

            #use Selenium Chromedriver to parse country's updates data from official ISO website, with thread-safe access to driver
            iso_website_df, remarks_data = pd.DataFrame(), None
            if (use_selenium):
                with driver_lock:
                    if (not iso_blocked.is_set()):
                        try:
                            iso_website_df, remarks_data = get_updates_df_selenium(alpha2, driver, include_remarks_data)
                        except Exception as e:
                            print(f"Error getting ISO website data for {alpha2}: {str(e)}")
                        #stop using the website once it returns a bot check, every other country would be blocked too
                        if (iso_website_df.empty and "just a moment" in driver.title.lower()):
                            print("ISO website is behind a bot check, using the ISO snapshot instead")
                            iso_blocked.set()

            #use the last capture of the ISO website if it couldn't be read
            if (iso_website_df.empty):
                iso_website_df = get_iso_snapshot(alpha2)

            #concatenate two updates dataframes, tag each row's data source so remove_duplicates merges the same update from both sources
            iso3166_df = pd.concat([iso3166_df_wiki.assign(_origin="wiki"), iso_website_df.assign(_origin="iso")], ignore_index=True, sort=False)

            #if updates dataframe is empty, skip this country
            if (iso3166_df.empty):
                return (alpha2, [])

            #if year parameter input, filter in/out the relevant rows depending on year values
            if (year and year != ['']):
                iso3166_df = filter_year(iso3166_df, year, year_range, year_greater_than, year_less_than, year_not_equal)

            #if updates dataframe is empty after filtering, skip this country
            if (iso3166_df.empty):
                return (alpha2, [])
                
            #drop any duplicate rows in object, e.g rows that have the same publication date and change/description of change attribute values
            iso3166_df = remove_duplicates(iso3166_df).drop(columns="_origin", errors="ignore")

            #add remarks data from ISO country summary table, if applicable
            if (use_selenium and include_remarks_data and remarks_data):
              iso3166_df = add_remarks_data(iso3166_df, remarks_data)

            #create a mask of rows where the "Change" column is empty
            empty_change_mask = iso3166_df["Change"] == ""

            #swap Change and Description of Change if Change is empty
            iso3166_df.loc[empty_change_mask, "Change"] = iso3166_df["Description of Change"]

            #for rows that have been swapped, set Description of Change to empty
            iso3166_df.loc[empty_change_mask, "Description of Change"] = ""

            #sort rows by publication date descending
            iso3166_df = iso3166_df.assign(
                SortDate=pd.to_datetime(iso3166_df['Date Issued'].str.extract(r'^(\d{4}-\d{2}-\d{2})')[0], errors='coerce')
            ).sort_values(by='SortDate', ascending=False).drop(columns=['SortDate']).reset_index(drop=True)

            #convert to dict, normalising each update's Unicode hyphens to ASCII and
            #enforcing its own country code in any OBP source URL
            updates = [normalise_update(update, alpha2) for update in iso3166_df.to_dict(orient="records")]
            
            return (alpha2, updates)
            
        except Exception as e:
            if (verbose):
                print(f"Error processing {alpha2}: {str(e)}")
            return (alpha2, [])

    #use ThreadPoolExecutor for parallel country fetching (10-20 concurrent workers)
    max_workers = min(15, len(alpha_codes_list))  # Use 15 workers or number of countries, whichever is smaller
    max_workers = max(1, max_workers)  # Ensure at least 1 worker
    
    #initalise tqdm progress bar, if less than 5 alpha-2 codes input then don't display progress bar
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        #submit all tasks to executor
        futures = {executor.submit(process_country, alpha2): alpha2 for alpha2 in alpha_codes_list}
        
        #process completed futures with progress bar
        progress_bar = tqdm(as_completed(futures), total=len(futures), ncols=80, disable=(len(alpha_codes_list) < 5))
        
        for future in progress_bar:
            alpha2 = futures[future]
            try:
                result_alpha2, updates = future.result()
                all_iso3166_updates[result_alpha2] = updates
                
                #update progress bar description with country info
                flag_icon = flag.flag(result_alpha2) if result_alpha2 != "XK" else ""
                country_name = iso3166.countries_by_alpha2.get(result_alpha2)
                if country_name:
                    progress_bar.set_description(f"{country_name.name.title()} ({result_alpha2}) {flag_icon}")
                
                #save the updates data export at current iteration if requested
                if (save_each_iteration):
                    export_updates(all_iso3166_updates, export_folder, export_filename, export_json, export_csv, export_xml, 
                                   concat_updates, result_alpha2, alpha_codes_range, year, year_range, year_greater_than, 
                                   year_less_than, year_not_equal)
                    
            except Exception as e:
                if (verbose):
                    print(f"Error retrieving result for {alpha2}: {str(e)}")
        
        progress_bar.close()
    
    #close Selenium webdriver if it was created
    if (use_selenium and driver is not None):
        try:
            driver.quit()
        except Exception as e:
            if (verbose):
                print(f"Warning: Error closing Selenium driver: {str(e)}")    

    #end elapsed time counter and calculate
    end = time.time()
    elapsed = end - start

    #auxiliary function to remove all empty nested dicts within object
    def _del(_d: dict):
        return {a:_del(b) if isinstance(b, dict) else b for a, b in _d.items() if b and not a.startswith('_')}

    #remove any empty nested updates dict if gathering all country updates with input year, keep empty dicts if list of alpha-2 codes input
    # if (year != [''] and year != ""):
    #     all_iso3166_updates = _del(all_iso3166_updates)    

    if ((year != [''] and year) and (input_alpha_codes == "" or input_alpha_codes == [''])):
        all_iso3166_updates = _del(all_iso3166_updates)    

    #add manual updates data to the output object, filter by year if applicable - temporary function
    all_iso3166_updates = manual_updates(all_iso3166_updates, year, year_range, year_greater_than, year_less_than, year_not_equal)

    #correct known spelling, code & punctuation mistakes in the ISO OBP text
    all_iso3166_updates = fix_iso_typos(all_iso3166_updates)

    #Kosovo has no ISO 3166-2 page, its empty object is kept in full exports as the package supports its lookup
    if len(alpha_codes_list) == 249:
        all_iso3166_updates = dict(sorted({**all_iso3166_updates, "XK": []}.items()))

    #export all pulled ISO 3166 updates to JSON/CSV
    export_updates(all_iso3166_updates, export_folder, export_filename, export_json, export_csv, export_xml, concat_updates, alpha_codes_list, 
        alpha_codes_range, year, year_range, year_greater_than, year_less_than, year_not_equal)
    #export_updates(all_iso3166_updates, **export_params)

    #print out elapsed time for export
    if (verbose):
        print(f"Total elapsed time for executing script: {round(elapsed/60, 2)} minutes.")

    return all_iso3166_updates

def create_driver(proxy: str=None) -> webdriver.Chrome:
    """
    Create instance of Selenium Chromedriver for each country's individual page on the 
    official ISO website. The site requires a session to be created and Javascript to
    be run, therefore the page's data cannot be directly webscraped. For some countries 
    their ISO page contains extra data not on the country's wiki page. 

    Additional functionality has been added that allows you to use proxy IPs when 
    creating the Selenium Chromedriver instance, this is useful to avoid IP getting
    blocked. 

    Parameters
    ==========
    :proxy: str (default=None)
        proxy IP to use when parsing data from ISO page via Chromedriver. This was implemented 
        to help the request stop getting blocked via 429 errors. By default no proxy is used.

    Returns
    =======
    :driver: selenium.webdriver.chrome.webdriver.WebDriver
        instance of Python Selenium using chromedriver webdriver.
    
    References
    ==========
    [1]: https://chromedriver.chromium.org/getting-started
    [2]: https://www.geeksforgeeks.org/how-to-install-selenium-in-python/
    [3]: https://www.scrapingbee.com/webscraping-questions/selenium/chromedriver-executable-needs-to-be-in-path/
    [4]: https://googlechromelabs.github.io/chrome-for-testing/known-good-versions-with-downloads.json
    [5]: https://googlechromelabs.github.io/chrome-for-testing/

    Notes
    =====
    - If Chrome Binary and Chromedriver versions are incompatible, remove chromedriver and reinstall: 
        find / -name chromedriver 2>/dev/null (find chromedriver)
        sudo rm /usr/local/bin/chromedriver (remove)
        chromedriver --version (verify uninstall)
        brew install chromedriver (reinstall)
        chromedriver --version (verify install)
    - If there is a Runtime Error in the function that is calling create_driver(), the error might be in this
        function. For example syntax errors in this function might not be highlighted if a Runtime Error is thrown
        from the calling function.
    - If there is a runtime error with initialising the instance, double check the version of chromedriver & update:
        brew install chromedriver
    - Find where chromedriver is installed:
        which chromedriver
    - If a TimeoutException error occurs during extraction process, double check XPATH and element waiting for actually
        exists on page.
    - If getting 429 error and getting rate-limited by the data sources, try using a custom user-agent rather than a
        random user agent from fake_user_agent.
    
    Raises
    ======
    WebDriverException:
        Chromedriver not found at list of paths.
    FileNotFoundError:
        Chrome binary not found at list of possible locations.
    RuntimeError:
        Issue initialising the Chromedriver instance. 
    """
    #list of paths chromedriver might be stored in
    chromedriver_executable_paths = [
        '/usr/local/bin/chromedriver', 
        '/usr/bin/chromedriver', 
        '/usr/lib/chromedriver'
        ]
    chromedriver_executable_path = ""
    chromedriver_path_found = False

    #iterate over potential likely paths for chromedriver executable 
    for path in chromedriver_executable_paths:
        if (os.path.isfile(path)):
            chromedriver_path_found = True
            chromedriver_executable_path = path

    #verify Chromedriver is found on one of the paths, raise exception if not
    if not (chromedriver_path_found):
      raise WebDriverException(f"Chromedriver not found, verify it's installed in one of the paths: {', '.join(chromedriver_executable_paths)}")

    #create instance of Service class and get executable path of chromedriver
    service = Service(executable_path=chromedriver_executable_path)

    #create instance of Options class, add below options to Chromedriver instance
    chrome_options = webdriver.ChromeOptions()
    chrome_options.add_argument("--headless")
    # chrome_options.headless = False
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument("start-maximized")
    chrome_options.add_argument("--window-size=1920,1080") 
    chrome_options.add_argument("--disable-popup-blocking")  
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"]) 
    chrome_options.add_experimental_option("useAutomationExtension", False) 
    
    #set random proxy IP if proxy parameter is not None
    if (proxy):
        #add proxy option to Chromedriver
        chrome_options.add_argument(f'--proxy-server={proxy}')

    #list of possible Chrome binary paths
    possible_binary_paths = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",   # macOS
        "/Applications/Google Chrome 2.app/Contents/MacOS/Google Chrome", # macOS
        "/usr/bin/google-chrome",                                         # Linux
        "/usr/bin/google-chrome-stable",                                  # Linux
        "/usr/local/bin/google-chrome",                                   # Linux alternative
        "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",     # Windows
        "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe"  # Windows (32-bit)
    ]

    chrome_binary_path = ""
    
    #iterate through possible Chrome binary paths, raise error if not found via paths
    for path in possible_binary_paths:
        if (os.path.exists(path)):
            chrome_binary_path = path
            break
    else:
        raise FileNotFoundError(f"Chrome binary not found at list of possible locations:\n{', '.join(possible_binary_paths)}.")
    
    #when testing locally need to specify the binary location of Google Chrome: find / -type d -name "*Chrome.app"
    chrome_options.binary_location = chrome_binary_path

    #initialise driver object before try block
    driver = None

    try:
        #create webdriver instance
        driver = webdriver.Chrome(service=service, options=chrome_options)

        #set object to undefined, helps avoid bot detection
        # driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})") 
        
        #set random user-agent string for WebDriver to avoid detection, using fake_useragent package
        user_agent_header = UserAgent().random
        driver.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": user_agent_header}) 

    #raise exception if issue creating chromedriver, always close chromedriver with finally statement
    except Exception as e:
        raise RuntimeError(f"Failed to initialize WebDriver: {e}")

    return driver

def get_updates_df_wiki(alpha_code: str, proxy: str=None, verbose: bool=False) -> pd.DataFrame:
    """
    Pull all related ISO 3166 updates/changes for a given input country from the country's
    respective wiki page. Selenium is not a requirement for web scraping wiki pages. Convert
    the parsed html table, from the Changes/Updates Section, into a pandas dataframe.

    Parameters
    ==========
    :alpha_code: str
        single string of an alpha ISO 3166-1 country code to get the latest ISO 3166 updates 
        for. If the 3 letter alpha-3 or numeric code are input then convert to alpha-2.
    :proxy: str (default=None)
        proxy IP to use when parsing data from wiki page via requests.get. This was implemented to 
        help the request stop getting blocked via 429 errors. By default no proxy is used.
    :verbose: bool (default=False)
        if True, display useful progress information throughout the function execution.

    Returns
    =======
    :iso3166_df_wiki: pd.DataFrame
        converted pandas dataframe of all ISO 3166 changes for particular country/countries
        from respective wiki pages.
    
    Raises
    ======
    requests.exceptions.HTTPError:
        Wiki URL content can't be retrieved, probably due to invalid alpha-2 country code.
    ValueError:
        If the "Changes" section or table cannot be found on page.
    """
    #validate alpha code, convert to alpha-2 if required
    alpha2 = convert_to_alpha2(alpha_code)

    def get_session_with_retries():
        """ Auxiliary function for creating retry/backoff factor for HTTP requests to Wiki
            in the case of 429 errors.
            
            Retry policy: up to 5 total attempts (1 initial + 4 retries) with an
            exponential backoff factor of 2 seconds (waits: 2 s, 4 s, 8 s, 16 s).
            Retries are triggered on HTTP status codes 429, 500, 502, 503 and 504.
            After the 5th failure the last exception is re-raised to the caller. """
        #crete instance of retry strategy
        retry_strategy = Retry(
            total=5,
            backoff_factor=2,  # Waits 2s, 4s, 8s, etc.
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"]
        )
        #create HTTP adaptor object and requests session object, mount adaptor and retry strategy 
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session = requests.Session()
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    #create requests session with backoff factor & retries
    session = get_session_with_retries()

    #Wikipedia returns a 429 error for requests that pose as a browser (e.g a random fake-useragent string), its robot
    #policy (https://w.wiki/4wJS) wants automated clients to identify themselves as such
    user_agent_header = "wiki-table-reader/1.0 (python-requests)"

    #create proxy addresses for http & https, set to None if not using proxies
    proxy_ip = None
    if (proxy):
        proxy_ip = {"http": proxy, "https": proxy}

    #base URL for country wiki pages
    wiki_base_url = "https://en.wikipedia.org/wiki/ISO_3166-2:"

    #get html content from wiki of ISO 3166 page, raise exception if status code != 200, add proxies if using one
    try:
        time.sleep(2)
        if verbose:
            print(f"[Wiki] Fetching content from Wikipedia: {wiki_base_url + alpha2}")
        # response = session.get(wiki_base_url + alpha2, headers={"User-Agent": user_agent_header}, timeout=15)
        response = session.get(wiki_base_url + alpha2, headers={"User-Agent": user_agent_header, "Accept-Language": "en-US,en;q=0.9"}, proxies=proxy_ip, timeout=15)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        session.close()
        raise requests.exceptions.HTTPError(f"Error retrieving Wikipedia page for {alpha2} ({wiki_base_url + alpha2}): {e}")

    #convert html content into BS4 object
    if verbose:
        print("[Wiki] Parsing HTML content with BeautifulSoup")
    soup = BeautifulSoup(response.content, "html.parser")

    #Changes section can be in a span, h1 or h2 html element 
    possible_changes_section_tags = ["span", "h1", "h2"]

    #initialize changes_section to None
    changes_section = None

    #iterate over possible tags to find the Changes section, loop in order of element preference
    for tag in possible_changes_section_tags:
        changes_section = soup.find(tag, {"id": "Changes"})
        if changes_section:
            if verbose:
                print(f"[Wiki] Found Changes section in <{tag}> element")
            break  #break out of loop if a valid tag is found

    #validate if any Changes section was found, if not return empty dataframe
    if not (changes_section):
        if verbose:
            print(f"[Wiki] No 'Changes' section found for {alpha2}")
        session.close()
        return pd.DataFrame()

    #get every updates table in the Changes section, i.e up to the next h2 heading, so tables of later sections aren't
    #read; only tables with a date column list updates, others list e.g former codes ("Former code", "Before"/"After")
    changes_tables = []
    for elem in changes_section.find_all_next(["h2", "table"]):
        if elem.name == "h2":
            break
        header = elem.find("tr")
        if header and "Date Issued" in correct_columns([cell.get_text().strip() for cell in header.find_all(["th", "td"])]):
            changes_tables.append(elem)

    #raise error if table not found
    if not changes_tables:
        if verbose:
            print(f"[Wiki] Error: No table found in Changes section for {alpha2}")
        session.close()
        raise ValueError(f"No table found in the 'Changes' section for {alpha2} at {wiki_base_url + alpha2}.")

    #convert html tables to 2D arrays then into dataframes, fix columns, and concatenate into 1 dataframe
    if verbose:
        print(f"[Wiki] Parsing {len(changes_tables)} table(s) in Changes section")
    iso3166_df_wiki = pd.concat([parse_updates_table(alpha2, table_to_array(table, soup)) for table in changes_tables])

    #dataframe needs resorted by Date after concatenation, stable so same-date updates keep their wiki order
    iso3166_df_wiki = iso3166_df_wiki.assign(
        SortDate=pd.to_datetime(iso3166_df_wiki['Date Issued'].str.extract(r'^(\d{4}-\d{2}-\d{2})')[0], errors='coerce')
    ).sort_values(by='SortDate', ascending=False, kind="stable").drop(columns=['SortDate']).reset_index(drop=True)

    #convert columns in dataframe to string
    iso3166_df_wiki = iso3166_df_wiki.astype(str)
    
    #close the requests session to avoid resource warnings
    session.close()

    if verbose:
        print(f"[Wiki] Successfully retrieved {len(iso3166_df_wiki)} updates for {alpha2}")

    return iso3166_df_wiki

def get_iso_snapshot(alpha2: str) -> pd.DataFrame:
    """
    Get a country's updates from the last capture of the ISO website (iso-obp-snapshot.json), used when
    the website itself can't be read, as it's behind a bot check. Without it, updates that are only listed
    by ISO (e.g TW 2018-11-26) & ISO's official wording would be missing. The snapshot is rows of
    [date, short description of change] per country, add any newer rows to it as ISO publishes them.
    """
    snapshot_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "iso3166_updates_export", "iso-obp-snapshot.json")
    with open(snapshot_path, encoding="utf-8") as f:
        rows = json.load(f)["updates"].get(alpha2, [])
    return pd.DataFrame([{"Change": text.replace('"', "'").rstrip(".") + "." if text else "", "Description of Change": "", "Date Issued": date_issued,
        "Source": f"Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:{alpha2}."} for date_issued, text in rows],
        columns=["Change", "Description of Change", "Date Issued", "Source"])

def get_updates_df_selenium(alpha_code: str, driver: webdriver=None, include_remarks_data: bool=True) -> pd.DataFrame:
    """
    Pull all related ISO 3166 updates/changes for a given input country from the official ISO
    website. The Selenium Chromedriver tool is utilised prior to the BS4 web scraper as JavaScript
    has to run on the site to get the data. Various random steps are implemented during execution
    of the Chromedriver to avoid requests being blocked. The changes section for each country is
    parsed and converted into a 2D table and then a DataFrame. Additional info may be pulled from
    the ISO page, including any "remarks" in the country summary table.

    Parameters
    ==========
    :alpha_code: str
        single string of an alpha ISO 3166-1 country code to get the latest ISO 3166 updates for. 
        If the 3 letter alpha-3 or numeric code are input then convert to alpha-2.
    :driver: webdriver
        instance of Selenium Chromedriver. 
    :include_remarks_data: bool (default=False)
        whether to include the remarks text in country updates export. Remarks are additional 
        notes on the change published by the ISO and are prevalent throughout the ISO pages;
        sometimes the remarks may be split up until parts (1 to 4). If True then the remarks 
        data will be parsed and added in brackets after their mention. By default the remarks
        are added to ensure all the info is captured from the updates data.

    Returns
    =======
    :iso3166_df_selenium: pd.DataFrame
        converted pandas dataframe of all ISO 3166 changes for particular country/countries
        from official ISO website.
    :remarks_data: dict
        country updates remarks data from ISO page, parts 1 to 4, where applicable. 

    Raises
    ======
    ValueError:
        Invalid alpha-2 country code input.
    RuntimeError:
        Error when parsing country's ISO updates data.
        Invalid Webdriver instance passed in.
    """
    #initialise dataframe to hold updates data obtained from ISO pages
    iso3166_df_selenium = pd.DataFrame()
    
    #validate alpha code, convert to alpha-2 if required
    alpha2 = convert_to_alpha2(alpha_code)
    
    #raise error if Webdriver is None
    if (driver is None):
      raise RuntimeError("A valid Webdriver instance should be passed in, driver is None.")
    
    #parse Changes section table on webpage, using the header of the section, initialise soup object
    changes_section = None
    soup = None

    #counter that determines the max number of retries for the Selenium function, retry required if an error occurs when accessing the html of a country's ISO page
    selenium_retry_attempts = 3

    #error message that will be propagated through the try, except and finally blocks below
    e = None

    #selenium factor by which the wait time increases after each retry of create driver function
    backoff_factor = 4
    
    #base URL for country ISO pages
    iso_base_url = "https://www.iso.org/obp/ui/en/#iso:code:3166:"

    #try parsing the updates data on the page, with multiple retries, if retry limit reached then raise error 
    while (selenium_retry_attempts > 0 and changes_section == None):
      #initialise driver object before try block
    #   driver = None
      try:
        #add recursive backoff on multiple attempts 
        attempt_num = (3 - selenium_retry_attempts) + 1
        if (attempt_num > 1):
            wait_time = backoff_factor * (2 ** (attempt_num - 2)) + random.uniform(0, 1)
            print(f"Attempt {attempt_num - 1} failed.\nError Message: {e}.\nRetrying in {wait_time:.2f} seconds...")
            time.sleep(wait_time)

        #create session for input country's ISO section
        driver.get(iso_base_url + alpha2)

        #wait for complete page load
        WebDriverWait(driver, 45).until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(4)

        #pause for 4 seconds
        # WebDriverWait(driver, 4)
        # WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))

        #pause for 30 seconds before searching for h3 element, raise Timeout exception error if section not found
        try:
            WebDriverWait(driver, 45).until(
                EC.presence_of_element_located((By.XPATH, "//h3[contains(text(), 'Change history of country code')] | //h3[contains(text(), 'Historique des modifications des codes de pays')]"))
                # EC.presence_of_element_located((By.XPATH, "//h3[normalize-space(text())='Change history of country code']"))
            )
        except:
            raise TimeoutException(f"⚠️ Warning: No change history section found for {alpha_code}.")

        #get page html source and create parsed BeautifulSoup object
        table_html = driver.page_source
        soup = BeautifulSoup(table_html, 'html.parser')

        #random scrolling on page from 200-700px
        for i in range(3):
            driver.execute_script('window.scrollTo(0, ' + random.choice(["200", "300", "400", "500", "600", "700"]) + ')')
            time.sleep(1)

        #have to run below code again to get page html source and create parsed BeautifulSoup object, seems to be error in page loading time
        table_html = driver.page_source
        soup = BeautifulSoup(table_html, 'html.parser')

        #extract embedded table element in h3/h2 headers
        for header in soup.find_all(["h3", "h2"]):
            if (('change history of country code' in header.text.lower()) or ('historique des modifications des codes de pays' in header.text.lower())):
                changes_section = header.find_next("table")
                break
        
        #break to next while loop iteration if Changes html table data is blank
        if not (changes_section):
            print (f"No Changes section found for {alpha2} on page: {iso_base_url + alpha2.upper()}.")
            return pd.DataFrame(), {}

        #convert html table into 2D array
        changes_section_converted = table_to_array(changes_section, soup)
        
        #convert 2D array of updates into dataframe, fix columns, remove duplicate rows etc
        iso3166_df_selenium = parse_updates_table(alpha2, changes_section_converted)

      #decrement counter, raise exception if recursive threshold has been reached
      except Exception as exc:
        e = exc
        selenium_retry_attempts -= 1
        if selenium_retry_attempts == 0:
            raise RuntimeError(f"Failed to parse ISO page for {alpha2} at URL {iso_base_url + alpha2.upper()} after 3 attempts:\n\nError: {type(e).__name__}: {e}.")

    #swapping the Change and Description of Change values from ISO page
    if not (iso3166_df_selenium.empty):
        #create a mask of rows where the "Change" column is empty
        empty_change_mask = iso3166_df_selenium["Change"] == ""

        #swap Change and Description of Change if Change is empty
        iso3166_df_selenium.loc[empty_change_mask, "Change"] = iso3166_df_selenium["Description of Change"]

        #for rows that have been swapped, set Description of Change to empty
        iso3166_df_selenium.loc[empty_change_mask, "Description of Change"] = ""

    #initialise remarks object
    remarks_data = {}

    if (include_remarks_data and not iso3166_df_selenium.empty and soup is not None):
          #find remarks table html, if applicable
          country_summary_table = soup.find(class_='core-view-summary')
          iso3166_df_selenium, remarks_data = parse_remarks_table(iso3166_df_selenium, country_summary_table)

    return iso3166_df_selenium, remarks_data

def parse_updates_table(alpha2: str, iso3166_updates_table: list) -> pd.DataFrame:
    """
    Convert columns/headers using correct naming conventions, correct Date column into correct
    format, translate any unicode arrows in the text to normal arrow (->), fill any null rows.
    Some listed updates are "corrected" at a later date after publication; to keep track of
    these corrections the "Corrected Date Issued" and "Corrected Date" columns are used but
    later removed from the output dataframe. Correct Source attribute into correct format. If
    the Change attribute is empty, swap the data from the Desc of Change attribute to it.

    Parameters
    ==========
    :alpha2: str
        2 letter ISO 3166-1 alpha-2 country code.
    :iso3166_updates_table: list
        2D array updates/changes table from wiki page or official ISO website.

    Returns
    =======
    :iso3166_df: pd.DataFrame
        converted pandas dataframe of all ISO 3166 changes for particular country/countries
        from respective wiki or ISO pages.
    
    Raises
    ====== 
    TypeError:
        If an empty list for the updates table parameter input.
    """
    #raise error if input updates table isn't an array/list or empty
    if not isinstance(iso3166_updates_table, list) or not iso3166_updates_table:
        raise TypeError(f"Expected a non-empty list for updates table, got {type(iso3166_updates_table)}.")

    #translate unicode arrow → to normal arrow -> in table text, cells missing from a row are set to "" so its other cells keep their column
    iso3166_updates_table = [[(elem or "").replace('→', '->') for elem in entry] for entry in iso3166_updates_table]

    #update column names to correct naming conventions, a row with extra cells (e.g PE wiki) adds unnamed columns to the header
    cols = correct_columns(iso3166_updates_table[0])
    while cols and not cols[-1]:
        cols.pop()

    #align each row to the header
    rows = []
    date_col = cols.index("Date Issued")
    for row in iso3166_updates_table[1:]:
        #skip empty rows, e.g a stray row separator on CZ wiki
        if not any(row):
            continue
        #remove an extra cell before the date, e.g the source split over 2 cells on PE wiki
        if len(row) > len(cols) and not re.match(r"\d{4}-\d{2}-\d{2}", row[date_col]) and re.match(r"\d{4}-\d{2}-\d{2}", row[date_col + 1]):
            row = row[:date_col] + row[date_col + 1:]
        rows.append(row[:len(cols)])

    #convert 2D array into dataframe
    iso3166_df = pd.DataFrame(rows, columns=cols)

    #add temporary column that has the "corrected" date for the update, if applicable
    iso3166_df["Corrected Date Issued"] = iso3166_df["Date Issued"].apply(extract_corrected_date)

    #remove "corrected" date from main Date Issued column, if applicable 
    iso3166_df["Date Issued"] = iso3166_df["Date Issued"].apply(remove_corrected_date)

    #parse main date in Date Issued column into '%Y-%m-%d' format
    iso3166_df["Date Issued"] = iso3166_df["Date Issued"].apply(parse_date)

    #fill any None/Null entries in dataframe with ""
    iso3166_df.fillna("", inplace=True)

    #sort dataframe by publication date descending
    iso3166_df.sort_values(by=['Date Issued'], ascending=False, inplace=True)
    
    #convert date attributes from datetime object to a str
    iso3166_df["Date Issued"] = iso3166_df["Date Issued"].astype(str)
    iso3166_df["Corrected Date Issued"] = iso3166_df["Corrected Date Issued"].astype(str)

    #concatenate Corrected Date Issued to Date Issued column if not empty
    iso3166_df["Date Issued"] = iso3166_df.apply(
        lambda row: f"{row['Date Issued']} {row['Corrected Date Issued']}".strip()
        if row["Corrected Date Issued"] else row["Date Issued"],
        axis=1
    )

    #add below columns if not present so all dataframes follow same format
    if ("Source" not in iso3166_df):
        iso3166_df["Source"] = ""
    if ("Change" not in iso3166_df):
        iso3166_df["Change"] = ""
    if ("Description of Change" not in iso3166_df):
        iso3166_df["Description of Change"] = ""

    #if source column empty or not in correct format, add link to country's OBP source 
    #any source pointing at the OBP, e.g a citation like "'ISO:3166 IN codes' - https://www.iso.org/obp/...", is reset to the standard OBP source
    iso3166_df['Source'] = iso3166_df['Source'].apply(lambda val: "" if 'Online Browsing Platform (OBP)' in val or 'iso.org/obp' in val else val)
    iso3166_df["Source"] = iso3166_df["Source"].replace('', f"Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:{alpha2}.", regex=True)
    # iso3166_df["Source"] = iso3166_df["Source"].str.replace('Browsing.', "Browsing")
    iso3166_df["Source"] = iso3166_df["Source"].str.replace('Browsing.', "Browsing", regex=False)
    iso3166_df["Source"] = iso3166_df["Source"].str.replace('BrowsingPlatform', "Browsing Platform", regex=False)
    iso3166_df["Source"] = iso3166_df["Source"].str.replace('Platform (OBP).', f"Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:{alpha2}.", regex=False)

    #remove any double spacing from all columns
    iso3166_df['Change'] = iso3166_df['Change'].apply(remove_extra_spacing)
    iso3166_df['Description of Change'] = iso3166_df['Description of Change'].apply(remove_extra_spacing)
    iso3166_df['Source'] = iso3166_df['Source'].apply(remove_extra_spacing)

    #set the issue date & link of newsletter sourced updates
    #copy as pandas 3 can return read-only columns from a row-wise apply, which the .loc assignments below would fail on
    iso3166_df = iso3166_df.apply(normalise_newsletter, axis=1).copy()

    #create a mask of rows where the "Change" column is == (TBD) as seen on several wiki pages
    tbd_change_mask = iso3166_df["Change"] == "(TBD)."

    #swap Change and Description of Change if Change is empty
    iso3166_df.loc[tbd_change_mask, "Change"] = iso3166_df["Description of Change"]

    #for rows that have been swapped, set Description of Change to empty
    iso3166_df.loc[tbd_change_mask, "Description of Change"] = ""

    #reorder/reindex the columns
    iso3166_df = iso3166_df.reindex(columns=['Change', 'Description of Change', 'Date Issued', 'Source'])

    return iso3166_df

def parse_remarks_table(iso3166_df_: pd.DataFrame, country_summary_table: Tag) -> pd.DataFrame:
    """
    Parsing country summary table on ISO page which contains a selection of info
    about the country. Here we are just parsing the "Remarks" column which
    contains supplementary info/remarks about the ISO 3166 entry. The remarks
    are split into remarks part 1, 2, 3 and 4, with the majority only having part
    1 and 2.

    For any countries that have remarks listed, they are appended to the country
    update's description. If the remark has been mentioned in multiple updates
    then the remark will only be added to the latest entry. For any countries
    that don't have any remarks listed the original input object will be
    returned.

    Parameters
    ==========
    :iso3166_df_: pd.DataFrame
        object with all the pulled ISO 3166 updates data for inputted country.
    :country_summary_table: bs4.element.Tag
        bs4 soup object for summary table element on country's ISO page.

    Returns
    =======
    :iso3166_df_: pd.DataFrame
        object with all the pulled ISO 3166 updates data for inputted country,
        with any remarks data appended to description. If no remarks are listed
        for input country then the original input object will be returned.
    
    Raises
    ======
    TypeError:
        Input parameter isn't a DataFrame. 
    """
    #return main original dataframe if summary table empty
    if (country_summary_table) is None:
        return iso3166_df_

    #raise error if input parameter isn't a dataframe
    if not (isinstance(iso3166_df_, pd.DataFrame)):
        raise TypeError(f"Input updates data object should be a DataFrame, got {type(iso3166_df_)}.")
    
    #object to store all remarks - part 1, 2, 3 and 4 if applicable
    remarks_ = {"part1": "", "part2": "", "part3": "", "part4": ""}

    #iterate through data columns on ISO summary table, append any remarks to object, if applicable
    for elem in country_summary_table:
        #check if html element is a bs4.Tag element, get its column name
        if isinstance(elem, Tag):
            column_name = elem.find(class_="core-view-field-name").text.lower()

            def parse_remarks_column_value(col_elem):
                """ Parse remarks from column class element. """
                #get column value from html class element, remove whitespace
                column_value = re.sub(' +', ' ', col_elem.find(class_="core-view-field-value").text.replace("\n", "").replace('"', "'").strip())
                if (column_value != "" and column_value != None):
                    #remove full stop at end of string, if applicable
                    if (column_value[-1] == "."):
                        column_value = column_value[:-1]
                return column_value

            #parse remarks data from column in ISO page
            column_value = parse_remarks_column_value(elem)

            #iterate overall all potential remarks from summary table, adding each to dict 
            for part_num in range(1, 5):  
                if column_name == f"remark part {part_num}":
                    remarks_[f"part{part_num}"] = column_value

    #if no remarks found, return original input object
    if (all(value == "" for value in remarks_.values())):
        return iso3166_df_, remarks_

    #sort dataframe via the date column
    iso3166_df_.sort_values(by=['Date Issued'], ascending=False, inplace=True)

    return iso3166_df_, remarks_

def remove_duplicates(iso3166_updates_df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove duplicate update objects rows, in 2 stages:

    1. Rows on the same 'Date Issued' that share a non-empty 'Change' and/or 'Description
       of Change' are the same update; only the most complete row is kept. Empty values
       never match, so 2 different updates with an empty 'Change' on the same date are
       both kept (e.g. ME 2018-03-26).
    2. Rows whose dates overlap (including "corrected" dates) are grouped. Within the wiki
       (and within ISO) one table's rows are kept for the date, preferring "corrected"
       dates. Distinct updates published on the same date are all kept (e.g. FR 2016-11-15,
       IQ 2016-11-15). Rows from the ISO website (the optional '_origin' column == "iso")
       are then paired with their most similar wiki row and merged into 1 update: the
       wiki's Change is kept & the official ISO wording becomes the Description of Change
       (or the Change, if the wiki row has none).

    Parameters:
    ==========
    :iso3166_updates_df: pd.DataFrame:
        The DataFrame containing ISO 3166 updates data, optionally with an '_origin'
        column naming the data source of each row.

    Returns:
    ========
    :pd.DataFrame:
        DataFrame with duplicates removed.
    """
    def extract_dates(date_str):
        """ Auxiliary function for extracting all date values from 'Date Issued', including corrected ones. """
        return set(re.findall(r"\d{4}-\d{2}-\d{2}", date_str))

    def get_completeness_score(row):
        """ Auxiliary function that returns a score based on how complete the row is (more fields = higher score). """
        return sum(bool(str(row[col]).strip()) for col in ["Change", "Description of Change", "Source", "Date Issued"])

    #stage 1: list of [row, keys] of kept rows, a row matching any key of a kept row is its duplicate
    kept = []
    for _, row in iso3166_updates_df.iterrows():
        change = row["Change"].strip().lower()
        desc_change = row["Description of Change"].strip().lower()
        #skip rows with no information, ISO lists a few dates with a blank description (e.g KN 2013-08-22)
        if not change.strip(".") and not desc_change.strip("."):
            continue
        date_issued = row["Date Issued"].strip()

        #keys for duplicate detection, a key is only used if its text values aren't empty
        keys = set()
        if change or desc_change:
            keys.add((change, desc_change, date_issued))
        if change:
            keys.add(("change", change, date_issued))
        if desc_change:
            keys.add(("desc", desc_change, date_issued))

        match = next((entry for entry in kept if entry[1] & keys), None)
        if match is None:
            kept.append([row, keys])
        else:
            #keep the most complete entry
            if get_completeness_score(row) > get_completeness_score(match[0]):
                match[0] = row
            match[1] |= keys

    #stage 2: group rows with overlapping dates
    groups = []
    for row, _ in kept:
        dates = extract_dates(row["Date Issued"])
        group = next((g for g in groups if g[0] & dates), None)
        if group is None:
            groups.append([dates, [row]])
        else:
            group[0] |= dates
            group[1].append(row)

    def pick_source(rows):
        """ Auxiliary function that keeps one source's rows for a date. A source is the data source (_origin) & whether
            the row is OBP or newsletter sourced, as the wiki lists the same update in both its newsletter & OBP tables
            (e.g GB 2010-06-30). The source listing the most rows is kept, on a tie the newsletter (more detailed Change
            & corrected dates), then the first seen. If original & "corrected" dates are mixed, the "corrected" rows are kept. """
        # ponytail: row count picks the source within one data source, as the wiki tables don't share wording to pair on
        if not rows:
            return rows
        origin = lambda row: (row.get("_origin", ""), "Online Browsing Platform" in str(row["Source"]))
        origins = [origin(row) for row in rows]
        best_origin = max(dict.fromkeys(origins), key=lambda o: (origins.count(o), not o[1]))
        rows = [row for row in rows if origin(row) == best_origin]
        corrected = [row for row in rows if "corrected" in row["Date Issued"].lower()]
        if corrected and len(corrected) < len(rows) and len({row["Date Issued"] for row in rows}) > 1:
            rows = corrected
        #1 update listed in 2 tables, one with only its code changes & the other only its description (e.g NO wiki), is merged
        if len(rows) == 2:
            for row, other in (rows, rows[::-1]):
                if not (row["Description of Change"].strip() or other["Change"].strip()):
                    row = row.copy()
                    row["Description of Change"] = other["Description of Change"]
                    return [row]
        return rows

    def merge_iso(wiki_rows, iso_rows):
        """ Auxiliary function that pairs each ISO row with its most similar wiki row, best pairs first. A pair is one
            update: the wiki's Change (e.g the list of code changes) is kept & the official ISO wording becomes the
            Description of Change, or the Change if the wiki has none. A newsletter row keeps the newsletter's own wording,
            unless it's unlike ISO's (e.g SS 2011-12-13). Unpaired rows of either source are kept as is
            (e.g MK 2020-03-02 "Addition of the article 'the'" is only listed by ISO). """
        text = lambda row: f"{row['Change']} {row['Description of Change']}".strip().lower()
        pairs = sorted(((SequenceMatcher(None, text(w), text(i)).ratio(), a, b)
            for a, w in enumerate(wiki_rows) for b, i in enumerate(iso_rows)), key=lambda p: -p[0])
        merged, used_wiki, used_iso = list(wiki_rows), set(), set()
        for _, a, b in pairs:
            if a in used_wiki or b in used_iso:
                continue
            used_wiki.add(a)
            used_iso.add(b)
            row = wiki_rows[a].copy()
            iso_text = iso_rows[b]["Change"] or iso_rows[b]["Description of Change"]
            wiki_text = row["Description of Change"] or row["Change"]
            if row["Source"].startswith("Newsletter") and SequenceMatcher(None, wiki_text.lower(), iso_text.lower(), autojunk=False).ratio() >= 0.6:
                continue
            if row["Change"].strip():
                row["Description of Change"] = iso_text
            else:
                row["Change"], row["Description of Change"] = iso_text, ""
            merged[a] = row
        return merged + [row for b, row in enumerate(iso_rows) if b not in used_iso]

    records = []
    for _, rows in groups:
        wiki_rows = pick_source([row for row in rows if row.get("_origin", "") != "iso"])
        iso_rows = pick_source([row for row in rows if row.get("_origin", "") == "iso"])
        records.extend(merge_iso(wiki_rows, iso_rows))

    return pd.DataFrame(records, columns=iso3166_updates_df.columns)

def convert_to_alpha2(alpha_code: str) -> str:
    """ 
    Auxiliary function that converts an ISO 3166 country's 3 letter alpha-3 
    or numeric country code into its 2 letter alpha-2 counterpart. The 
    function also validates the input alpha-2 or converted alpha-2 code, 
    raising an error if it is invalid. 

    Parameters 
    ==========
    :alpha_code: str
        3 letter ISO 3166-1 alpha-3 or numeric country code.
    
    Returns
    =======
    :iso3166.countries_by_alpha3[alpha_code].alpha2|iso3166.countries_by_numeric[alpha_code].alpha: str
        2 letter ISO 3166 alpha-2 country code. 
    
    Raises
    ======
    TypeError:
        Invalid data type for alpha code parameter input.
    ValueError:
        Issue converting the inputted alpha code into alpha-2 code.
    """
    #raise error if invalid type input
    if not (isinstance(alpha_code, str)):
        raise TypeError(f"Expected input alpha code to be a string, got {type(alpha_code)}.")

    #uppercase alpha code, initial_alpha_code var maintains the original alpha code pre-uppercasing
    alpha_code = alpha_code.upper()
    initial_alpha_code = alpha_code

    #use iso3166 package to find corresponding alpha-2 code from its numeric code, return error if numeric code not found
    if (alpha_code.isdigit()):
        if not (alpha_code in list(iso3166.countries_by_numeric.keys())):
            raise ValueError(f"Invalid ISO 3166-1 alpha numeric country code input: {initial_alpha_code}.")
        return iso3166.countries_by_numeric[alpha_code].alpha2

    #return input alpha code if its valid, return error if alpha-2 code not found
    if len(alpha_code) == 2:
        if not (alpha_code in list(iso3166.countries_by_alpha2.keys())):
            raise ValueError(f"Invalid ISO 3166-1 alpha-2 country code input: {initial_alpha_code}.")
        return alpha_code

    #use iso3166 package to find corresponding alpha-2 code from its alpha-3 code, return error if code not found
    if len(alpha_code) == 3:
        if not (alpha_code in list(iso3166.countries_by_alpha3.keys())):
            raise ValueError(f"Invalid ISO 3166-1 alpha-3 country code: {initial_alpha_code}.")
        return iso3166.countries_by_alpha3[alpha_code].alpha2

    #return error by default if input code not returned already
    raise ValueError(f"Invalid alpha country code input {alpha_code}.")

def validate_year(year: str) -> tuple[list,bool,bool,bool,bool]:
    """
    Validate and parse the year parameter into a list of years. Also return if
    a year range, greater than/less than or not equal to year are input. Raise 
    error if invalid year format.

    Parameters
    ========= 
    :year: str
        single string or comma separated list of 1 or more years to get the specific 
        ISO 3166 updates from, per country. You can also pass in a year range 
        (e.g 2010-2015), a year to get all updates less than or greater than that 
        specified year (e.g >2007, <2021) or not equal to a year (e.g <>2001)

    Returns
    ======= 
    :year: str
        parsed and validated list of years.
    :year_range: bool
        if input year parameter contains a range of years.
    :year_greater_than: bool
        if input year parameter contains ">", thus getting all updates >= year.
    :year_less_than: bool
        if input year parameter contains "<", thus getting all updates < year.
    :year_not_equal: bool 
        if input year parameter contains "<>", thus excluding any rows with input 
        year/years.

    Raises
    ======
    TypeError:
        Invalid data type input for year parameter.
    ValueError:
        Invalid year format. 
        Only one type of symbol should be input for year e.g '-', '<' or '>'.
    """
    #raise error if invalid type input
    if not (isinstance(year, str)):
        raise TypeError(f"Expected input year to be a string, got {type(year)}.")

    #split year into comma separated list of years, remove any whitespace
    year = year.replace(" ", "").split(',')
    # year = re.sub(r"[<>]", "", year).replace(" ", "").split(',')

    #year bools
    year_range = False
    year_greater_than = False
    year_less_than = False
    year_not_equal = False

    #validate each year's format using regex
    for year_ in year:
        #remove symbols like '<' or '>'
        sanitized_year = re.sub(r"[<>]", "", year_)

        #if it's a range, split and validate each part
        years = sanitized_year.split('-')
        for y in years:
            #skip empty strings
            if not y:
                continue

            #validate year format
            if not re.match(r"^1[0-9]{3}$|^2[0-9]{3}$", y):
                raise ValueError(f"Invalid year input, must be a year >= 1996, got {year_}.")

    #a '-' separating 2 years implies a year range of sought country updates
    #a ',' separating 2 years implies a list of years
    #a '>' before year means get all country updates greater than or equal to specified year
    #a '<' before year means get all country updates less than specified year
    #a '<>' before the year means don't include year/list of years in export 
    if ("<>" in year[0]):
        year_not_equal = True
        year = [x.replace("<>", "") for x in year]
    elif ('-' in year[0]):
        year_range = True
        year = year[0].split('-')
        #if year range years are wrong way around then swap them
        if (year[0] > year[1]):
            year[0], year[1] = year[1], year[0]
        #raise error if more than 2 years in list
        if (len(year) > 2):
            raise ValueError(f"If using a range of years, there must only be 2 years separated by a '-': {year}.")
    #parse array for using greater than symbol
    elif ('>' in year[0]):
        year = list(year[0].rpartition(">")[1:])
        year_greater_than = True
        year.remove('>')
        #raise error if more than 2 years in list
        if (len(year) > 2):
            raise ValueError(f"If greater than year input, there must only be 1 year prepended by a '>': {year}.")
    #parse array for using less than symbol
    elif ('<' in year[0]):
        year = list(year[0].rpartition("<")[1:])
        year_less_than = True
        year.remove('<')
        #raise error if more than 2 years in list
        if (len(year) > 2):
            raise ValueError(f"If less than year input, there must only be 1 year prepended by a '<': {year}.")
    #split years into comma separated list of multiple years if multiple years are input
    elif (',' in year[0]):
        year = year[0].split(',')

    #raise error if more than one year related symbols are in year str
    for year_ in year:
        if any(symbol in year_ for symbol in ["-", "<", ">"]):
            raise ValueError(f"Only one type of symbol should be input for year e.g '-', '<' or '>': {year_}.")

    return year, year_range, year_greater_than, year_less_than, year_not_equal                         

def filter_year(iso3166_updates_df: pd.DataFrame, year: list, year_range: bool=False, year_greater_than: bool=False, 
    year_less_than: bool=False, year_not_equal: bool=False) -> pd.DataFrame:
    """
    Filter out the relevant rows of updates DataFrame from the input year parameter values. If year/list of 
    years input, filter out rows that don't equal year, if year range input filter out rows not within range 
    inclusive. If year_greater_than or year_less_than True then filter out respective rows, less than or 
    greater than, respectively. If not equal to year, remove rows with that year in them.

    Parameters
    ==========
    :iso3166_updates_df: pd.DataFrame:
        exported ISO 3166 updates data from the data sources.
    :year: list/array 
        array/list of year(s). Only the ISO 3166 updates for the selected year for a particular
        country will be returned. If empty then all years of updates are returned.
    :year_range: bool (default=False)
        set to True if a range of years are input into year parameter e.g "2002-2010" etc.
        Function will remove all rows in Dataframe that aren't in specified year range.
    :year_less_than: bool (default=False)
        set to True if less than symbol is input into year parameter e.g "<2018" etc.
        Function will remove all rows in Dataframe that are greater than or equal to
        specified year.
    :year_greater_than: bool (default=False)
        set to True if greater than symbol is input into year parameter e.g ">2005" etc.
        Function will remove all rows in Dataframe that are less than specified year.
    :year_not_equal: bool (default=False)
        set to True if not equal to symbol is input into year parameter e.g "<>2020" etc.
        Function will remove all rows in Dataframe that have the input publication year.

    Returns
    =======
    :iso3166_updates_df: pd.DataFrame:
        dataframe of ISO 3166 updates data with relevant year filters applied.

    Raises
    ======
    TypeError:
        Input data isn't a DataFrame.
    """      
    #raise type error if input isn't a dataframe
    if not (isinstance(iso3166_updates_df, pd.DataFrame)):
        raise TypeError("Input ISO 3166 updates data should be a DataFrame.")

    #if input is a string, run validate function to ensure year is in correct format
    if (isinstance(year, str)):
        year, year_range, year_greater_than, year_less_than, year_not_equal = validate_year(year)

    #create temp year column to get year of updates from date column, convert to str
    iso3166_updates_df['Year'] = iso3166_updates_df["Date Issued"].apply(get_year)
    iso3166_updates_df['Year'] = iso3166_updates_df['Year'].astype(str)    

    #drop all rows in dataframe that are less than input year
    if (year_greater_than):
        iso3166_updates_df = iso3166_updates_df[iso3166_updates_df['Year'] >= str(year[0])]
    #drop all rows in dataframe that are greater than or equal to input year
    elif (year_less_than):
        iso3166_updates_df = iso3166_updates_df[iso3166_updates_df['Year'] < str(year[0])]
    #drop all rows in dataframe that are not within input year range
    elif (year_range):
        iso3166_updates_df = iso3166_updates_df[(iso3166_updates_df['Year'] >= str(year[0])) & (iso3166_updates_df['Year'] <= str(year[1]))]  
    #drop all rows in dataframe that have input year value
    elif (year_not_equal):
        iso3166_updates_df = iso3166_updates_df[~iso3166_updates_df["Year"].isin(year)]
    #drop all rows in dataframe that aren't equal to year/list of years in year parameter
    else:
        iso3166_updates_df = iso3166_updates_df[iso3166_updates_df['Year'].isin(year)]

    #drop Year column
    iso3166_updates_df = iso3166_updates_df.drop('Year', axis=1)

    return iso3166_updates_df

def get_alpha_codes_list(alpha_codes: str="", alpha_codes_range: str="") -> tuple:
    """
    Get the full list of ISO 3166 alpha-2 country codes to download the updates data
    for. The function validates and converts the list/str of alpha codes input, if 
    applicable. If a range of alpha codes input via the alpha_codes_range parameter,
    the full range of alpha codes will be gotten, alphabetically.

    Parameters
    ==========
    :alpha_codes: str|list (default="")
        comma separated list of one or more ISO 3166 alpha-2, alpha-3 or numeric country codes.
    :alpha_codes_range: str
        a range of 2 ISO 3166-1 alpha-2, alpha-3 or numeric country codes to export the 
        updates data from, separated by a '-'. The code on the left hand side will be the 
        starting alpha code and the code on the right hand side will be the final alpha code 
        to which the data is exported from, e.g AD-LV, will export all updates data from 
        Andorra to Latvia, alphabetically. If only a single alpha code input then it will 
        serve as the starting country.

    Returns
    =======
    :alpha_codes_list: list
        list of validated and converted alpha-2 country codes.
    :alpha_codes_range: str (default="")
        corrected and validated range of alpha codes.
    
    Raises
    ======
    TypeError:
        Input parameters are not of correct str type.
    """
    if alpha_codes:
        if isinstance(alpha_codes, list):
            alpha_codes = ", ".join(alpha_codes)
        #raise error if input isn't a string or list
        elif not isinstance(alpha_codes, str):
            raise TypeError(f"Input parameter alpha_codes should be a list or string, got {type(alpha_codes)}.")
        #get list of alpha-2 codes, convert to alpha-2 if applicable
        alpha_codes_list = [convert_to_alpha2(code) for code in alpha_codes.replace(' ', '').split(',')]
        alpha_codes_range = ""
    elif alpha_codes_range:
    
        #sorted list of ISO 3166 alpha codes
        sorted_alpha_codes = sorted(iso3166.countries_by_alpha2.keys())

        #raise error if alpha codes range parameter is not a string
        if not isinstance(alpha_codes_range, str):
            raise TypeError(f"Input parameter alpha_codes_range should be a string, got {type(alpha_codes_range)}.")
    
        #if 2 alpha-2 codes separated by '-' not in parameter then the single alpha code will serve as the starting point
        if not ('-' in alpha_codes_range):
            #convert 3 letter alpha-3 or numeric code into its 2 letter alpha-2 counterpart OR validate existing 2 letter alpha-2
            start_alpha_code = convert_to_alpha2(alpha_codes_range.upper().replace(' ', ''))

            #get list of alpha codes from start alpha code, alphabetically, using its index
            alpha_codes_list = sorted_alpha_codes[sorted_alpha_codes.index(start_alpha_code):]

            #alpha codes range parameter set to input alpha code to the last country code alphabetically (ZW)
            alpha_codes_range = start_alpha_code + "-ZW"
        else:
            #convert 3 letter alpha-3 or numeric code into its 2 letter alpha-2 counterpart OR validate existing 2 letter alpha-2
            start_alpha_code = convert_to_alpha2(alpha_codes_range.split('-')[0])
            end_alpha_code = convert_to_alpha2(alpha_codes_range.split('-')[1])

            #swap 2 alpha codes to ensure they're in alphabetical order
            if (start_alpha_code > end_alpha_code):
                temp_code = start_alpha_code
                start_alpha_code = end_alpha_code
                end_alpha_code = temp_code

            #alpha codes range parameter set to validated and converted start and end alpha code
            alpha_codes_range = start_alpha_code + "-" + end_alpha_code

            #get full range of alpha codes from range parameter 
            alpha_codes_list = [code for code in sorted_alpha_codes if start_alpha_code <= code <= end_alpha_code]
    else:
        #using all ISO 3166 alpha codes
        alpha_codes_list = sorted(iso3166.countries_by_alpha2.keys())

    #sort list of alpha codes alphabetically
    alpha_codes_list.sort()

    #exclude Kosovo if applicable
    if "XK" in alpha_codes_list: 
        alpha_codes_list.remove("XK")

    return alpha_codes_list, alpha_codes_range

def correct_columns(cols: list) -> list:
    """
    Update column names so all dataframes follow the column format of: ["Change", 
    "Description of Change", "Date Issued", "Source"].

    Parameters
    ==========
    :cols: list
        list of column names from header of parsed Changes table on wiki.

    Returns
    =======
    :renamed_cols: list
        list of columns updated to correct naming conventions.
    
    Raises
    ======
    TypeError:
        Input columns parameter isn't of type list.
    """
    #raise error if input columns are not in a list
    if not (isinstance(cols, list)):
        raise TypeError("Input column variable should be a list.")

    #return empty list if input list is empty
    if not cols:
        return cols

    #renaming rules in order of precedence
    rename_rules = {
        "Edition/newsletter": "Source",
        "Edition/Newsletter": "Source",
        "Newsletter/OBP": "Source",
        "Newsletter": "Source",
        "newsletter": "Source",
        "Edition": "Source",
        "Publication": "Source",
        "Date issued": "Date Issued",
        "Description": "Description of Change", 
        "Effective date of change": "Date Issued",
        "effective date of change": "Date Issued",
        "Effective date": "Date Issued",
        "Date of change": "Date Issued",
        "Date of Change": "Date Issued",
        "date issued": "Date Issued",
        "Short description of change (en)": "Description of Change",
        "Short description of change": "Description of Change",
        "Description of change": "Description of Change",
        "Description of Change in newsletter": "Description of Change",
        "Description of change in newsletter": "Description of Change",
        "description of change in newsletter": "Description of Change",
        "short description of change (en-gb)": "Description of Change",
        "Changes made": "Change",
        "Changes Made": "Change",
        "change": "Change",
        "Changes": "Change",
        "Code/Subdivision Change": "Change",
        "Code/Subdivision change": "Change",
        "Code/subdivision change": "Change",
        "Code/subdivision Change": "Change",
        "code/subdivision change": "Change",
        "code / subdivision change": "Change"
    }

    #match columns case-insensitively and ignoring spacing around "/", e.g "Code / subdivision change" & "Short description of change (en-gb)" on GB wiki
    normalise = lambda col: re.sub(r"\s*/\s*", "/", col.strip().rstrip(".")).lower()
    rename_rules = {normalise(key): value for key, value in rename_rules.items()}

    #apply column renaming rules in order
    renamed_cols = []
    for col in cols:
        col_cleaned = col.strip().rstrip(".")  # Remove full stop at end
        renamed_cols.append(rename_rules.get(normalise(col_cleaned), col_cleaned))

    return renamed_cols

def table_to_array(table_tag: Tag, soup: BeautifulSoup) -> tuple:
    """
    Convert HTML table into 2D array, including any embedded links and citations.

    Parameters
    ==========
    :table_tag: bs4.element.Tag
        BS4 Tag object of table element.
    :soup: bs4.BeautifulSoup
        The parsed BeautifulSoup object of the entire page, used to resolve citation links.

    Returns
    =======
    :table: tuple
        2D list of parsed rows and cell values from the HTML table.

    Raises
    ======
    TypeError
        Invalid type for input html table object.
    """
    #return empty array if table tag empty
    if table_tag is None:
        return []

    #raise error if invalid html table type input
    if not isinstance(table_tag, Tag):
        raise TypeError(f"Input table object must be of type bs4.element.Tag, got {type(table_tag)}.")

    #iterate over all rows (<tr>) and calculate and resolve rowspans/colspans
    rowspans = []
    rows = table_tag.find_all('tr')
    colcount = 0
    for r, row in enumerate(rows):
        cells = row.find_all(['td', 'th'], recursive=False)
        colcount = max(
            colcount,
            sum(int(c.get('colspan', 1)) or 1 for c in cells[:-1]) + len(cells[-1:]) + len(rowspans))
        rowspans += [int(c.get('rowspan', 1)) or len(rows) - r for c in cells]
        rowspans = [s - 1 for s in rowspans if s > 1]

    #initialize the 2D array to hold table data
    table = [[None] * colcount for _ in rows]
    rowspans = {}

    #per row: rowspans of the cells starting on it & whether a cell from an earlier row spans into it
    row_start_spans = [[] for _ in rows]
    spanned_from_above = [False] * len(rows)
    #table positions whose cell only contains a citation (e.g IN wiki Source column)
    citation_only = set()

    #iterate over all table rows (<tr>), extract cell values from tr td table elements
    for row, row_elem in enumerate(rows):
        spanned_from_above[row] = bool(rowspans)
        span_offset = 0
        for col, cell in enumerate(row_elem.find_all(['td', 'th'], recursive=False)):
            col += span_offset
            while rowspans.get(col, 0):
                span_offset += 1
                col += 1

            #get rowspan and colspan values, default to full span if not specified
            rowspan = rowspans[col] = int(cell.get('rowspan', 1)) or len(rows) - row
            colspan = int(cell.get('colspan', 1)) or colcount - col
            span_offset += colspan - 1
            row_start_spans[row].append(rowspan)

            ## Replace breakpoints <br> at end of lines with a full stop for continuity ##

            # convert <br>, </br> and <br/> tags to a unique placeholder before extracting text
            for br in cell.find_all("br"):
                br.replace_with("|||")
            #list items (e.g "columns list" of code changes on CN wiki) are separated the same as line breaks
            for li in cell.find_all("li"):
                li.append("|||")

            #extract text after replacing <br> tags
            value = cell.get_text().strip()

            #use regex to ensure <br> placeholders are replaced with ". " only after sentences, they shouldn't appear after ":", replace remaining ||| placeholders with space
            value = re.sub(r'([^\s\.:;,\|]) *\|\|\|', r'\1. ', value)
            value = re.sub(r':\s*\|\|\|', ': ', value) 
            value = value.replace("|||", " ")  


            #clean up spaces and double punctuation during regex conversion
            value = re.sub(r'\.\s*\.', '.', value)  
            value = re.sub(r'\s+', ' ', value).strip()  
            
            #add full stop to end of sentences
            if value and not value.endswith("."):
                value += "."

            #extract links from the cell
            links = cell.find_all('a', href=True)

            #add links to the cell text data
            link_texts = []
            for link in links:
                href = link['href']
                #ignore internal wiki links (/wiki/...) and protocol-relative wikipedia article links (//en.wikipedia.org/wiki/...)
                #& links to a section of the page itself (#Codes_before_Newsletter_II-3 on LV wiki)
                if not href.startswith(('/wiki/', '#')) and '//en.wikipedia.org/wiki/' not in href:
                    link_texts.append(href)

            #remove citation brackets from text, if applicable
            value = re.sub(r'\[\s*\d+\s*\]', '', value).strip()

            #check for citation links and extract, if applicable (e.g., #cite-note-3)
            citation_link = next((link for link in links if link['href'].startswith('#cite_note')), None)
            if citation_link:
                citation_id = citation_link['href'].lstrip('#')

                #find the corresponding citation element in the References section
                citation_elem = soup.find(id=citation_id)
                if citation_elem:
                    link_texts.clear()

                    #look for all links within the citation element
                    #a cell that is only a citation (e.g IN wiki Source column) uses the citation title unquoted, like other Source cells
                    is_citation_only = value.strip(" .") == ""
                    if is_citation_only:
                        citation_only.update(product(range(row, row + rowspan), range(col, col + colspan)))
                    citation_links = citation_elem.find_all('a', href=True)
                    link_texts = [
                        f"{citation_link.get_text(strip=True).strip(chr(34) + '“”') if is_citation_only else citation_link.get_text(strip=True)} - {citation_link['href']}"
                        for citation_link in citation_links if citation_link['href'].startswith('http')
                        and '//en.wikipedia.org/wiki/' not in citation_link['href']
                    ]

            #append links to the value if applicable, strip brackets and "-", the trailing full stop
            #of an empty cell would otherwise leave a leading " - " in the value
            if link_texts:
                value = value.rstrip(".").lstrip(" (")
                value += " - " + ", ".join(link_texts)
                value = value.lstrip(" - ")

            #remove any brackets, single or double quotations, any instances of "." before hyphen, "." before open bracket or "->"
            # value = value.strip("()").replace('""', '').replace('"', '').replace(". -", " -").replace(".-", " -") \
            #     .replace(".-", " -").replace(". (", " (").replace(". →", " →")
            value = value.strip("[]").replace('""', '').replace('"', "'").replace(". -", " -").replace(".-", " -") \
                .replace(".-", " -").replace(". (", " (").replace(". →", " →").replace(" :", ":").replace(" ;", ";")\
                    .replace(" .", ".").replace("(see below)", '')

            def ensure_balanced_parentheses(value: str) -> str:
                """
                Auxiliary function that ensures parentheses in the text are balanced. 
                Add a closing parenthesis if needed.
                """
                #count number of open & close brackets
                open_count = value.count("(")
                close_count = value.count(")")
                
                #add closing parenthesis if there's an unmatched opening one
                if open_count > close_count:
                    return value + ")"
                return value
            
            #ensure open brackets have matching closed one
            value = ensure_balanced_parentheses(value)

            #add full stop at the end of text, if applicable
            if row != 0 and value and not value.endswith('.'):
                value += "."

            #fill the table array with the cell content, accounting for rowspan and colspan
            for drow, dcol in product(range(rowspan), range(colspan)):
                try:
                    table[row + drow][col + dcol] = value
                    rowspans[col + dcol] = rowspan
                except IndexError:
                    pass

        #update rowspan values for the next row
        rowspans = {c: s - 1 for c, s in rowspans.items() if s > 1}

    #clean up table content by removing newline characters
    for row in range(len(table)):
        for col in range(len(table[row])):
            if table[row][col]:
                table[row][col] = table[row][col].replace('\n', "")

    #remove any "." from end of first embedded list which is the list of columns
    if (table):
        table[0] = [(item or "").rstrip('.') for item in table[0]]

        #a citation-only cell is only meaningful in the Source column, empty it elsewhere (e.g IN wiki Changes column)
        source_cols = {c for c, name in enumerate(correct_columns([item or "" for item in table[0]])) if name == "Source"}
        for r, c in citation_only:
            if r > 0 and c not in source_cols:
                table[r][c] = ""

        #merge rows of a single update split over several rows, i.e 2+ cells (e.g date & source) start on
        #the same row and span exactly the same rows, with no earlier cell spanning into them (e.g IN wiki)
        # ponytail: layout heuristic, FR (date span inside a longer source span) & TZ (1 spanned cell) are left unmerged
        merged_table, r = [table[0]], 1
        while r < len(table):
            spans = [s for s in row_start_spans[r] if s > 1]
            if len(spans) >= 2 and len(set(spans)) == 1 and not spanned_from_above[r]:
                block = table[r:r + spans[0]]
                merged_table.append(["; ".join(dict.fromkeys(v.rstrip(".") for v in values if v)) + "." if any(values) else ""
                    for values in zip(*block)])
                r += spans[0]
            else:
                merged_table.append(table[r])
                r += 1
        table = merged_table

    return table

def parse_date(date_str: str) -> str:
    """ 
    Convert a string date into '%Y-%m-%d' (YYYY-MM-DD) format. Handles multiple date formats, 
    including e.g. 20 August 2002, 20/08/2002, 2014-05-09 etc. 
    
    Parameters
    ========== 
    :date_str: str
        input date string to be converted into YYYY-MM-DD format.
    
    Returns
    ====== 
    :date_str: str
        inputted date, converted into YYYY-MM-DD format.
    
    Raises
    ======
    ValueError:
        Unsupported date format.
    """
    #remove any date suffixes (st, nd, rd, th), if applicable for '%d %B %Y' format, remove leading/trailing spaces and trailing full stops
    # if any(suffix in date_str for suffix in ["st", "nd", "rd", "th"]):
    # date_str = re.sub(r'(\d+)(st|nd|rd|th)', r'\1', date_str)
    date_str = re.sub(r'(\d+)(st|nd|rd|th)', r'\1', date_str.strip().rstrip("."))

    #list of accepted data formats
    date_formats = ['%Y-%m-%d', '%d %B %Y', '%Y-%d-%m', '%d/%m/%Y', '%d-%m-%Y']

    #iterate over each date format, identifying which format the input date str is
    for fmt in date_formats:
        try:
            #parse the date
            parsed_date = datetime.strptime(date_str, fmt)
            
            #handle potential '%Y-%d-%m' ambiguity (month in day position, vice versa)
            if fmt == '%Y-%d-%m':
                day = int(date_str.split('-')[1])  
                #if day is greater than 12, swap day and month
                if day > 12: 
                    return parsed_date.strftime('%Y-%m-%d')
                else:
                    raise ValueError(f"Invalid %Y-%d-%m date format: {date_str}.")
            
            #return the date in '%Y-%m-%d' for other formats
            return parsed_date.strftime('%Y-%m-%d')
        #go to next date format and try converting again
        except ValueError:
            continue
    raise ValueError(f"Date format not recognized: {date_str}.")

def get_year(row: str) -> int:
    """ 
    Extract year from date row.

    Parameters
    ==========
    :row: str
        row/string to parse year value from, including "corrected" date rows.
    
    Returns
    =======
    :datetime.strptime(parsed_date, '%Y-%m-%d').year: str
        year from current row date.
    """
    if "corrected" in row:
        original_date = re.sub(r"\(.*\)", "", row).strip()
    else:
        original_date = row.strip()
    parsed_date = parse_date(original_date)
    return datetime.strptime(parsed_date, '%Y-%m-%d').year

def extract_corrected_date(row: str) -> str:
    """ 
    Extract new date from row if date of changes has been "corrected", remove any 
    full stops/punctuation and whitespace. 

    Parameters
    ========= 
    :row: str
        row/string to parse corrected date value from.

    Returns
    =======
    :match.group(1).strip()|"": str
        "corrected" date from publication date in row. If no "corrected" date in
        string then an empty string is returned.
    """
    match = re.search(r"\(corrected ([^)]+)\)", row.replace(".", ''))
    return f"(corrected {match.group(1).strip()})" if match else ""

def remove_corrected_date(row: str) -> str:
    """ 
    Parse original date and temporarily remove "corrected" date, remove any full 
    stops/punctuation and whitespace. 

    Parameters
    ========= 
    :row: str
        row/string to remove corrected date value from.

    Returns
    =======
    :cleaned_row: str
        row date string with corrected date removed.
    """
    #remove corrected date text within parentheses (e.g., "(corrected ...)")
    cleaned_row = re.sub(r"\(.*?\)", "", row.replace(".", ''))
    #remove punctuation, full stops and normalize whitespace
    return re.sub(r'\s+', ' ', cleaned_row.strip())

def remove_extra_spacing(row: str):
    """ 
    Remove extra spacing from string. 
    
    Parameters
    ==========
    :row: str
        input string.
        
    Returns
    =======
    :row: str
        row string with extra spacing removed. 
    """
    row = re.sub(' +', ' ', row)
    row = re.sub(r' \.', '.', row) 
    return row

def export_updates(iso3166_updates_data: dict, export_folder: str="iso3166-updates-output", export_filename: str="iso3166-updates", 
    export_json: bool=True, export_csv: bool=False, export_xml: bool=False, concat_updates: bool=True, alpha_codes: list=[], alpha_codes_range: str="", year: list=[], 
    year_range: bool=False, year_greater_than: bool=False, year_less_than: bool=False, year_not_equal: bool=False) -> None:
    """
    Export the exported ISO 3166 updates data to JSON, CSV or XML files in export folder. The various 
    input parameters are required for the naming of the exported files which differ depending on the 
    alpha codes and year parameters. If the concat_updates parameter is set then the data objects will 
    be exported to the one JSON file otherwise they will be exported to separate files. By default, the
    data will be exported to a JSON. 

    Parameters
    ==========
    :iso3166_updates_data: dict
        object of all exported ISO 3166 updates data.
    :export_folder: str (default="iso3166-updates-output")
        folder name to store JSON & CSV outputs for all country's ISO 3166 updates.
    :export_filename: str (default="iso3166-updates")
        base filename for JSON & CSV output files of inputted country's ISO 3166 updates.
    :concat_updates: bool (default=True)
        if multiple alpha codes input, concatenate updates into one JSON/CSV file
        (concat_updates=True) or into separately named files in export folder
        (concat_updates=False). By default all country's updates will be compiled 
        into the same file.
    :export_json: bool (default=True)
        export all ISO 3166 updates for inputted countries into JSON format in export folder.
    :export_csv: bool (default=False)
        export all ISO 3166 updates for inputted countries into CSV format in export folder.
    :export_xml: bool (default=False)
        export all ISO 3166 updates for inputted countries into XML format in export folder.
    :alpha_codes: list (default=[])
        comma separated list of ISO 3166-1 alpha-2, alpha-3 or numeric country codes,
        to get the latest ISO 3166 updates from. Any alpha-3 or numeric codes input 
        are converted to their alpha-2 equivalent. If less than 10 alpha codes in
        list these will be appended to export filename, otherwise the alpha codes wont
        be included in filename.
    :alpha_codes_range: (default="")
        a range of 2 ISO 3166-1 alpha-2, alpha-3 or numeric country codes to export the updates 
        data from, separated by a '-'. The code on the left hand side will be the starting alpha 
        code and the code on the right hand side will be the final alpha code to which the data 
        is exported from, e.g AD-LV, will export all updates data from Andorra to Latvia, 
        alphabetically. Useful if a subset of codes are required. If only a single alpha code 
        input then it will serve as the starting country.
    :year_range: bool (default=False)
        set to True if a range of years are input into year parameter e.g "2002-2010" etc.
        Function will remove all rows in Dataframe that aren't in specified year range.
    :year_less_than: bool (default=False)
        set to True if less than symbol is input into year parameter e.g "<2018" etc.
        Function will remove all rows in Dataframe that are greater than or equal to
        specified year.
    :year_greater_than: bool (default=False)
        set to True if greater than symbol is input into year parameter e.g ">2005" etc.
        Function will remove all rows in Dataframe that are less than specified year.
    :year_not_equal: bool (default=False)
        set to True if not equal to  symbol is input into year parameter e.g "<>2020" etc.
        Function will remove all rows in Dataframe that have the input publication year.

    Returns
    =======
    None

    Raises
    ======
    ValueError:
        No input ISO 3166 updates data.
    TypeError:
        Input data is not of correct type list.
    """
    #both export bool parameters not set
    if (not export_json and not export_csv and not export_xml):
        print("Export JSON, CSV and XML parameters all set to False so ISO 3166 Updates data not exported to any format.")
        return None
    
    #create export folder if it doesn't exist
    if not os.path.exists(export_folder):
        os.makedirs(export_folder)

    #raise error if no input data
    if not (iso3166_updates_data):
        raise ValueError("No ISO 3166 data to export, empty dict input.")

    #base filename
    base_filename = os.path.splitext(export_filename)[0]

    #convert alpha codes str into list
    if not (isinstance(alpha_codes, list)):
        alpha_codes = alpha_codes.split(",")

    #raise error if input data object is not of correct dict data type
    if not (isinstance(iso3166_updates_data, dict)):
        raise TypeError("Input data object should be of type dict and in the format: \
                        {'AA': []}, where AA is the alpha country code and [] is its list of updates.")

    #check to see if dictionary only contains empty country updates data, if so csv export is skipped
    all_empty = all(isinstance(value, list) and not value for value in iso3166_updates_data.values())

    #if exporting to CSV need to add country code column to identify each row's updates
    if (export_csv and not all_empty):
        #dataframe for csv export
        csv_iso3166_df = pd.DataFrame()

        #flatten the dictionary and add the "Country Code" column
        flattened_data = []
        for country_code, updates in iso3166_updates_data.items():
            for update in updates:
                flattened_update = {**update, 'Country Code': country_code}
                flattened_data.append(flattened_update)

        #convert flattened data to DataFrame
        csv_iso3166_df = pd.DataFrame(flattened_data)

        #if empty dataframe, reset export_csv flag to False 
        if (csv_iso3166_df.empty):
            export_csv = False
        else:
            #reindex columns in dataframe
            csv_iso3166_df = csv_iso3166_df[['Country Code', 'Change', 'Description of Change', 'Date Issued', 'Source']]

            #remove country code column if only one country's updates data exported, otherwise sort them alphabetically
            if (csv_iso3166_df["Country Code"].nunique() == 1):
                csv_iso3166_df.drop("Country Code", axis=1, inplace=True)
            else:
                csv_iso3166_df.sort_values('Country Code', kind="stable", inplace=True)

            #iterate over dict, removing 'Country Code' from nested dicts which isn't required for JSON export
            iso3166_updates_data = {k: [{key: val for key, val in record.items() if key != 'Country Code'} for record in v] for k, v in iso3166_updates_data.items()}

    #export to XML if bool set and data is non-empty
    if (export_xml and not all_empty):
        
        #create XML tree element 
        xml_root = ET.Element("ISO3166Updates")
        #iterate through country code and updates data, appending each as a child/sub element of the XML tree
        for country_code, updates in iso3166_updates_data.items():
            country_elem = ET.SubElement(xml_root, "Country", code=country_code)
            for update in updates:
                update_elem = ET.SubElement(country_elem, "Update")
                for key, value in update.items():
                    child = ET.SubElement(update_elem, key.replace(" ", "_"))
                    child.text = str(value)

    #construct export filename when we are concatenating all exported updates into one output file
    if (concat_updates):
        #base filename
        export_filename_concat_updates = base_filename

        #append alpha codes or range of alpha codes to filename, don't append if more than 10 individual alpha codes input
        if (len(alpha_codes) <= 10 and alpha_codes != []):
            export_filename_concat_updates += f"_{','.join(alpha_codes)}"
        elif (alpha_codes_range and alpha_codes == []):
            export_filename_concat_updates += f"_{alpha_codes_range}"

        #append year parameters to filename, if applicable
        if (year != [''] and year != []):
            if (year_greater_than):
                export_filename_concat_updates += f"_>{','.join(year)}"
            elif (year_less_than):
                export_filename_concat_updates += f"_<{','.join(year)}"
            elif (year_range):
                export_filename_concat_updates += f"_{year[0]}-{year[1]}"

            elif (year_not_equal):
                export_filename_concat_updates += f"_<>{','.join(year)}"
            else:
                export_filename_concat_updates += f"_{','.join(year)}"

        #export updates into the same JSON
        if (export_json):
            with open(os.path.join(export_folder, export_filename_concat_updates + ".json"), "w") as write_file:
                json.dump(iso3166_updates_data, write_file, indent=4, ensure_ascii=False)
            print(f"\nAll ISO 3166 updates exported to JSON: {os.path.join(export_folder, export_filename_concat_updates)}.json.")
        #export updates into the same CSV 
        if (export_csv and not all_empty):
            csv_iso3166_df.to_csv(os.path.join(export_folder, os.path.splitext(export_filename_concat_updates)[0] + ".csv"), index=False)
            print(f"\nAll ISO 3166 updates exported to CSV: {os.path.join(export_folder, export_filename_concat_updates)}.csv.")
        #export updates into the same XML 
        if (export_xml and not all_empty):

            #convert ElementTree to a pretty-printed XML string
            long_xml_string = ET.tostring(xml_root, 'utf-8')
            parsed_xml_elem = minidom.parseString(long_xml_string)
            pretty_xml_as_string = parsed_xml_elem.toprettyxml(indent="  ")

            #write to file
            with open(os.path.join(export_folder, os.path.splitext(export_filename_concat_updates)[0] + ".xml"), "w", encoding="utf-8") as f:
                f.write(pretty_xml_as_string)

            print(f"\nAll ISO 3166 updates exported to XML: {os.path.join(export_folder, export_filename_concat_updates)}.xml.\n")

    #updates data being exported to different individual files
    else:
        #iterate over each updates object, getting its export filename
        for update in iso3166_updates_data:
            
            #base filename
            export_filename_no_concat_updates = base_filename

            #append alpha-2 codes and list of years or gt/lt/range symbols, if applicable, to separate files
            if (year != [''] and year != []):
                if (year_greater_than):
                    export_filename_no_concat_updates += f"_{update}_>{','.join(year)}"
                elif (year_less_than):
                    export_filename_no_concat_updates += f"_{update}_<{','.join(year)}"
                elif (year_range):
                    export_filename_no_concat_updates += f"_{update}_{year[0]}-{year[1]}"
                elif (year_not_equal):
                    export_filename_no_concat_updates += f"_{update}_<>{','.join(year)}"
                else:
                    export_filename_no_concat_updates += f"_{update}-{','.join(year)}"
            else:
                export_filename_no_concat_updates += f"_{update}" 

            #export updates into separate JSON
            if (export_json):
                with open(os.path.join(export_folder, export_filename_no_concat_updates + ".json"), "w") as write_file:
                    json.dump(iso3166_updates_data[update], write_file, indent=4, ensure_ascii=False)
            #export updates into separate CSV, extract current country codes rows, drop country code column
            if (export_csv and not all_empty):
                current_update_df = csv_iso3166_df[csv_iso3166_df['Country Code'] == update]
                current_update_df = current_update_df.drop("Country Code", axis=1)
                current_update_df.to_csv(os.path.join(export_folder, export_filename_no_concat_updates + ".csv"), index=False)
            #export updates to XML 
            if (export_xml and not all_empty):

                #convert ElementTree to a pretty-printed XML string
                long_xml_string = ET.tostring(xml_root, 'utf-8')
                parsed_xml_elem = minidom.parseString(long_xml_string)
                pretty_xml_as_string = parsed_xml_elem.toprettyxml(indent="  ")

                #write to file
                with open(os.path.join(export_folder, os.path.splitext(export_filename_no_concat_updates)[0] + ".xml"), "w", encoding="utf-8") as f:
                    f.write(pretty_xml_as_string)

        print(f"All ISO 3166 updates exported to output folder: {export_folder}.")    

def add_remarks_data(iso3166_df: pd.DataFrame, remarks_data: dict, add_once_per_part: bool=False) -> pd.DataFrame:
    """
    Append any remarks for a country's updates to their Change or Description of 
    Change attribute, as per the country's ISO page. These remarks are supplementary 
    info on the specific update and are split into parts, usually 1 to 3. By default, 
    the remarks are appended to the end of each update where they are mentioned but 
    if the parameter add_once_per_part is set to True, the individual remarks will 
    only be appended once per country updates object. The remarks data is separately 
    parsed from the get_updates_df_selenium function.

    Parameters
    ==========
    :iso3166_df: pd.DataFrame
        input dataframe of individual country ISO 3166 updates.
    :remarks_data: dict
        parsed remarks data parts for individual country, if applicable.
    :add_once_per_part: bool (default=False)
        if True, only add the individual remarks data once per country
        updates object, otherwise they will be appended to each instance
        of the remarks. 

    Returns
    =======
    :iso3166_df: pd.DataFrame
        input dataframe of individual country ISO 3166 updates, with 
        the remarks data appended, if applicable.

    Raises
    ======
    TypeError:
        Input updates data isn't a dataframe.
    """
    #set that maintains if the current remarks part has been added
    globally_added_parts = set()

    #iterate over each row in dataframe, append remarks data to each applicable attribute 
    for index, row in iso3166_df.iterrows():
        #parse change attribute values for current row
        change_text = (row.get("Change") or "").strip().rstrip('.')
        desc_of_change_text = (row.get("Description of Change") or "").strip().rstrip('.')

        updated_change = change_text
        updated_desc = desc_of_change_text

        #iterate over each remark part (1 to 4), add remarks data where individual remark part found
        for part_num in range(1, 5):
            part_key = f"part{part_num}"
            remark_key = f"remark part {part_num}"
            #search for current remark part using regex
            pattern = rf"{re.escape(remark_key)}(?=[\s;:.,)]|$)"
            remark_value = remarks_data.get(part_key)

            #skip to next remark part if current one not found
            if not remark_value:
                continue
            
            #remark text to be appended to attribute
            remark_text = f"(Remark part {part_num}: {remark_value})"

            #add once globally if flag is set, go to next iterationj
            if (add_once_per_part and part_key in globally_added_parts):
                continue
            
            #if remark found in current Change attribute value, append to it
            if re.search(pattern, change_text.lower()) and remark_text not in updated_change:
                updated_change += f". {remark_text}"
                if add_once_per_part:
                    globally_added_parts.add(part_key)

            #if remark found in current Desc of Change attribute value, append to it
            if re.search(pattern, desc_of_change_text.lower()) and remark_text not in updated_desc:
                updated_desc += f". {remark_text}"
                if add_once_per_part:
                    globally_added_parts.add(part_key)

        #add final full stop to attribute if needed
        if (updated_change and not updated_change.endswith('.')):
            updated_change += '.'
        if (updated_desc and not updated_desc.endswith('.') and updated_desc != ""):
            updated_desc += '.'

        #add new Change or Desc of Change value to dataframe
        iso3166_df.at[index, "Change"] = updated_change
        iso3166_df.at[index, "Description of Change"] = updated_desc

    return iso3166_df

#known spelling, code & punctuation mistakes in the ISO OBP change history text, signed off in the
#"ISO OBP typo hard fixes" report: (alpha-2 code, Date Issued, text to find, replacement)
ISO_TYPO_FIXES = [
    #spelling
    ("BO", "2024-02-29", "with a coma", "with a comma"),
    ("FM", "2024-02-29", "with a coma", "with a comma"),
    ("IR", "2024-02-29", "with a coma", "with a comma"),
    ("KP", "2024-02-29", "with a coma", "with a comma"),
    ("VE", "2024-02-29", "with a coma", "with a comma"),
    ("FM", "2024-02-29", "Micronesia Federate states", "Micronesia (Federated States of)"),
    ("FR", "2021-11-25", "departemental", "departmental"),
    ("FR", "2021-11-25", "parent subdivion", "parent subdivision"),
    ("GR", "2019-11-22", "corrrection", "correction"),
    ("ID", "2014-10-30", "formely", "formerly"),
    ("JP", "2015-11-27", "Delation of", "Deletion of"),
    ("LT", "2014-10-31", "Add of 7 city municipality, 44 district municipality and 9 municipality",
        "Addition of 7 city municipalities, 44 district municipalities and 9 municipalities"),
    ("NP", "2022-11-29", "location variation for NP-2", "local variation for NP-P2"),
    ("OM", "2015-11-27", "governate", "governorate"),
    ("PK", "2017-11-23", "‘alāqahilaqa", "‘alāqah"),
    ("ZM", "2020-11-24", "Correction du Code Source", "Correction of the Code Source"),
    #codes
    ("LA", "2016-11-15", "LA-O, A-KH", "LA-HO, LA-KH"),
    ("LA", "2016-11-15", "LA-XI, LA-XI", "LA-XI"),
    ("MH", "2017-11-23", "MH-WTH, WTJ", "MH-WTH, MH-WTJ"),
    #punctuation & repetition
    ("BG", "2013-02-06", "Alignment with ISO 3166-2 of the local short name Alignment with ISO 3166-2 of the local short name",
        "Alignment with ISO 3166-2 of the local short name"),
    ("CN", "2017-11-23", "CN-HL CN-JS", "CN-HL, CN-JS"),
    ("NP", "2022-11-29", "NP-SE: Update", "NP-SE; Update"),
    ("ID", "2026-08-26", "typo :", "typo:"),
]

def fix_iso_typos(iso3166_updates: dict) -> dict:
    """
    Correct known typos in the ISO OBP text of the updates (ISO_TYPO_FIXES). Each fix only
    applies to its country's updates whose Date Issued starts with the fix's date (so
    "(corrected ...)" dates still match), in both the Change and Description of Change
    attributes. Running it again changes nothing.

    Parameters
    ==========
    :iso3166_updates: dict
        exported updates dict, keyed by alpha-2 code.

    Returns
    =======
    :iso3166_updates: dict
        input updates dict with the typos corrected, edited in place.
    """
    # ponytail: exact strings scoped to country + date, no warning when ISO fixes a typo upstream & a fix stops matching
    for alpha2, date, find, replace in ISO_TYPO_FIXES:
        for update in iso3166_updates.get(alpha2, []):
            if update.get("Date Issued", "")[:10] == date:
                for attribute in ("Change", "Description of Change"):
                    if isinstance(update.get(attribute), str):
                        update[attribute] = update[attribute].replace(find, replace)
    return iso3166_updates

def manual_updates(iso3166_updates: dict, year: str, year_range: bool=False, year_greater_than: bool=False, 
    year_less_than: bool=False, year_not_equal: bool=False) -> dict:
    """
    Nothing's perfect, and that includes the data on the wiki and ISO page. 
    This is a temporary function that completes several manual data fixes to 
    the updates data, due to a spelling, grammar or format mistakes on the 
    exported data from the data sources. The function will be removed in  
    a later version of the software.  

    Parameters
    ==========
    :iso3166_updates: dict
        exported updates dict to add manual changes to. 
    :year: str 
        str of year(s). Only the ISO 3166 updates for the selected year for a particular
        country will be returned. If empty then all years of updates are returned.
    :year_range: bool (default=False)
        set to True if a range of years are input into year parameter e.g "2002-2010" etc.
        Function will remove all rows in Dataframe that aren't in specified year range.
    :year_less_than: bool (default=False)
        set to True if less than symbol is input into year parameter e.g "<2018" etc.
        Function will remove all rows in Dataframe that are greater than or equal to
        specified year.
    :year_greater_than: bool (default=False)
        set to True if greater than symbol is input into year parameter e.g ">2005" etc.
        Function will remove all rows in Dataframe that are less than specified year.
    :year_not_equal: bool (default=False)
        set to True if not equal to symbol is input into year parameter e.g "<>2020" etc.
        Function will remove all rows in Dataframe that have the input publication year.

    Returns
    =======
    :iso3166_updates: dict
        exported updates dict with manual changes added to it.
    """
    #corrections to individual updates, by country & date. "Replace" corrects a part of the update's text & does nothing once the data source
    #itself is corrected, so prefer it. Otherwise "Add" adds the object, "Delete" deletes it & any other attributes overwrite its values
    manual_updates = {
        "CA": [{"Date Issued": "2002-05-21", "Replace": {"Codes: CA-NF Newfoundland -> CA-NL Newfoundland and Labrador": "Name change: CA-NF Newfoundland -> Newfoundland and Labrador"}}],
        "CZ": [{"Date Issued": "2016-11-15", "Replace": {"CZ-625 to 645": "CZ-625 to CZ-645", ", Z-O to": ", CZ-MO to"}}],
        "EG": [{"Date Issued": "2007-12-13", "Replace": {"Subdivision added: EG-LX": "Subdivisions added: EG-LX"}}],
        "ES": [{"Date Issued": "2010-02-03", "Replace": {"Codes: (to correct duplicate use).": "Codes (to correct duplicate use):", "La Rioja: (autonomous": "La Rioja (autonomous"}}],
        "FI": [{"Date Issued": "2022-11-29", "Replace": {"Name change: Satakunda": "Name change: FI-17 Satakunda"}}],
        "FR": [{"Date Issued": "2016-11-15", "Replace": {"FR-GR, FR-MQ": "FR-GF, FR-MQ"}}],
        "GB": [{"Date Issued": "2010-06-30", "Replace": {"Update and reorganisation of the subdivision data, update of the list source.":
            "Update and reorganization of the subdivision data and update of the list source."}}],
        #the second edition's note is the description, as for the other countries' 2007-12-13 updates
        "GN": [{"Date Issued": "2007-12-13", "Change": "Updated or new codes listed in the second edition of ISO 3166-2 (details not given).",
            "Description of Change": "Second edition of ISO 3166-2 (this change was not announced in a newsletter).",
            "Source": "ISO 3166-2:2007 - https://www.iso.org/standard/39718.html."}],
        "GR": [{"Date Issued": "2016-11-15", "Replace": {" R-7,": " GR-17,", "GR-12, GR-31": "GR-12, GR-13, GR-31"}}],
        "MA": [{"Date Issued": "2018-04-20", "Replace": {"MA-01 - MA-16. MA-MDF. MA-MMD.": "MA-01 - MA-16. MA-MMD."}}],
        "MV": [{"Date Issued": "2018-11-26", "Replace": {"MV-04 Ari Atholhu Uthuruburi ->": "MV-04 Felidhu Atholhu ->", "MV-14 Ari Atholhu Uthuruburi ->": "MV-14 Nilandhe Atholhu Uthuruburi ->",
            "MV-27 -> Huvadhuatholhu": "MV-27 Huvadhu Atholhu Uthuruburi -> Huvadhuatholhu", "MV-UN and. MV-US": "MV-UN and MV-US"}}],
        "PL": [{"Date Issued": "2018-11-26", "Replace": {f"{old} -> {new}.": f"PL-{old} -> PL-{new}." for old, new in (pair.split("-") for pair in
                "DS-02 KP-04 LB-08 LD-10 LU-06 MA-12 MZ-14 OP-16 PD-20 PK-18 PM-22 SK-26 SL-24 WN-28 WP-30 ZP-32".split())}},
            {"Date Issued": "2023-11-23", "Replace": {" 04 Kujawsko": " PL-04 Kujawsko", " 28 Warmińsko": " PL-28 Warmińsko"}}],
        "SD": [{"Date Issued": "2015-11-27", "Replace": {"SD-DN ? ->": "SD-DN ->", "SD-NO ? ->": "SD-NO ->"}}],
        "TL": [{"Date Issued": "2011-12-13", "Replace": {"Spelling change. TL-DI": "Spelling change: TL-DI"}}],
        "TW": [{"Date Issued": "2016-11-15", "Replace": {"(each) district -> county (each) municipality -> city": "Subdivision category changes: (each) district -> county; (each) municipality -> city"}},
            {"Date Issued": "2015-11-27", "Replace": {
                "Subdivision added: Kinmen (district): TW-KIN. Lienchiang (district): TW-LIE. New Taipei (special municipality): TW-NWT.":
                    "Subdivisions added: TW-KIN Kinmen (district). TW-LIE Lienchiang (district). TW-NWT New Taipei (special municipality).",
                "Subdivision deleted: Kaohsiung (district): TW-KHQ. Tainan (district): TW-TNQ. Taipei (district): TW-TPQ. Taichung (district): TW-TXQ.":
                    "Subdivisions deleted: TW-KHQ Kaohsiung (district). TW-TNQ Tainan (district). TW-TPQ Taipei (district). TW-TXQ Taichung (district).",
                "Subdivision category changed: Taoyuan (TW-TAO): district": "Subdivision category changes: TW-TAO Taoyuan: district",
                "Tainan (TW-TNN):": "TW-TNN Tainan:", "Taichung (TW-TXG):": "TW-TXG Taichung:"}}],
        "UG": [{"Date Issued": "2016-11-15", "Replace": {"UG-314 to G-315": "UG-314 to UG-315", "UG-421 to UG-22, G-422": "UG-421 to UG-422, UG-422"}}],
        "VN": [{"Date Issued": "2011-12-13", "Replace": {"Subdivision layout: 5 provinces -> 5 municipalities": "Codes: Can Tho: VN-48 -> VN-CT. Da Nang: VN-60 -> VN-DN. Ha Noi: VN-64 -> VN-HN. Hai Phong: VN-62 -> VN-HP. Ho Chi Minh: VN-65 -> VN-SG. "
            "Subdivision category changes: VN-CT, VN-DN, VN-HN, VN-HP, VN-SG province -> municipality"}}],
        "YE": [{"Date Issued": "2015-11-27", "Replace": {"YE-AD. YE-AM. YE-BA. YE-DA. YE-MA.": "YE-AD, YE-AM, YE-BA, YE-DA, YE-MA."}}],
        "ZA": [{"Date Issued": "2004-03-08", "Replace": {"Subdivision: ZA-NP": "Codes: ZA-NP"}}]
    }

    def extract_date(date_str):
        """ Extract original date from Date Issued attribute in YYYY-MM-DD format. """
        #extract the original date (YYYY-MM-DD) 
        match = re.search(r"\d{4}-\d{2}-\d{2}", date_str)
        return datetime.strptime(match.group(), "%Y-%m-%d")

    #iterate over main updates object, making the changes, additions or deletions to the existing updates object 
    for country_code, updates_list in manual_updates.items():
        for update in updates_list:
            #parse individual attributes from updates object, including addition/deletion flags
            date_issued = update.get("Date Issued")
            add_flag = update.get("Add", 0)
            delete_flag = update.get("Delete", 0)
            change = update.get("Change", "")
            description = update.get("Description of Change", "")
            #create default value for Source attribute when adding a manual update
            source = update.get("Source", f"Online Browsing Platform (OBP) - https://www.iso.org/obp/ui/#iso:code:3166:{country_code}.")

            #skip to next iteration if current country code of updates isn't in the main dict
            if country_code not in iso3166_updates:
                continue
            
            #updates per country
            entries = iso3166_updates[country_code]

            #correct parts of the update's text, matching the date without any "corrected" date
            if "Replace" in update:
                for entry in entries:
                    if entry["Date Issued"].startswith(date_issued):
                        for attribute in ("Change", "Description of Change"):
                            for old, new in update["Replace"].items():
                                entry[attribute] = entry[attribute].replace(old, new)
                continue

            #delete object from country's updates if delete attribute is set, using its date
            if delete_flag:
                iso3166_updates[country_code] = [entry for entry in entries if entry.get("Date Issued") != date_issued]
                continue

            #append new update to country updates
            if add_flag:
                iso3166_updates[country_code].append({
                    "Change": change,
                    "Description of Change": description,
                    "Date Issued": date_issued,
                    "Source": source
                })
                #skip to next iteration
                continue
            
            #iterate over individual updates, search using date, make change to relevant attribute (Change, Desc of Change or Source)
            for entry in entries:
                if entry.get("Date Issued") == date_issued:
                    if change:
                        entry["Change"] = change
                    if description:
                        entry["Description of Change"] = description
                    if source:
                        entry["Source"] = source
                    break
    
    #iterate over updates dict, resort objects by date
    for country_code, updates in iso3166_updates.items():
        updates.sort(key=lambda entry: extract_date(entry.get("Date Issued", "")), reverse=True)

    #normalise every update in the object, converting any Unicode hyphens in its
    #attributes to ASCII and enforcing its own country code in any OBP source URL,
    #guarding against bad data in the scraped updates and manual updates above
    for country_code, updates in iso3166_updates.items():
        iso3166_updates[country_code] = [normalise_update(update, country_code) for update in updates]

    #object to store year filtered updates
    filtered = {}
    
    #filter out updates by year if parameter set
    if (year != ['']):
        #iterate over each country updates object, filtering by year if applicable
        for country_code, entries in iso3166_updates.items():
            new_entries = []
            for entry in entries:
                #parse year from date
                entry_year = str(get_year(entry.get("Date Issued", "")))
                if not entry_year:
                    #skip to next iteration
                    continue

                #filter updates based on year conditions
                if year_greater_than and entry_year >= str(year[0]):
                    new_entries.append(entry)
                elif year_less_than and entry_year < str(year[0]):
                    new_entries.append(entry)
                elif year_range and str(year[0]) <= entry_year <= str(year[1]):
                    new_entries.append(entry)
                elif year_not_equal and entry_year not in map(str, year):
                    new_entries.append(entry)
                elif not (year_greater_than or year_less_than or year_range or year_not_equal):
                    if entry_year in map(str, year):
                        new_entries.append(entry)

            #store new year filtered updates
            filtered[country_code] = new_entries

        iso3166_updates = filtered

    return iso3166_updates

