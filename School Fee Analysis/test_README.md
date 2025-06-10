# Search Improvements Test Suite

This test suite is designed to verify the improvements made to the search results filtering functionality. It focuses on testing:

1. Enhanced domain matching logic
2. Search query exclusions
3. Improved keyword matching

## Test Files

- `run_tests.py`: Main script to run all tests
- `test_domain_matching.py`: Tests for domain matching logic without API calls
- `test_search_exclusions.py`: Tests for search query exclusions
- `test_search_improvements.py`: Comprehensive tests using unittest framework
- `test_domains.csv`: Test data for domain matching

## Running the Tests

You can run the tests using the `run_tests.py` script with the following options:

```bash
# Show help
python run_tests.py

# Run all tests
python run_tests.py --all

# Run only domain matching tests (no API calls required)
python run_tests.py --domain

# Run only search exclusions tests (requires API calls)
python run_tests.py --exclusions

# Run comprehensive tests (requires API calls)
python run_tests.py --comprehensive
```

## Test Cases

### Domain Matching Tests

These tests verify the enhanced domain matching logic with examples like:

- The St Margaret's School case ("st-margaret.uk" vs "st-margaret.aberdeen.sch.uk")
- Other cases with domain variations (e.g., "school.com" vs "school-name.com")
- Cases with completely different domains that should not match

### Search Query Exclusions Tests

These tests verify that the search results don't include unwanted sources like:

- Social media sites (Twitter, Facebook, Instagram, etc.)
- News sites (BBC, etc.)
- URLs containing patterns like "news/", "article/", "blog/"

### Keyword Matching Tests

These tests verify the improved keyword matching to ensure it catches more relevant pages:

- Standard keywords (fees, admission, etc.)
- Hyphenated forms (termly-fees, fee-arrangements, etc.)
- Underscore forms (fee_information, admission_process, etc.)

## Expected Results

The tests should show that:

1. The domain matching logic correctly identifies related domains even when they don't match exactly
2. The search query exclusions successfully filter out unwanted sources
3. The keyword matching correctly identifies relevant pages based on various keyword forms

## Troubleshooting

If the tests that require API calls fail, check:

1. Your API credentials in `config.ini`
2. Your API quota and rate limits
3. Internet connectivity

For the domain matching tests, failures may indicate issues with the domain matching logic in `search_fees.py`.