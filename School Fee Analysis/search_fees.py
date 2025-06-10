# search_fees.py

import configparser
import sys
import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def load_config(path='config.ini'):
    config = configparser.ConfigParser()
    config.read(path)
    try:
        creds = config['google_api']
        return creds['api_key'], creds['cx_id']
    except KeyError as e:
        sys.exit(f"❌ Missing configuration: {e}")

def verify_credentials(api_key, cx_id):
    """Make a lightweight test call to confirm API credentials work."""
    service = build('customsearch', 'v1', developerKey=api_key)
    try:
        # Perform a trivial query that should always succeed
        res = service.cse().list(q='test', cx=cx_id, num=1).execute()
        if res.get('items') is not None:
            print("✅ Credentials OK")
        else:
            sys.exit("❌ Credentials appear valid but returned no items.")
    except HttpError as err:
        sys.exit(f"❌ Credential check failed: {err}")

def fetch_search_results(service, cx_id, school_name, domain=None, restrict=False, query_suffix="fees"):
    """
    Fetch raw search results; optionally restrict to a domain.
    Returns the list of result items.
    Only fetches the top result for improved performance.
    """
    params = {
        'q': f"{school_name} {query_suffix}",
        'cx': cx_id,
        'num': 1  # Always fetch only the top result
    }
    if restrict and domain:
        params['siteSearch'] = domain
        params['siteSearchFilter'] = 'i'

    res = service.cse().list(**params).execute()
    return res.get('items', [])


def extract_domain_parts(domain):
    """
    Extracts base domain and TLD from a domain string.
    Handles complex domains like 'st-margaret.aberdeen.sch.uk' properly.
    Also normalizes domains by removing hyphens for comparison.
    """
    domain = domain.lower().replace('www.', '')
    parts = domain.split('.')
    
    # Handle special cases for UK domains
    if len(parts) > 1:
        # Handle multi-part UK domains (example.co.uk, school.sch.uk, etc.)
        if parts[-1] == 'uk' and parts[-2] in ['co', 'org', 'sch', 'ac', 'gov']:
            # For domains like st-margaret.aberdeen.sch.uk, base = st-margaret.aberdeen, tld = sch.uk
            return '.'.join(parts[:-2]), '.'.join(parts[-2:])
        # Handle domains with subdomains (like sub.example.com)
        elif len(parts) > 2:
            # Return the main part as base domain (excluding subdomains and TLD)
            # For example, for "sub.example.com", return "example" as base
            return parts[-2], parts[-1]
        else:
            # Simple domain like example.com
            return parts[0], parts[1]
    
    # Return full domain and empty TLD if no dot
    return domain, ''

