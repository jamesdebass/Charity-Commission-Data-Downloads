# demonstrate_improvements.py
# Script to demonstrate the search improvements with real-world examples

import configparser
from googleapiclient.discovery import build
from search_fees import select_domain_match
from batch_search import fetch_search_results
import pandas as pd

def load_config(path='config.ini'):
    """Load Google API credentials from config file."""
    config = configparser.ConfigParser()
    config.read(path)
    try:
        creds = config['google_api']
        return creds['api_key'], creds['cx_id']
    except KeyError as e:
        print(f"❌ Missing configuration: {e}")
        return None, None

def print_result_details(item, index):
    """Print detailed information about a search result."""
    print(f"\nResult {index}:")
    print(f"Title: {item.get('title', 'No title')}")
    print(f"Link: {item.get('link', 'No link')}")
    print(f"DisplayLink: {item.get('displayLink', 'No display link')}")
    print(f"Snippet: {item.get('snippet', 'No snippet')}")

def demonstrate_st_margarets_case():
    """Demonstrate the St Margaret's School case."""
    print("\n" + "=" * 80)
    print("DEMONSTRATING ST MARGARET'S SCHOOL CASE")
    print("=" * 80)
    
    # Load API credentials
    api_key, cx_id = load_config()
    if not api_key or not cx_id:
        print("❌ Failed to load API credentials")
        return
    
    # Initialize the search service
    service = build('customsearch', 'v1', developerKey=api_key)
    
    # Test case
    school_name = "St Margaret's School Aberdeen"
    school_domain = "st-margaret.uk"
    actual_domain = "st-margaret.aberdeen.sch.uk"
    
    print(f"\nSchool Name: {school_name}")
    print(f"School Domain in Database: {school_domain}")
    print(f"Actual Website Domain: {actual_domain}")
    
    # 1. Try restricted search first
    print("\n1. RESTRICTED SEARCH")
    print(f"Searching for: '{school_name} fees' restricted to domain '{school_domain}'")
    
    restricted_items = fetch_search_results(
        service,
        cx_id,
        school_name,
        domain=school_domain,
        restrict=True
    )
    
    if restricted_items:
        print(f"✅ Found {len(restricted_items)} results in restricted search")
        for i, item in enumerate(restricted_items):
            print_result_details(item, i+1)
        
        # Try to find a match
        restricted_url = select_domain_match(restricted_items, school_domain, school_name=school_name)
        if restricted_url:
            print(f"\n✅ Found matching fees page in restricted search: {restricted_url}")
        else:
            print("\n❌ No matching fees page found in restricted search")
    else:
        print("❌ No results found in restricted search")
    
    # 2. Try unrestricted search
    print("\n2. UNRESTRICTED SEARCH")
    print(f"Searching for: '{school_name} fees' without domain restriction")
    
    unrestricted_items = fetch_search_results(
        service,
        cx_id,
        school_name,
        restrict=False
    )
    
    if unrestricted_items:
        print(f"✅ Found {len(unrestricted_items)} results in unrestricted search")
        for i, item in enumerate(unrestricted_items[:5]):  # Show first 5 results
            print_result_details(item, i+1)
        
        # Try to find a match with the original domain
        print("\nTrying to match with school_domain = 'st-margaret.uk':")
        unrestricted_url = select_domain_match(unrestricted_items, school_domain, is_unrestricted_search=True, school_name=school_name)
        if unrestricted_url:
            print(f"✅ Found matching fees page in unrestricted search: {unrestricted_url}")
        else:
            print("❌ No matching fees page found in unrestricted search")
    else:
        print("❌ No results found in unrestricted search")

def demonstrate_domain_variations():
    """Demonstrate matching with domain variations."""
    print("\n" + "=" * 80)
    print("DEMONSTRATING DOMAIN VARIATIONS")
    print("=" * 80)
    
    # Test cases
    test_cases = [
        {
            "school_name": "St Peter's School",
            "school_domain": "st-peters.co.uk",
            "display_link": "stpeters.sch.uk",
            "description": "Domain with different format (hyphens vs no hyphens, different TLD)"
        },
        {
            "school_name": "Example School",
            "school_domain": "school.com",
            "display_link": "fees.school.com",
            "description": "Subdomain variation"
        },
        {
            "school_name": "St Mary's School",
            "school_domain": "stmarys",
            "display_link": "stmarys-school.co.uk",
            "description": "Base domain match"
        }
    ]
    
    for case in test_cases:
        print(f"\nTest Case: {case['description']}")
        print(f"School Domain: {case['school_domain']}")
        print(f"Website Domain: {case['display_link']}")
        
        # Create a mock search result
        mock_item = {
            'link': f"https://{case['display_link']}/fees",
            'displayLink': case['display_link'],
            'title': f"{case['school_name']} Fees",
            'snippet': "Information about our fees and charges."
        }
        
        # Try to match
        result = select_domain_match([mock_item], case['school_domain'], is_unrestricted_search=True, school_name=case['school_name'])
        
        if result:
            print(f"✅ MATCH FOUND: {result}")
        else:
            print("❌ NO MATCH FOUND")

def main():
    """Run the demonstrations."""
    print("\nDEMONSTRATING SEARCH IMPROVEMENTS")
    print("=" * 80)
    
    # Demonstrate the St Margaret's School case
    demonstrate_st_margarets_case()
    
    # Demonstrate domain variations
    demonstrate_domain_variations()
    
    print("\n" + "=" * 80)
    print("DEMONSTRATION COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()