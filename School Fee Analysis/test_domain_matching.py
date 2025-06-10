# test_domain_matching.py
# A focused test script for domain matching logic

from search_fees import extract_domain_parts, select_domain_match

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

def test_domain_extraction():
    """Test the extract_domain_parts function"""
    test_cases = [
        # (domain, expected_base, expected_tld)
        ("example.com", "example", "com"),
        ("school.co.uk", "school", "co.uk"),
        ("st-margaret.aberdeen.sch.uk", "st-margaret.aberdeen", "sch.uk"),
        ("fees.school.org", "school", "org"),
        ("www.example.com", "example", "com")
    ]
    
    print("\n=== Testing Domain Extraction ===")
    for domain, expected_base, expected_tld in test_cases:
        base, tld = extract_domain_parts(domain)
        result = base == expected_base and tld == expected_tld
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {domain}: Got ({base}, {tld}), Expected ({expected_base}, {expected_tld})")

def test_domain_matching():
    """Test the domain matching logic"""
    test_cases = [
        # Format: (school_domain, display_link, should_match, description)
        
        # The St Margaret's School case
        ("st-margaret.uk", "st-margaret.aberdeen.sch.uk", True, "St Margaret's School case"),
        
        # Exact matches
        ("st-margaret.uk", "st-margaret.uk", True, "Exact match"),
        ("example-school.com", "example-school.com", True, "Exact match"),
        
        # UK domain variations
        ("st-margaret-school.co.uk", "st-margaret-school.org.uk", True, "UK domain variation"),
        
        # Subdomain variations
        ("school.com", "fees.school.com", True, "Subdomain variation"),
        ("school.com", "admissions.school.com", True, "Subdomain variation"),
        
        # Base domain matches
        ("stmarys", "stmarys-school.co.uk", True, "Base domain match"),
        ("stmarys-school", "stmarys.sch.uk", True, "Base domain match"),
        
        # Non-matches
        ("st-margaret.uk", "different-school.uk", False, "Different domains"),
        ("example-school.com", "another-example.com", False, "Different domains"),
        ("stmarys.co.uk", "stmarks.co.uk", False, "Similar but different domains"),
        
        # Edge cases
        ("st-peters", "st-peters-junior.co.uk", True, "Domain with additional words"),
        ("st-peters.co.uk", "stpeters.sch.uk", True, "Domain with different format")
    ]
    
    print("\n=== Testing Domain Matching ===")
    for school_domain, display_link, should_match, description in test_cases:
        # Create a mock search result with keywords to ensure keyword matching passes
        mock_item = MockSearchResult(
            link=f"https://{display_link}/fees",
            display_link=display_link,
            title="School Fees",
            snippet="Information about our fees"
        )
        
        # Use the display_link as a mock school name for testing
        mock_school_name = f"Test School {display_link}"
        result = select_domain_match([mock_item], school_domain, is_unrestricted_search=True, school_name=mock_school_name)
        match_result = result is not None
        
        status = "✅ PASS" if match_result == should_match else "❌ FAIL"
        expected = "should match" if should_match else "should NOT match"
        actual = "matched" if match_result else "did NOT match"
        
        print(f"{status} - {description}: '{school_domain}' {expected} '{display_link}' - {actual}")

def test_keyword_matching():
    """Test the keyword matching logic"""
    test_cases = [
        # Format: (link, title, snippet, should_match, description)
        
        # Standard keywords
        ("https://example.com/fees", "School Fees", "Information about our fees", True, "Standard fee keyword"),
        ("https://example.com/admissions", "Admissions", "Admission process", True, "Admission keyword"),
        ("https://example.com/financial", "Financial Information", "Financial arrangements", True, "Financial keyword"),
        
        # Hyphenated forms
        ("https://example.com/termly-fees", "Termly Fees", "Our fee structure", True, "Hyphenated fee keyword"),
        ("https://example.com/fee-arrangements", "Fee Arrangements", "Payment details", True, "Hyphenated fee keyword"),
        
        # Underscore forms
        ("https://example.com/fee_information", "Fees", "Fee information", True, "Underscore fee keyword"),
        ("https://example.com/admission_process", "Admissions", "Our process", True, "Underscore admission keyword"),
        
        # Non-matches
        ("https://example.com/about", "About Us", "School information", False, "No relevant keywords"),
        ("https://example.com/contact", "Contact Us", "Get in touch", False, "No relevant keywords"),
        
        # Edge cases
        ("https://example.com/parent-information", "Parent Information including Fees", "Details for parents", True, "Keyword in title"),
        ("https://example.com/prospectus", "School Prospectus", "Including fee information", True, "Keyword in snippet")
    ]
    
    print("\n=== Testing Keyword Matching ===")
    for link, title, snippet, should_match, description in test_cases:
        # Use a consistent domain to ensure domain matching passes
        mock_item = MockSearchResult(
            link=link,
            display_link="example.com",
            title=title,
            snippet=snippet
        )
        
        # Use the title as a mock school name for testing
        mock_school_name = title
        result = select_domain_match([mock_item], "example.com", is_unrestricted_search=True, school_name=mock_school_name)
        match_result = result is not None
        
        status = "✅ PASS" if match_result == should_match else "❌ FAIL"
        expected = "should match" if should_match else "should NOT match"
        actual = "matched" if match_result else "did NOT match"
        
        print(f"{status} - {description}: '{link}' with title '{title}' {expected} - {actual}")

def main():
    """Run all tests"""
    print("=== Domain Matching Test Suite ===")
    
    test_domain_extraction()
    test_domain_matching()
    test_keyword_matching()
    
    print("\nTests completed!")

if __name__ == "__main__":
    main()