# test_search_exclusions.py
# Test script for verifying search query exclusions

import configparser
from googleapiclient.discovery import build
from batch_search import fetch_search_results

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

def test_search_exclusions():
    """Test that search query exclusions are working properly"""
    # Load API credentials
    api_key, cx_id = load_config()
    if not api_key or not cx_id:
        print("❌ Failed to load API credentials")
        return
    
    # Initialize the search service
    service = build('customsearch', 'v1', developerKey=api_key)
    
    # Test schools
    test_schools = [
        "St Margaret's School Aberdeen",
        "Carleton House Preparatory School",
        "Example School"  # Generic name to test broader results
    ]
    
    # Excluded domains that should not appear in results
    excluded_domains = [
        "twitter.com", "facebook.com", "instagram.com",
        "bbc.co.uk", "bbc.com", "wikipedia.org", 
        "linkedin.com", "youtube.com"
    ]
    
    # Excluded URL patterns
    excluded_patterns = [
        "news/", "article/", "blog/"
    ]
    
    print("\n=== Testing Search Query Exclusions ===")
    
    for school_name in test_schools:
        print(f"\nTesting exclusions for: {school_name}")
        
        # Perform an unrestricted search
        items = fetch_search_results(
            service,
            cx_id,
            school_name,
            restrict=False
        )
        
        if not items:
            print(f"❌ No search results found for {school_name}")
            continue
        
        print(f"✅ Found {len(items)} search results")
        
        # Check for excluded domains
        excluded_found = False
        for item in items:
            display_link = item.get('displayLink', '').lower()
            link = item.get('link', '').lower()
            
            # Check for excluded domains
            for excluded in excluded_domains:
                if excluded in display_link:
                    print(f"❌ Found excluded domain {excluded} in result: {display_link}")
                    excluded_found = True
            
            # Check for excluded URL patterns
            for pattern in excluded_patterns:
                if pattern in link:
                    print(f"❌ Found excluded pattern '{pattern}' in URL: {link}")
                    excluded_found = True
        
        if not excluded_found:
            print(f"✅ No excluded domains or patterns found in results for {school_name}")
        
        # Print the domains that were found (for verification)
        print("\nDomains found in results:")
        for item in items:
            display_link = item.get('displayLink', '')
            print(f"- {display_link}")

def main():
    """Run the tests"""
    print("=== Search Exclusions Test Suite ===")
    test_search_exclusions()
    print("\nTests completed!")

if __name__ == '__main__':
    main()