#!/usr/bin/env python3
"""
Test script for the Fee Discovery Module

This script demonstrates the functionality of the fee discovery module
by processing a small subset of schools and displaying the results.
"""

import os
import json
import logging
import pandas as pd
import argparse
from fee_discovery import FeeDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('test_fee_discovery.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('test_fee_discovery')

def create_test_subset(csv_path, output_path, num_schools=25):
    """
    Create a subset of schools for testing.
    
    Args:
        csv_path (str): Path to the original CSV file
        output_path (str): Path to save the subset CSV
        num_schools (int): Number of schools to include in the subset (default: 25)
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Read the original CSV
        df = pd.read_csv(csv_path)
        
        # Take a subset of schools (first n schools)
        subset = df.head(num_schools)
        
        # Save to a new CSV file
        subset.to_csv(output_path, index=False)
        
        logger.info(f"Created test subset with {len(subset)} schools at {output_path}")
        return True
    except Exception as e:
        logger.error(f"Error creating test subset: {e}")
        return False

def display_results(results_file):
    """
    Display the results from the fee discovery process.
    
    Args:
        results_file (str): Path to the results JSON file
    """
    try:
        with open(results_file, 'r', encoding='utf-8') as f:
            results = json.load(f)
        
        print("\n===== FEE DISCOVERY RESULTS =====\n")
        
        # Display summary
        success_count = sum(1 for r in results if r['status'] == 'success')
        no_descriptors_count = sum(1 for r in results if r['status'] == 'no_descriptors_found')
        failed_count = sum(1 for r in results if r['status'] == 'failed')
        
        print(f"Total schools processed: {len(results)}")
        print(f"Successful: {success_count}")
        print(f"No descriptors found: {no_descriptors_count}")
        print(f"Failed: {failed_count}")
        
        print("\n===== DETAILED RESULTS =====\n")
        
        # Display detailed results for each school
        for i, school in enumerate(results, 1):
            print(f"\n{i}. {school['school_name']} ({school['domain']})")
            print(f"   URL: {school['fees_url']}")
            print(f"   Status: {school['status']}")
            
            if school['error']:
                print(f"   Error: {school['error']}")
                continue
                
            if school['status'] == 'success':
                print(f"   Fee Descriptors Found: {len(school['fee_descriptors'])}")
                
                # Display the first 3 fee descriptors (or all if less than 3)
                for j, descriptor in enumerate(school['fee_descriptors'][:3], 1):
                    print(f"     {j}. {descriptor['descriptor']}")
                    print(f"        Context: {descriptor['context'][:100]}...")
                
                if len(school['fee_descriptors']) > 3:
                    print(f"     ... and {len(school['fee_descriptors']) - 3} more descriptors")
            
            print("-" * 50)
    
    except Exception as e:
        logger.error(f"Error displaying results: {e}")

def main():
    """Main function to test the fee discovery module."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Test Fee Discovery Module')
    parser.add_argument('--csv', default='successful_searches_20250527-163148.csv', help='Path to CSV file with school data')
    parser.add_argument('--test-csv', default='test_subset.csv', help='Path to save the test subset CSV')
    parser.add_argument('--output', default='test_output', help='Output directory')
    parser.add_argument('--num-schools', type=int, default=5, help='Number of schools to include in the test subset')
    parser.add_argument('--use-llm', action='store_true', help='Use LLM for fee extraction')
    parser.add_argument('--llm-provider', default='openai', choices=['openai', 'anthropic'], help='LLM provider to use')
    parser.add_argument('--llm-model', help='LLM model to use (defaults to appropriate model for provider)')
    parser.add_argument('--compare', action='store_true', help='Compare LLM-based and pattern-based extraction')
    parser.add_argument('--create-annotated', action='store_true', help='Create a template for manually annotated dataset')
    parser.add_argument('--annotated-path', default='annotated_dataset.json', help='Path to manually annotated dataset')
    parser.add_argument('--metrics', action='store_true', help='Calculate precision, recall, and F1 score using annotated dataset')
    args = parser.parse_args()
    
    logger.info(f"Starting Fee Discovery Test with {args.num_schools} schools")
    logger.info(f"Using LLM: {args.use_llm}")
    
    if args.use_llm:
        logger.info(f"LLM Provider: {args.llm_provider}")
        logger.info(f"LLM Model: {args.llm_model or 'default'}")
    
    # Create test directory if it doesn't exist
    if not os.path.exists(args.output):
        os.makedirs(args.output)
    
    # Create a test subset of schools
    if not create_test_subset(args.csv, args.test_csv, num_schools=args.num_schools):
        logger.error("Failed to create test subset")
        return
    
    # Create annotated dataset template if requested
    if args.create_annotated:
        annotated_path = os.path.join(args.output, args.annotated_path)
        if create_annotated_dataset(args.csv, annotated_path, num_schools=args.num_schools):
            logger.info(f"Created annotated dataset template at {annotated_path}")
        else:
            logger.error("Failed to create annotated dataset template")
        return
    
    # Run comparison test if requested
    if args.compare:
        # Check if we should use annotated dataset for metrics
        annotated_path = None
        if args.metrics:
            annotated_path = os.path.join(args.output, args.annotated_path)
            if not os.path.exists(annotated_path):
                logger.warning(f"Annotated dataset not found at {annotated_path}")
                logger.warning("Run with --create-annotated to create a template")
                annotated_path = None
        
        run_comparison_test(args, annotated_path)
        return
    
    # Initialize the FeeDiscovery module with the test subset
    discovery = FeeDiscovery(
        csv_path=args.test_csv,
        output_dir=args.output,
        use_llm=args.use_llm,
        llm_provider=args.llm_provider,
        llm_model=args.llm_model
    )
    
    # Run the discovery process
    success = discovery.run()
    
    if success:
        logger.info("Fee Discovery Test completed successfully")
        
        # Get the most recent results file
        results_files = [f for f in os.listdir(args.output) if f.startswith('fee_descriptors_')]
        if results_files:
            latest_file = max(results_files, key=lambda x: os.path.getmtime(os.path.join(args.output, x)))
            results_path = os.path.join(args.output, latest_file)
            
            # Display the results
            display_results(results_path)
            
            # Calculate metrics if requested and annotated dataset exists
            if args.metrics:
                annotated_path = os.path.join(args.output, args.annotated_path)
                if os.path.exists(annotated_path):
                    print("\n===== EVALUATION METRICS =====\n")
                    print("Calculating metrics against annotated dataset...")
                    # Create a dummy path for the other extraction method
                    dummy_path = results_path  # Compare against itself
                    compare_results(results_path, dummy_path, annotated_path)
                else:
                    logger.warning(f"Annotated dataset not found at {annotated_path}")
                    logger.warning("Run with --create-annotated to create a template")
        else:
            logger.error("No results file found")
    else:
        logger.error("Fee Discovery Test failed")

def run_comparison_test(args, annotated_path=None):
    """
    Run a comparison test between LLM-based and pattern-based extraction.
    
    Args:
        args: Command line arguments
        annotated_path (str): Path to manually annotated dataset (optional)
    """
    logger.info("Running comparison test between LLM-based and pattern-based extraction")
    
    # Run pattern-based extraction
    logger.info("Running pattern-based extraction...")
    pattern_output_dir = os.path.join(args.output, 'pattern_based')
    if not os.path.exists(pattern_output_dir):
        os.makedirs(pattern_output_dir)
    
    pattern_discovery = FeeDiscovery(
        csv_path=args.test_csv,
        output_dir=pattern_output_dir,
        use_llm=False
    )
    
    pattern_success = pattern_discovery.run()
    
    if not pattern_success:
        logger.error("Pattern-based extraction failed")
        return
    
    # Run LLM-based extraction
    logger.info("Running LLM-based extraction...")
    llm_output_dir = os.path.join(args.output, 'llm_based')
    if not os.path.exists(llm_output_dir):
        os.makedirs(llm_output_dir)
    
    llm_discovery = FeeDiscovery(
        csv_path=args.test_csv,
        output_dir=llm_output_dir,
        use_llm=True,
        llm_provider=args.llm_provider,
        llm_model=args.llm_model
    )
    
    llm_success = llm_discovery.run()
    
    if not llm_success:
        logger.error("LLM-based extraction failed")
        return
    
    # Get the most recent results files
    pattern_results_files = [f for f in os.listdir(pattern_output_dir) if f.startswith('fee_descriptors_')]
    llm_results_files = [f for f in os.listdir(llm_output_dir) if f.startswith('fee_descriptors_')]
    
    if not pattern_results_files or not llm_results_files:
        logger.error("Results files not found")
        return
    
    pattern_latest_file = max(pattern_results_files, key=lambda x: os.path.getmtime(os.path.join(pattern_output_dir, x)))
    llm_latest_file = max(llm_results_files, key=lambda x: os.path.getmtime(os.path.join(llm_output_dir, x)))
    
    pattern_results_path = os.path.join(pattern_output_dir, pattern_latest_file)
    llm_results_path = os.path.join(llm_output_dir, llm_latest_file)
    
    # Compare results
    compare_results(pattern_results_path, llm_results_path, annotated_path)

def create_annotated_dataset(csv_path, output_path, num_schools=5):
    """
    Create a small manually annotated dataset for evaluation.
    
    Args:
        csv_path (str): Path to the original CSV file
        output_path (str): Path to save the annotated dataset
        num_schools (int): Number of schools to include (default: 5)
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Read the original CSV
        df = pd.read_csv(csv_path)
        
        # Take a subset of schools
        subset = df.head(num_schools)
        
        # Create a template for manual annotation
        annotated_data = []
        
        for _, row in subset.iterrows():
            school_data = {
                'domain': row['domain'],
                'school_name': row['school_name'],
                'fees_url': row['fees_url'],
                'annotated_fee_descriptors': [
                    # Template for manual annotation
                    {
                        'descriptor': 'Example: year 7-9 termly fee',
                        'context': 'Example: Our year 7-9 termly fee is £5,000 per term, covering all tuition and basic materials.',
                        'amount': 'Example: £5,000',
                        'category': 'Example: year_group'
                    }
                ],
                'notes': 'Add any notes about this school here'
            }
            annotated_data.append(school_data)
        
        # Save to a JSON file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(annotated_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Created annotated dataset template with {num_schools} schools at {output_path}")
        print(f"\nCreated annotated dataset template at {output_path}")
        print("Please manually fill in the fee descriptors for each school based on their websites.")
        print("This will serve as a ground truth for evaluation.")
        
        return True
    except Exception as e:
        logger.error(f"Error creating annotated dataset: {e}")
        return False

def compare_results(pattern_results_path, llm_results_path, annotated_path=None):
    """
    Compare results from pattern-based and LLM-based extraction.
    
    Args:
        pattern_results_path (str): Path to pattern-based results
        llm_results_path (str): Path to LLM-based results
        annotated_path (str): Path to manually annotated dataset (optional)
    """
    try:
        with open(pattern_results_path, 'r', encoding='utf-8') as f:
            pattern_results = json.load(f)
        
        with open(llm_results_path, 'r', encoding='utf-8') as f:
            llm_results = json.load(f)
        
        # Load annotated data if available
        annotated_data = None
        if annotated_path and os.path.exists(annotated_path):
            try:
                with open(annotated_path, 'r', encoding='utf-8') as f:
                    annotated_data = json.load(f)
                logger.info(f"Loaded annotated dataset from {annotated_path}")
            except Exception as e:
                logger.error(f"Error loading annotated dataset: {e}")
        
        print("\n===== COMPARISON RESULTS =====\n")
        
        # Count successful schools
        pattern_success_count = sum(1 for r in pattern_results if r['status'] == 'success')
        llm_success_count = sum(1 for r in llm_results if r['status'] == 'success')
        
        print(f"Total schools processed: {len(pattern_results)}")
        print(f"Pattern-based successful schools: {pattern_success_count} ({pattern_success_count/len(pattern_results)*100:.1f}%)")
        print(f"LLM-based successful schools: {llm_success_count} ({llm_success_count/len(llm_results)*100:.1f}%)")
        
        # Count total descriptors
        pattern_descriptor_count = sum(len(r['fee_descriptors']) for r in pattern_results if r['status'] == 'success')
        llm_descriptor_count = sum(len(r['fee_descriptors']) for r in llm_results if r['status'] == 'success')
        
        # Calculate precision and recall if annotated data is available
        if annotated_data:
            print("\n===== EVALUATION AGAINST ANNOTATED DATA =====\n")
            
            # Create dictionaries for easier lookup
            pattern_schools = {school['domain']: school for school in pattern_results}
            llm_schools = {school['domain']: school for school in llm_results}
            
            # Initialize metrics
            pattern_metrics = {'true_positives': 0, 'false_positives': 0, 'false_negatives': 0}
            llm_metrics = {'true_positives': 0, 'false_positives': 0, 'false_negatives': 0}
            
            # Compare each school in the annotated dataset
            for annotated_school in annotated_data:
                domain = annotated_school['domain']
                annotated_descriptors = [d['descriptor'].lower() for d in annotated_school.get('annotated_fee_descriptors', [])]
                
                # Skip if no annotated descriptors
                if not annotated_descriptors or annotated_descriptors == ['Example: year 7-9 termly fee']:
                    continue
                
                # Compare with pattern-based results
                if domain in pattern_schools and pattern_schools[domain]['status'] == 'success':
                    pattern_descriptors = [d['descriptor'].lower() for d in pattern_schools[domain]['fee_descriptors']]
                    
                    # Count true positives and false positives
                    for descriptor in pattern_descriptors:
                        if any(annotated.lower() in descriptor or descriptor in annotated.lower() for annotated in annotated_descriptors):
                            pattern_metrics['true_positives'] += 1
                        else:
                            pattern_metrics['false_positives'] += 1
                    
                    # Count false negatives
                    for annotated in annotated_descriptors:
                        if not any(annotated.lower() in descriptor or descriptor in annotated.lower() for descriptor in pattern_descriptors):
                            pattern_metrics['false_negatives'] += 1
                
                # Compare with LLM-based results
                if domain in llm_schools and llm_schools[domain]['status'] == 'success':
                    llm_descriptors = [d['descriptor'].lower() for d in llm_schools[domain]['fee_descriptors']]
                    
                    # Count true positives and false positives
                    for descriptor in llm_descriptors:
                        if any(annotated.lower() in descriptor or descriptor in annotated.lower() for annotated in annotated_descriptors):
                            llm_metrics['true_positives'] += 1
                        else:
                            llm_metrics['false_positives'] += 1
                    
                    # Count false negatives
                    for annotated in annotated_descriptors:
                        if not any(annotated.lower() in descriptor or descriptor in annotated.lower() for descriptor in llm_descriptors):
                            llm_metrics['false_negatives'] += 1
            
            # Calculate precision, recall, and F1 score
            def calculate_metrics(metrics):
                precision = metrics['true_positives'] / (metrics['true_positives'] + metrics['false_positives']) if (metrics['true_positives'] + metrics['false_positives']) > 0 else 0
                recall = metrics['true_positives'] / (metrics['true_positives'] + metrics['false_negatives']) if (metrics['true_positives'] + metrics['false_negatives']) > 0 else 0
                f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
                return precision, recall, f1
            
            pattern_precision, pattern_recall, pattern_f1 = calculate_metrics(pattern_metrics)
            llm_precision, llm_recall, llm_f1 = calculate_metrics(llm_metrics)
            
            print("Pattern-based extraction:")
            print(f"  Precision: {pattern_precision:.2f}")
            print(f"  Recall: {pattern_recall:.2f}")
            print(f"  F1 Score: {pattern_f1:.2f}")
            print(f"  True Positives: {pattern_metrics['true_positives']}")
            print(f"  False Positives: {pattern_metrics['false_positives']}")
            print(f"  False Negatives: {pattern_metrics['false_negatives']}")
            
            print("\nLLM-based extraction:")
            print(f"  Precision: {llm_precision:.2f}")
            print(f"  Recall: {llm_recall:.2f}")
            print(f"  F1 Score: {llm_f1:.2f}")
            print(f"  True Positives: {llm_metrics['true_positives']}")
            print(f"  False Positives: {llm_metrics['false_positives']}")
            print(f"  False Negatives: {llm_metrics['false_negatives']}")
        
        print(f"Pattern-based total descriptors: {pattern_descriptor_count}")
        print(f"LLM-based total descriptors: {llm_descriptor_count}")
        
        # Calculate average descriptors per school
        pattern_avg = pattern_descriptor_count / pattern_success_count if pattern_success_count > 0 else 0
        llm_avg = llm_descriptor_count / llm_success_count if llm_success_count > 0 else 0
        
        print(f"Pattern-based average descriptors per school: {pattern_avg:.2f}")
        print(f"LLM-based average descriptors per school: {llm_avg:.2f}")
        
        print("\n===== DETAILED COMPARISON =====\n")
        
        # Create a mapping of schools for easier comparison
        pattern_schools = {school['domain']: school for school in pattern_results}
        llm_schools = {school['domain']: school for school in llm_results}
        
        # Compare each school
        for domain in pattern_schools.keys():
            if domain not in llm_schools:
                continue
                
            pattern_school = pattern_schools[domain]
            llm_school = llm_schools[domain]
            
            print(f"\nSchool: {pattern_school['school_name']} ({domain})")
            
            pattern_descriptors = pattern_school['fee_descriptors'] if pattern_school['status'] == 'success' else []
            llm_descriptors = llm_school['fee_descriptors'] if llm_school['status'] == 'success' else []
            
            print(f"  Pattern-based descriptors: {len(pattern_descriptors)}")
            print(f"  LLM-based descriptors: {len(llm_descriptors)}")
            
            # Show a few examples from each
            if pattern_descriptors:
                print("\n  Pattern-based examples:")
                for i, descriptor in enumerate(pattern_descriptors[:3]):
                    print(f"    {i+1}. {descriptor['descriptor']}")
                    
            if llm_descriptors:
                print("\n  LLM-based examples:")
                for i, descriptor in enumerate(llm_descriptors[:3]):
                    print(f"    {i+1}. {descriptor['descriptor']}")
            
            print("-" * 50)
            
    except Exception as e:
        logger.error(f"Error comparing results: {e}")

if __name__ == "__main__":
    main()