def select_domain_match(items, school_domain, is_unrestricted_search=False, school_name=None):
    """
    Check if the top search result matches the school_domain based on search type.
    For unrestricted searches, uses flexible matching to find related domains:
    - Checks if domains are identical
    - Checks if one domain is a substring of the other
    - Checks if they share a significant base domain part
    - Handles subdomains (e.g., fees.school.com matches school.com)
    - Normalizes domains by removing hyphens for comparison
    For restricted searches, checks for exact match (case-insensitive).
    Also checks if the link contains keywords related to fees or admissions.
    
    If school_name is provided, also checks if the school name appears in the title,
    even if the domain doesn't match.
    
    Optimized to only process the top search result.
    """
    allowed_tlds = ['co.uk', 'org', 'org.uk', 'sch', 'sch.uk', 'uk', 'com', 'net', 'edu']

    # If no items were returned, return None
    if not items:
        return None

    # Clean up school domain for comparison
    school_domain_clean = school_domain.lower().replace('www.', '')
    school_base_domain, school_tld = extract_domain_parts(school_domain)
    
    # Normalize by removing hyphens for additional comparison
    school_domain_normalized = school_domain_clean.replace('-', '')
    school_base_normalized = school_base_domain.replace('-', '')

    # Process only the top result
    item = items[0]
    link = item.get('link', '')
    display_link = item.get('displayLink', '').lower()
    title = item.get('title', 'No title')

    print(f"Debug: Checking item - displayLink: {display_link}, link: {link}")
    print(f"Debug: Title: {title}")

    domain_match = False
    if is_unrestricted_search:
        # Clean up display link for comparison
        display_link_clean = display_link.replace('www.', '')
        display_base_domain, display_tld = extract_domain_parts(display_link)
        
        # Normalize by removing hyphens for additional comparison
        display_link_normalized = display_link_clean.replace('-', '')
        display_base_normalized = display_base_domain.replace('-', '')
        
        # Check for subdomain relationship
        is_subdomain = False
        if '.' in display_link_clean and '.' in school_domain_clean:
            # Check if school domain is a parent domain of display link
            if display_link_clean.endswith(f".{school_domain_clean}"):
                is_subdomain = True
            # Check if display link is a parent domain of school domain
            elif school_domain_clean.endswith(f".{display_link_clean}"):
                is_subdomain = True
        
        # More flexible domain matching for unrestricted searches
        if any([
            # Exact domain match
            school_domain_clean == display_link_clean,
            # School domain is part of display domain (e.g., "st-margaret.uk" in "st-margaret.aberdeen.sch.uk")
            school_domain_clean in display_link_clean,
            # Base domain is the same (without TLD)
            school_base_domain == display_base_domain,
            # School base domain is part of display domain or vice versa
            # (handles cases like "st-margaret" and "st-margaret.aberdeen")
            (len(school_base_domain) > 3 and school_base_domain in display_base_domain) or
            (len(display_base_domain) > 3 and display_base_domain in school_base_domain),
            # Normalized domain comparison (without hyphens)
            school_domain_normalized == display_link_normalized,
            school_base_normalized == display_base_normalized,
            # Subdomain relationship
            is_subdomain
        ]) and (display_tld in allowed_tlds or not display_tld):
            domain_match = True
            print(f"Debug: Domain match found between '{school_domain_clean}' and '{display_link_clean}'")
    else:
        # Enhanced restricted search logic
        school_domain_lower = school_domain.lower()
        display_link_clean = display_link.replace('www.', '')
        
        # Check for exact match or subdomain match
        if (display_link == school_domain_lower or
            display_link == f"www.{school_domain_lower}" or
            display_link.endswith(f".{school_domain_lower}")):
            domain_match = True

    # Get the title and snippet of the page
    title = item.get('title', '').lower()
    snippet = item.get('snippet', '').lower()
    
    # Enhanced keyword matching - check URL, title, and snippet for keywords
    # Include more variations of relevant terms
    keywords = [
        'fee', 'fees', 'charge', 'charges',
        'admission', 'admissions', 'enroll', 'enrolment', 'enrollment',
        'arrangement', 'arrangements', 'tuition', 'cost', 'costs',
        'bursary', 'bursaries', 'scholarship', 'scholarships',
        'funding', 'financial', 'payment', 'payments'
    ]
    
    # Convert text to lowercase for case-insensitive matching
    link_lower = link.lower()
    title_lower = title.lower()
    snippet_lower = snippet.lower()
    
    # Check for standard keywords in URL, title and snippet
    url_match = any(keyword in link_lower for keyword in keywords)
    title_match = any(keyword in title_lower for keyword in keywords)
    snippet_match = any(keyword in snippet_lower for keyword in keywords)
    
    # Check for hyphenated or underscore forms in URL
    url_special_match = False
    for keyword in keywords:
        if (f"{keyword}-" in link_lower or
            f"-{keyword}" in link_lower or
            f"-{keyword}-" in link_lower or
            f"{keyword}_" in link_lower or
            f"_{keyword}" in link_lower or
            f"_{keyword}_" in link_lower):
            url_special_match = True
            break
    
    # Check for hyphenated forms in title
    title_special_match = False
    for keyword in keywords:
        if (f"{keyword}-" in title_lower or
            f"-{keyword}" in title_lower or
            f"-{keyword}-" in title_lower):
            title_special_match = True
            break
    
    # Combined keyword match from URL, title and snippet
    keyword_match = (url_match or url_special_match or
                      title_match or title_special_match or
                      snippet_match)
    
    # Check if school name appears in title (if provided)
    school_name_match = False
    if school_name and title_lower:
        # Normalize school name for comparison
        normalized_school_name = school_name.lower().replace('-', ' ').replace('_', ' ')
        normalized_title = title_lower.replace('-', ' ').replace('_', ' ')
        
        # Check if school name appears in title
        if normalized_school_name in normalized_title:
            school_name_match = True
            print(f"Debug: School name match found: '{normalized_school_name}' in '{normalized_title}'")
    
    print(f"Debug: Domain match: {domain_match}, Keyword match: {keyword_match}, School name match: {school_name_match}")
    print(f"Debug: URL match: {url_match or url_special_match}, Title match: {title_match or title_special_match}, Snippet match: {snippet_match}")
    
    # Return link if domain matches AND keywords match
    # OR if school name appears in title AND keywords match
    if (domain_match and keyword_match) or (school_name_match and keyword_match):
        return link
    return None


