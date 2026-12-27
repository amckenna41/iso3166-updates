import re
import os 
import json
import unicodedata
from itertools import product
from difflib import SequenceMatcher
from datetime import datetime
from pycountry import countries
from bs4 import BeautifulSoup, Tag
import pandas as pd
import xml.etree.ElementTree as ET
from xml.dom import minidom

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
    :pycountry.db.Data: str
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

    #raise error if more than 1 country code input
    if ("," in alpha_code):
        raise ValueError(f"Only one country code should be input into the function: {alpha_code}.")
    
    #uppercase alpha code, initial_alpha_code var maintains the original alpha code pre-uppercasing
    alpha_code = alpha_code.upper()
    initial_alpha_code = alpha_code

    #use iso3166 package to find corresponding alpha-2 code from its numeric code, return error if numeric code not found
    if (alpha_code.isdigit()):
        if not (alpha_code in sorted([country.numeric for country in list(countries)])):
            raise ValueError(f"Invalid ISO 3166-1 alpha numeric country code input: {initial_alpha_code}.")
        return countries.get(numeric=alpha_code).alpha_2
    
    #return input alpha code if its valid, return error if alpha-2 code not found
    if len(alpha_code) == 2:
        if not (alpha_code in sorted([country.alpha_2 for country in list(countries)])):
            raise ValueError(f"Invalid ISO 3166-1 alpha-2 country code input: {initial_alpha_code}.")
        return countries.get(alpha_2=alpha_code).alpha_2

    #use iso3166 package to find corresponding alpha-2 code from its alpha-3 code, return error if code not found
    if len(alpha_code) == 3:
        if not (alpha_code in [country.alpha_3 for country in list(countries)]):
            raise ValueError(f"Invalid ISO 3166-1 alpha-3 country code: {initial_alpha_code}.")
        return countries.get(alpha_3=alpha_code).alpha_2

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
        sorted_alpha_codes = sorted([country.alpha_2 for country in list(countries)])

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
        alpha_codes_list = sorted([country.alpha_2 for country in list(countries)])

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

def validate_updates(iso3166_updates: dict, previous_updates: dict) -> list:
    """
    Check an export for errors that would otherwise go unnoticed: updates of the previous
    export that are missing, & subdivisions listed as both deleted and added by one update.

    Parameters
    ==========
    :iso3166_updates: dict
        exported updates.
    :previous_updates: dict
        updates of the previous export, countries not in the new one are skipped.

    Returns
    =======
    :warnings: list
        description of each problem found.
    """
    warnings = []
    for country_code, updates in iso3166_updates.items():
        dates = {date for update in updates for date in re.findall(r"\d{4}-\d{2}-\d{2}", update["Date Issued"])}
        for update in previous_updates.get(country_code, []):
            if update["Date Issued"][:10] not in dates:
                warnings.append(f"{country_code} {update['Date Issued']}: update in the previous export is missing")
        for update in updates:
            #codes listed after each heading, without a name as a code can be reused by a new subdivision (RU-PER) e.g "Subdivisions deleted: MA-MDF. MA-MMD. Subdivisions added: MA-BRR."
            listed = {"deleted": set(), "added": set()}
            for heading, action, text in re.findall(r"(Subdivisions? (deleted|added)):(.*?)(?=[A-Z][a-z]+ [^.:]*:|$)", update["Change"]):
                listed[action] |= set(re.findall(rf"(?:^|\. ?|, ?)\s*({country_code}-[A-Z0-9]+)(?=[.,])", text))
            for code in sorted(listed["deleted"] & listed["added"]):
                warnings.append(f"{country_code} {update['Date Issued']}: {code} is listed as both deleted and added")
    return warnings

def merge_update_files(update_folder_path: str="") -> None:
    """
    Merge individually exported update files, generated when the save_each_iteration parameter has 
    been set, into one single file. The individual files should be within one exported folder and
    each file will be individually iterated over, merging them all into one master updates file.

    Parameters
    ==========
    :update_folder_path: str (default="")
        filepath to folder where individual files are exported.

    Returns
    =======
    None

    Raises
    ======
    OSError:
        Folder of individually exported updates files can't be found.
    """
    #exported filename
    merged_iso3166_updates_filepath = "merged_iso3166_updates.json"

    #raise error if folder not found
    if not (os.path.isdir(update_folder_path)):
        raise OSError(f"Export directory not found: {update_folder_path}.")

    #merged updates data
    merged_data = []

    #iterate over exported updates file in the directory
    for filename in os.listdir(update_folder_path):
        if filename.startswith("iso3166_updates_") and filename.endswith(".json"):
            file_path = os.path.join(update_folder_path, filename)
            with open(file_path, "r", encoding="utf-8") as f:
                try:
                    data = json.load(f)
                    merged_data.append(data)
                except json.JSONDecodeError:
                    print(f"Warning: Could not decode updates JSON: {filename}")

    #write merged data to output file
    with open(os.path.join(update_folder_path, merged_iso3166_updates_filepath), "w", encoding="utf-8") as f:
        json.dump(merged_data, f, indent=4)

    print(f"Merged {len(merged_data)} JSON files into {merged_iso3166_updates_filepath}.")

def export_to_csv_xml(input_json_path: str="", export_filename: str="") -> None:
    """
    Export the input JSON object to CSV and XML. By default, in the export pipeline, only 
    the JSON is exported. This function allows the JSON to be exported to CSV and XML after
    the processing.

    Parameters
    ==========
    :input_json_path: str (default="")
        filepath to exported JSON.
    :export_filename: str (default="")
        export filename for csv and xml files. If no value input it
        will be the same as the input JSON file.

    Returns
    =======
    None

    Raises
    ======
    OSError:
        Filepath to JSON is invalid.
    ValueError:
        Error parsing JSON.
    """
    #raise error if invalid JSON object path
    if not os.path.isfile(input_json_path):
        raise OSError(f"Invalid filepath to JSON object: {input_json_path}.")

    #open JSON object, raise error if issue parsing
    try:
        with open(input_json_path, "r", encoding="utf-8") as f:
            iso3166_updates_data = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}.") from e

    #check to see if dictionary only contains empty country updates data, if so csv export is skipped
    all_empty = all(isinstance(value, list) and not value for value in iso3166_updates_data.values())

    #if exporting to CSV need to add country code column to identify each row's updates
    if not (all_empty):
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

        #if non-empty dataframe, add columns and data
        if not (csv_iso3166_df.empty):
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
    # if not (all_empty):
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

    #get export filename, use basename of JSON filepath by default
    if (export_filename == ""):
        export_filename = os.path.basename(os.path.splitext(input_json_path)[0])

    #export updates to a CSV and xml
    if not (all_empty):
        csv_iso3166_df.to_csv(export_filename + ".csv", index=False)
        print(f"\nAll ISO 3166 updates exported to CSV: {export_filename}.csv.")

    #convert ElementTree to a pretty-printed XML string
    long_xml_string = ET.tostring(xml_root, 'utf-8')
    parsed_xml_elem = minidom.parseString(long_xml_string)
    pretty_xml_as_string = parsed_xml_elem.toprettyxml(indent="  ")

    #write to file
    with open(export_filename + ".xml", "w", encoding="utf-8") as f:
        f.write(pretty_xml_as_string)

    print(f"\nAll ISO 3166 updates exported to XML: {export_filename}.xml.\n")