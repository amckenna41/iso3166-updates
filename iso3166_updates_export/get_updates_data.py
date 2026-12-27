import time
import pandas as pd
import requests
import random
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from iso3166_updates_export.driver import *
from iso3166_updates_export.parse_updates_data import *
from iso3166_updates_export.utils import *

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

class ISOWebsiteBlockedError(Exception):
    """ The ISO website returned a bot check instead of the country's page. """

def parse_obp_change_history(soup: BeautifulSoup) -> list | None:
    """
    Get the rows of a country's "Change history of country code" table on the ISO website (OBP), as
    (date, English short description of change) pairs, or None if the page has no such table. Used
    by the Selenium scraper & by refresh_snapshot.py for a page saved from a browser.

    Parameters
    ==========
    :soup: BeautifulSoup
        parsed HTML of the country's OBP page.

    Returns
    =======
    :change_history: list | None
        list of (date, English short description of change) pairs, or None if the page has
        no change history table.
    """
    changes_table = None
    #look for the section heading in heading tags only (h1-h6), a container element's text would match any heading
    for header in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        header_text = header.get_text(strip=True).lower()
        if ('change history of country code' in header_text or 'historique des modifications des codes de pays' in header_text):
            changes_table = header.find_next("table")
            if changes_table:
                break
    #otherwise use the first table whose header row looks like a change history (date + change/description columns)
    if not changes_table:
        terms = {"date", "change", "description", "modification", "correction"}
        for table in soup.find_all("table"):
            first_row = table.find("tr")
            cell_texts = [c.get_text(strip=True).lower() for c in first_row.find_all(["th", "td"])] if first_row else []
            if sum(1 for term in terms if any(term in cell for cell in cell_texts)) >= 2:
                changes_table = table
                break
    if not changes_table:
        return None

    rows = changes_table.find_all("tr")
    #take the English description column, not the French one
    change_col_idx = 1
    for idx, cell in enumerate(rows[0].find_all(["th", "td"]) if rows else []):
        header_text = cell.get_text(strip=True).lower()
        if "(en)" in header_text or header_text in ("short description of change", "description of change"):
            change_col_idx = idx
            break
    change_history = []
    for row in rows[1:]:
        cols = row.find_all("td")
        if len(cols) < 2 or change_col_idx >= len(cols):
            continue
        date_issued = cols[0].get_text(strip=True)
        #keep the spaces between nested elements, then collapse whitespace
        change_text = ' '.join(cols[change_col_idx].get_text(" ", strip=True).split())
        if date_issued and change_text:
            change_history.append((date_issued, change_text))
    return change_history

