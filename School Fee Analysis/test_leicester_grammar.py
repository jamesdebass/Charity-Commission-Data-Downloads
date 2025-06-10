# test_leicester_grammar.py
# Test script to demonstrate the improved domain matching for Leicester Grammar School

import configparser
from googleapiclient.discovery import build
from search_fees import select_domain_match

class MockSearchResult:
    """Mock class to simulate search result items for testing domain matching"""
    def __init__(self, link, display_link, title="Test Title", snippet="Test Snippet"):
        self.data = {
            'link': link,
            'displayLink': display_link,
            'title': title,
            'snippet': snippet
        }
    
    def get(self, key, default=""):
        return self.data.get(key, default)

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

def test_leicester_grammar_case():
    """Test the Leicester Grammar School case with the improved domain matching."""
    print("\n" + "=" * 80)
    print("TESTING LEICESTER GRAMMAR SCHOOL CASE")
    print("=" * 80)
    
    # Test case
    school_name = "Leicester Grammar School"
    school_domain = "leicestergrammar.org.uk"
    actual_domain = "lgs-senior.org.uk"
    
    print(f"\nSchool Name: {school_name}")
    print(f"School Domain in Database: {school_domain}")
    print(f"Actual Website Domain: {actual_domain}")
    
    # Create a mock search result for the Leicester Grammar School case
    mock_item = MockSearchResult(
        link=f"https://{actual_domain}/fees",
        display_link=actual_domain,
        title="Fees - Leicester Grammar School",
        snippet="Information about our fees and charges for Leicester Grammar School."
    )
    
    # Test with original domain matching logic (should fail)
    print("\n1. TESTING WITH DOMAIN MATCHING ONLY")
    # Set school_name to None to simulate the old behavior
    result_domain_only = select_domain_match([mock_item], school_domain, is_unrestricted_search=True, school_name=None)
    
    if result_domain_only:
        print(f"✅ MATCH FOUND: {result_domain_only}")
    else:
        print("❌ NO MATCH FOUND - This is expected with domain matching only")
    
    # Test with improved matching logic (should succeed)
    print("\n2. TESTING WITH IMPROVED MATCHING LOGIC")
    result_improved = select_domain_match([mock_item], school_domain, is_unrestricted_search=True, school_name=school_name)
    
    if result_improved:
        print(f"✅ MATCH FOUND: {result_improved}")
        print("The improved matching logic successfully found the fees page!")
    else:
        print("❌ NO MATCH FOUND - This is unexpected with the improved matching logic")

def main():
    """Run the test."""
    print("\nTESTING IMPROVED DOMAIN MATCHING")
    print("=" * 80)
    
    # Test the Leicester Grammar School case
    test_leicester_grammar_case()
    
    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()