def print_detailed_results(items):
    """Print detailed information about search results"""
    print("\nDetailed Search Results:")
    if not items:
        print("No search results found.")
        return
        
    # Only print the top result
    item = items[0]
    print("\nTop Result:")
    print(f"Title: {item.get('title', 'No title')}")
    print(f"Link: {item.get('link', 'No link')}")
    print(f"DisplayLink: {item.get('displayLink', 'No display link')}")
    print(f"Snippet: {item.get('snippet', 'No snippet')}")
    if 'pagemap' in item and 'metatags' in item['pagemap'] and len(item['pagemap']['metatags']) > 0:
        print(f"Meta Description: {item['pagemap']['metatags'][0].get('og:description', 'No meta description')}")

def main():
    api_key, cx_id = load_config()
    verify_credentials(api_key, cx_id)

    service = build('customsearch', 'v1', developerKey=api_key)

    school_name   = 'Carleton House Preparatory School'
    school_domain = 'carletonhouse.co.uk'

    # Try different search queries
    search_queries = [
        "fees",
        "admission arrangements",
        "admission-arrangements",
        "school fees charges"
    ]
    
    print("Trying different search queries...")
    
    for query in search_queries:
        print(f"\n🔍 Searching for: '{school_name} {query}'")
        
        # 1) Restricted search with this query
        items = fetch_search_results(service, cx_id, school_name, domain=school_domain, restrict=True, query_suffix=query)
        print_detailed_results(items)
        url = select_domain_match(items, school_domain, school_name=school_name)

        if url:
            print(f"✅ Fees page found with query '{query}': {url}")
            return

    # 2) Fallback: Unrestricted search with "fees"
    print("\n🔎 All restricted searches failed. Performing unrestricted search...")
    items = fetch_search_results(service, cx_id, school_name, query_suffix="fees") # Only fetch top result
    print_detailed_results(items)

    if items:
        print("✅ Unrestricted search found results.")
        # Store the searched domain in a pandas DataFrame
        results_df = pd.DataFrame({'domain': [school_domain]})
        print("\nSearched Domain DataFrame:")
        print(results_df)

        print("\nUnrestricted Search Results:")
        # Apply domain and keyword matching to unrestricted results
        url = select_domain_match(items, school_domain, is_unrestricted_search=True, school_name=school_name)

        if url:
            print(f"✅ Fees page found in unrestricted search: {url}")
        else:
            print("❌ No relevant fees page found in unrestricted search results.")
    else:
        print("❌ Unrestricted search found no results.")


if __name__ == '__main__':
    main()