def get_updates_df_selenium(alpha_code: str, driver: webdriver=None, include_remarks_data: bool=True, verbose: bool=False) -> tuple:
    """
    Parse the ISO table from the official ISO.org website for a given country code.
    
    Parameters
    ==========
    :alpha_code: str
        ISO 3166-1 country code (alpha-2, alpha-3, or numeric). Will be converted to alpha-2.
    :driver: webdriver (optional)
        Selenium WebDriver instance to reuse. If not provided, a new driver will be created.
        If provided, the driver will NOT be closed after use (caller is responsible for cleanup).
    :verbose: bool (default=True)
        If True, display progress information during execution.
    
    Returns
    =======
    :tuple
        Tuple of (pd.DataFrame, dict):
        - DataFrame with columns: Date Issued, Change, Description of Change, Source
        - Empty dict for remarks (not available in this implementation)
    
    Raises
    ======
    ValueError:
        If alpha code cannot be converted to alpha-2 format or page parsing fails.
    TimeoutException:
        If page fails to load within timeout period.
    """
    
    # Convert to alpha-2 code if necessary
    try:
        alpha2 = convert_to_alpha2(alpha_code)
    except Exception as e:
        raise ValueError(f"Invalid country code: {alpha_code}. Error: {e}")
    
    if verbose:
        print(f"[ISO] Processing country code: {alpha2}")
    
    # Use provided driver or create a new one
    driver_instance = None
    driver_created_locally = False
    changes_data = []
    
    try:
        # Use provided driver if available, otherwise create new one
        if driver is not None:
            driver_instance = driver
            if verbose:
                print("[ISO] Using provided webdriver...")
        else:
            if verbose:
                print("[ISO] Initializing Selenium webdriver...")
            driver_instance = create_driver()
            driver_created_locally = True
        
        # Use /en/ path to guarantee English locale and correct rendering of the
        # "Change history of country code" h3 heading; the short URL (without /en/)
        # is still used for the Source field to match expected test/JSON output.
        iso_nav_url = "https://www.iso.org/obp/ui/en/#iso:code:3166:" + alpha2
        iso_source_url = "https://www.iso.org/obp/ui/#iso:code:3166:" + alpha2

        # Format the source field with OBP prefix and period
        source_field = f"Online Browsing Platform (OBP) - {iso_source_url}."

        if verbose:
            print(f"[ISO] Navigating to: {iso_nav_url}")

        # Navigate to the page (English locale)
        driver_instance.get(iso_nav_url)

        # Wait for complete page load
        if verbose:
            print("[ISO] Waiting for page to load...")
        WebDriverWait(driver_instance, 45).until(lambda d: d.execute_script("return document.readyState") == "complete")
        time.sleep(4)

        # Wait for the "Change history of country code" h3 to appear in the DOM.
        # This is the reliable signal that the Angular SPA has rendered the section;
        # polling page_source.lower() is insufficient because the tab label alone can
        # match before the table content is actually loaded.
        if verbose:
            print("[ISO] Waiting for change history h3 element to appear...")
        try:
            WebDriverWait(driver_instance, 45).until(
                EC.presence_of_element_located((By.XPATH,
                    "//h3[contains(text(), 'Change history of country code')] | "
                    "//h3[contains(text(), 'Historique des modifications des codes de pays')]"
                ))
            )
            if verbose:
                print("[ISO] Change history h3 element detected.")
        except TimeoutException:
            if verbose:
                print(f"[ISO] Warning: change history h3 not found within 45s for {alpha2}. Attempting to parse anyway.")
        if "just a moment" in driver_instance.title.lower():
            raise ISOWebsiteBlockedError(f"ISO website returned a bot check for {alpha2}")

        # Parse page content with BeautifulSoup
        if verbose:
            print("[ISO] Parsing page HTML...")
        page_html = driver_instance.page_source
        soup = BeautifulSoup(page_html, 'html.parser')

        # Scroll and re-parse to ensure all content is loaded
        for i in range(3):
            driver_instance.execute_script(f'window.scrollTo(0, {random.choice([200, 300, 400, 500, 600, 700])})')
            time.sleep(1)

        page_html = driver_instance.page_source
        soup = BeautifulSoup(page_html, 'html.parser')
        
        # Find the "Change history of country code" table
        if verbose:
            print("[ISO] Searching for change history table...")

        change_history = parse_obp_change_history(soup)
        if change_history is None:
            if verbose:
                print(f"[ISO] No change history table found for {alpha2}")
            # Return empty DataFrame for consistency
            return pd.DataFrame(columns=['Change', 'Description of Change', 'Date Issued', 'Source']), {}

        for date_issued, change_text in change_history:
            change_text = change_text.replace('"', "'")
            # Ensure Change text ends with a period if it doesn't already
            if not change_text.endswith('.'):
                change_text = change_text + "."
            changes_data.append({"Change": change_text, "Description of Change": "", "Date Issued": date_issued, "Source": source_field})
        
        if verbose:
            print(f"[ISO] Successfully extracted {len(changes_data)} entries for {alpha2}")
        
        # Convert list of dicts to DataFrame
        if changes_data:
            iso3166_df_selenium = pd.DataFrame(changes_data)
            # Reorder columns to match expected format
            iso3166_df_selenium = iso3166_df_selenium[['Change', 'Description of Change', 'Date Issued', 'Source']]
        else:
            iso3166_df_selenium = pd.DataFrame(columns=['Change', 'Description of Change', 'Date Issued', 'Source'])
        
        # Extract remarks data if available
        if verbose:
            print("[ISO] Searching for remarks section...")
        
        remarks_data = {}
        try:
            # Find the country summary table which contains remarks
            country_summary_table = soup.find(class_='core-view-summary')
            
            if country_summary_table:
                if verbose:
                    print("[ISO] Found country summary table with remarks")
                # Parse remarks from the summary table
                iso3166_df_selenium, remarks_data = parse_remarks_table(iso3166_df_selenium, country_summary_table)
                if verbose and remarks_data:
                    print(f"[ISO] Successfully extracted remarks data with {sum(1 for v in remarks_data.values() if v)} parts")
            else:
                if verbose:
                    print("[ISO] No country summary table found for remarks")
                remarks_data = {}
        except Exception as e:
            if verbose:
                print(f"[ISO] Could not extract remarks data: {e}")
            remarks_data = {}
        
        # Return DataFrame and remarks dict
        return iso3166_df_selenium, remarks_data
    
    except Exception as e:
        if verbose:
            print(f"[ISO] Error occurred: {type(e).__name__}: {e}")
        raise
    
    finally:
        # Close the browser only if we created it locally
        if driver_created_locally and driver_instance:
            if verbose:
                print("[ISO] Closing locally-created webdriver...")
            try:
                driver_instance.quit()
            except Exception as e:
                if verbose:
                    print(f"[ISO] Error closing driver: {e}")