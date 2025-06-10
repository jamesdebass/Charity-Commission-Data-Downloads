# run_tests.py
# Main script to run all tests for search improvements

import sys
import argparse
import time

def print_header(title):
    """Print a formatted header"""
    print("\n" + "=" * 60)
    print(f" {title} ".center(60, "="))
    print("=" * 60 + "\n")

def run_domain_matching_tests():
    """Run the domain matching tests"""
    print_header("Running Domain Matching Tests")
    import test_domain_matching
    test_domain_matching.main()

def run_search_exclusions_tests():
    """Run the search exclusions tests"""
    print_header("Running Search Exclusions Tests")
    import test_search_exclusions
    test_search_exclusions.main()

def run_comprehensive_tests():
    """Run the comprehensive test suite"""
    print_header("Running Comprehensive Test Suite")
    import test_search_improvements
    test_search_improvements.run_tests()

def run_leicester_grammar_test():
    """Run the Leicester Grammar School test case"""
    print_header("Running Leicester Grammar School Test Case")
    import test_leicester_grammar
    test_leicester_grammar.main()

def main():
    """Parse arguments and run selected tests"""
    parser = argparse.ArgumentParser(description="Test runner for search improvements")
    parser.add_argument("--all", action="store_true", help="Run all tests")
    parser.add_argument("--domain", action="store_true", help="Run domain matching tests")
    parser.add_argument("--exclusions", action="store_true", help="Run search exclusions tests")
    parser.add_argument("--comprehensive", action="store_true", help="Run comprehensive tests")
    parser.add_argument("--leicester", action="store_true", help="Run Leicester Grammar School test case")
    
    args = parser.parse_args()
    
    # If no arguments provided, show help
    if len(sys.argv) == 1:
        parser.print_help()
        return
    
    start_time = time.time()
    
    # Run selected tests
    if args.all or args.domain:
        run_domain_matching_tests()
    
    if args.all or args.exclusions:
        run_search_exclusions_tests()
    
    if args.all or args.comprehensive:
        run_comprehensive_tests()
    
    if args.all or args.leicester:
        run_leicester_grammar_test()
    
    end_time = time.time()
    duration = end_time - start_time
    
    print_header("Test Summary")
    print(f"Tests completed in {duration:.2f} seconds")

if __name__ == "__main__":
    main()