# test_search_improvements.py
# Test script for verifying search filtering improvements

import unittest
from search_fees import extract_domain_parts, select_domain_match
from batch_search import fetch_search_results
import configparser
from googleapiclient.discovery import build
import pandas as pd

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

class TestSearchImprovements(unittest.TestCase):
    
    def setUp(self):
        """Set up test environment"""
        # Load API credentials
        config = configparser.ConfigParser()
        config.read('config.ini')
        self.api_key = config['google_api']['api_key']
        self.cx_id = config['google_api']['cx_id']
        
        # Initialize the search service
        self.service = build('customsearch', 'v1', developerKey=self.api_key)
        
        # Test cases for domain matching
        self.domain_test_cases = [
            # Format: (school_domain, display_link, should_match)
            
            # Exact matches
            ("st-margaret.uk", "st-margaret.uk", True),
            ("example-school.com", "example-school.com", True),
            
            # UK domain variations
            ("st-margaret.uk", "st-margaret.aberdeen.sch.uk", True),
            ("st-margaret", "st-margaret.aberdeen.sch.uk", True),
            ("st-margaret-school.co.uk", "st-margaret-school.org.uk", True),
            
            # Subdomain variations
            ("school.com", "fees.school.com", True),
            ("school.com", "admissions.school.com", True),
            
            # Base domain matches
            ("stmarys", "stmarys-school.co.uk", True),
            ("stmarys-school", "stmarys.sch.uk", True),
            
            # Non-matches
            ("st-margaret.uk", "different-school.uk", False),
            ("example-school.com", "another-example.com", False),
            ("stmarys.co.uk", "stmarks.co.uk", False),
            
            # Edge cases
            ("st-peters", "st-peters-junior.co.uk", True),
            ("st-peters.co.uk", "stpeters.sch.uk", True)
        ]
        
        # Test cases for keyword matching
        self.keyword_test_cases = [
            # Format: (link, title, snippet, should_match)
            
            # Standard keywords
            ("https://school.com/fees", "School Fees", "Information about our fees", True),
            ("https://school.com/admissions", "Admissions", "Admission process", True),
            ("https://school.com/financial", "Financial Information", "Financial arrangements", True),
            
            # Hyphenated forms
            ("https://school.com/termly-fees", "Termly Fees", "Our fee structure", True),
            ("https://school.com/fee-arrangements", "Fee Arrangements", "Payment details", True),
            
            # Underscore forms
            ("https://school.com/fee_information", "Fees", "Fee information", True),
            ("https://school.com/admission_process", "Admissions", "Our process", True),
            
            # Non-matches
            ("https://school.com/about", "About Us", "School information", False),
            ("https://school.com/contact", "Contact Us", "Get in touch", False),
            
            # Edge cases
            ("https://school.com/parent-information", "Parent Information including Fees", "Details for parents", True),
            ("https://school.com/prospectus", "School Prospectus", "Including fee information", True)
        ]
    
    def test_extract_domain_parts(self):
        """Test the extract_domain_parts function"""
        test_cases = [
            # (domain, expected_base, expected_tld)
            ("example.com", "example", "com"),
            ("school.co.uk", "school", "co.uk"),
            ("st-margaret.aberdeen.sch.uk", "st-margaret.aberdeen", "sch.uk"),
            ("fees.school.org", "school", "org"),
            ("www.example.com", "example", "com")
        ]
        
        for domain, expected_base, expected_tld in test_cases:
            base, tld = extract_domain_parts(domain)
            self.assertEqual(base, expected_base, f"Failed for domain {domain}")
            self.assertEqual(tld, expected_tld, f"Failed for domain {domain}")
    
    def test_domain_matching(self):
        """Test the domain matching logic"""
        for school_domain, display_link, should_match in self.domain_test_cases:
            # Create a mock search result with keywords to ensure keyword matching passes
            mock_item = MockSearchResult(
                link=f"https://{display_link}/fees",
                display_link=display_link,
                title="School Fees",
                snippet="Information about our fees"
            )
            
            # Use a mock school name based on the display_link
            mock_school_name = f"Test School {display_link}"
            result = select_domain_match([mock_item], school_domain, is_unrestricted_search=True, school_name=mock_school_name)
            
            if should_match:
                self.assertIsNotNone(result, f"Domain match failed: {school_domain} should match {display_link}")
            else:
                self.assertIsNone(result, f"Domain match incorrectly succeeded: {school_domain} should not match {display_link}")
    
    def test_keyword_matching(self):
        """Test the keyword matching logic"""
        for link, title, snippet, should_match in self.keyword_test_cases:
            # Use a consistent domain to ensure domain matching passes
            mock_item = MockSearchResult(
                link=link,
                display_link="example.com",
                title=title,
                snippet=snippet
            )
            
            # Use the title as the mock school name
            mock_school_name = title
            result = select_domain_match([mock_item], "example.com", is_unrestricted_search=True, school_name=mock_school_name)
            
            if should_match:
                self.assertIsNotNone(result, f"Keyword match failed for: {link}, {title}, {snippet}")
            else:
                self.assertIsNone(result, f"Keyword match incorrectly succeeded for: {link}, {title}, {snippet}")
    
    def test_search_query_exclusions(self):
        """Test that search query exclusions are working properly"""
        # This is a more complex test that requires actual API calls
        # We'll check that the results don't include excluded domains
        
        print("\nTesting search query exclusions...")
        
        # Test school
        school_name = "St Margaret's School Aberdeen"
        
        # Perform an unrestricted search
        items = fetch_search_results(
            self.service,
            self.cx_id,
            school_name,
            restrict=False
        )
        
        # Check that none of the results are from excluded domains
        excluded_domains = [
            "twitter.com", "facebook.com", "instagram.com",
            "bbc.co.uk", "bbc.com", "wikipedia.org", 
            "linkedin.com", "youtube.com"
        ]
        
        for item in items:
            display_link = item.get('displayLink', '').lower()
            for excluded in excluded_domains:
                self.assertNotIn(
                    excluded, 
                    display_link, 
                    f"Found excluded domain {excluded} in result: {display_link}"
                )
            
            # Also check that it doesn't contain 'news' in the URL
            link = item.get('link', '').lower()
            self.assertNotIn("news/", link, f"Found 'news/' in URL: {link}")
            self.assertNotIn("article/", link, f"Found 'article/' in URL: {link}")
            self.assertNotIn("blog/", link, f"Found 'blog/' in URL: {link}")
    
    def test_real_world_examples(self):
        """Test with real-world examples"""
        print("\nTesting with real-world examples...")
        
        # The St Margaret's School case
        school_name = "St Margaret's School Aberdeen"
        school_domain = "st-margaret.uk"
        
        # Try both restricted and unrestricted searches
        print(f"Testing restricted search for {school_name} with domain {school_domain}")
        restricted_items = fetch_search_results(
            self.service,
            self.cx_id,
            school_name,
            domain=school_domain,
            restrict=True
        )
        
        restricted_url = select_domain_match(restricted_items, school_domain, school_name=school_name)
        
        print(f"Testing unrestricted search for {school_name} with domain {school_domain}")
        unrestricted_items = fetch_search_results(
            self.service,
            self.cx_id,
            school_name,
            restrict=False
        )
        
        unrestricted_url = select_domain_match(unrestricted_items, school_domain, is_unrestricted_search=True, school_name=school_name)
        
        # Print results
        print(f"Restricted search result: {restricted_url}")
        print(f"Unrestricted search result: {unrestricted_url}")
        
        # We expect the unrestricted search to find a match even if restricted doesn't
        if not restricted_url:
            self.assertIsNotNone(unrestricted_url, 
                f"Both restricted and unrestricted searches failed for {school_name}")

def run_tests():
    """Run the tests"""
    unittest.main(argv=['first-arg-is-ignored'], exit=False)

if __name__ == '__main__':
    run_tests()