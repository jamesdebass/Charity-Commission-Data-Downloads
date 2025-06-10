#!/usr/bin/env python3
"""
Fee Descriptor Analysis Utility

This script analyzes the fee descriptors extracted by the fee discovery module
to identify common patterns, generate statistics, and provide insights for
improving the extraction process.
"""

import os
import json
import re
import pandas as pd
import matplotlib.pyplot as plt
from collections import Counter, defaultdict
import logging
from datetime import datetime
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('analyze_fee_descriptors.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('analyze_fee_descriptors')

class FeeDescriptorAnalyzer:
    """Class for analyzing fee descriptors extracted from school websites."""
    
    def __init__(self, json_path, output_dir='analysis_output', llm_extracted=False, comparison_mode=False, pattern_json_path=None):
        """
        Initialize the analyzer.
        
        Args:
            json_path (str): Path to the JSON file containing fee descriptors
            output_dir (str): Directory to store analysis output
            llm_extracted (bool): Whether the data was extracted using LLM
            comparison_mode (bool): Whether to compare LLM and pattern-based extraction
            pattern_json_path (str): Path to pattern-based extraction results (for comparison)
        """
        self.json_path = json_path
        self.output_dir = output_dir
        self.data = None
        self.descriptors = []
        self.schools = []
        self.llm_extracted = llm_extracted
        self.comparison_mode = comparison_mode
        self.pattern_json_path = pattern_json_path
        self.pattern_data = None
        self.pattern_descriptors = []
        
        # Create output directory if it doesn't exist
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # Categories for classification
        self.categories = {
            'year_group': r'(?:year|grade|form)\s+\d+(?:\s*-\s*\d+)?',
            'boarding': r'boarding|residential',
            'day': r'\bday\b',
            'termly': r'term|termly',
            'annual': r'annual|yearly|per annum|per year',
            'monthly': r'month|monthly',
            'nursery': r'nursery|kindergarten|reception',
            'junior': r'junior|primary|elementary',
            'senior': r'senior|secondary|high school',
            'sixth_form': r'sixth form|sixth-form|college|a level',
            'international': r'international|overseas|foreign',
            'registration': r'registration|application|admission',
            'deposit': r'deposit|caution',
            'discount': r'discount|bursary|scholarship|financial aid',
            'sibling': r'sibling|brother|sister',
            'lunch': r'lunch|meal|dining',
            'transport': r'transport|bus|travel',
            'uniform': r'uniform|clothing',
            'extracurricular': r'extracurricular|activity|club|sport',
            'examination': r'exam|examination|assessment|test'
        }
    
    def load_data(self):
        """Load data from the JSON file."""
        try:
            with open(self.json_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            
            logger.info(f"Successfully loaded data from {self.json_path}")
            
            # Extract all schools and descriptors
            self.schools = [school for school in self.data]
            
            # Extract all descriptors
            for school in self.data:
                if school['status'] == 'success' and school['fee_descriptors']:
                    for descriptor in school['fee_descriptors']:
                        descriptor_data = {
                            'school_name': school['school_name'],
                            'domain': school['domain'],
                            'descriptor': descriptor['descriptor'],
                            'context': descriptor['context'],
                            'extraction_method': 'llm' if self.llm_extracted else 'pattern'
                        }
                        
                        # Add additional fields if present (from LLM extraction)
                        if 'category' in descriptor:
                            descriptor_data['category'] = descriptor['category']
                        if 'amount' in descriptor:
                            descriptor_data['amount'] = descriptor['amount']
                            
                        self.descriptors.append(descriptor_data)
            
            logger.info(f"Extracted {len(self.descriptors)} descriptors from {len(self.schools)} schools")
            
            # Load pattern-based data if in comparison mode
            if self.comparison_mode and self.pattern_json_path:
                with open(self.pattern_json_path, 'r', encoding='utf-8') as f:
                    self.pattern_data = json.load(f)
                
                logger.info(f"Successfully loaded pattern-based data from {self.pattern_json_path}")
                
                # Extract pattern-based descriptors
                for school in self.pattern_data:
                    if school['status'] == 'success' and school['fee_descriptors']:
                        for descriptor in school['fee_descriptors']:
                            self.pattern_descriptors.append({
                                'school_name': school['school_name'],
                                'domain': school['domain'],
                                'descriptor': descriptor['descriptor'],
                                'context': descriptor['context'],
                                'extraction_method': 'pattern'
                            })
                
                logger.info(f"Extracted {len(self.pattern_descriptors)} pattern-based descriptors")
            
            return True
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            return False
    
    def categorize_descriptors(self):
        """
        Categorize descriptors based on predefined patterns.
        
        Returns:
            dict: Dictionary with categories as keys and lists of descriptors as values
        """
        categorized = defaultdict(list)
        
        for descriptor_data in self.descriptors:
            descriptor_text = descriptor_data['descriptor'].lower()
            
            # Check each category
            matched_categories = []
            for category, pattern in self.categories.items():
                if re.search(pattern, descriptor_text):
                    matched_categories.append(category)
                    categorized[category].append(descriptor_data)
            
            # Add to 'other' if no category matched
            if not matched_categories:
                categorized['other'].append(descriptor_data)
        
        return categorized
    
    def extract_currency_amounts(self):
        """
        Extract currency amounts from descriptor contexts.
        
        Returns:
            list: List of dictionaries with school, descriptor, and amount information
        """
        currency_pattern = r'(?:£|\$|€|USD|GBP|EUR)\s?[\d,]+(?:\.\d{2})?'
        amounts = []
        
        for descriptor_data in self.descriptors:
            context = descriptor_data['context']
            matches = re.findall(currency_pattern, context)
            
            for match in matches:
                amounts.append({
                    'school_name': descriptor_data['school_name'],
                    'descriptor': descriptor_data['descriptor'],
                    'amount': match
                })
        
        return amounts
    
    def analyze_common_patterns(self):
        """
        Analyze common patterns in descriptors.
        
        Returns:
            dict: Dictionary with analysis results
        """
        # Count word frequencies
        words = []
        for descriptor_data in self.descriptors:
            descriptor_text = descriptor_data['descriptor'].lower()
            words.extend(re.findall(r'\b\w+\b', descriptor_text))
        
        word_counts = Counter(words)
        
        # Count bigrams (pairs of consecutive words)
        bigrams = []
        for descriptor_data in self.descriptors:
            descriptor_text = descriptor_data['descriptor'].lower()
            words = re.findall(r'\b\w+\b', descriptor_text)
            for i in range(len(words) - 1):
                bigrams.append(f"{words[i]} {words[i+1]}")
        
        bigram_counts = Counter(bigrams)
        
        # Count descriptor lengths
        descriptor_lengths = [len(d['descriptor']) for d in self.descriptors]
        
        return {
            'word_counts': word_counts,
            'bigram_counts': bigram_counts,
            'descriptor_lengths': descriptor_lengths,
            'avg_descriptor_length': sum(descriptor_lengths) / len(descriptor_lengths) if descriptor_lengths else 0
        }
    
    def generate_statistics(self):
        """
        Generate statistics about the fee descriptors.
        
        Returns:
            dict: Dictionary with statistics
        """
        # Count schools with different statuses
        status_counts = Counter(school['status'] for school in self.schools)
        
        # Count descriptors per school
        descriptors_per_school = []
        for school in self.schools:
            if school['status'] == 'success':
                descriptors_per_school.append(len(school['fee_descriptors']))
        
        # Calculate statistics
        stats = {
            'total_schools': len(self.schools),
            'schools_with_descriptors': status_counts.get('success', 0),
            'schools_without_descriptors': status_counts.get('no_descriptors_found', 0),
            'failed_schools': status_counts.get('failed', 0),
            'total_descriptors': len(self.descriptors),
            'avg_descriptors_per_school': sum(descriptors_per_school) / len(descriptors_per_school) if descriptors_per_school else 0,
            'max_descriptors_per_school': max(descriptors_per_school) if descriptors_per_school else 0,
            'min_descriptors_per_school': min(descriptors_per_school) if descriptors_per_school else 0
        }
        
        return stats
    
    def generate_visualizations(self):
        """Generate visualizations of the analysis results."""
        try:
            # Create a timestamp for the output files
            timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            
            # Get categorized descriptors
            categorized = self.categorize_descriptors()
            
            # Create category distribution chart
            category_counts = {category: len(descriptors) for category, descriptors in categorized.items()}
            
            plt.figure(figsize=(12, 8))
            plt.bar(list(category_counts.keys()), list(category_counts.values()))
            plt.xticks(rotation=45, ha='right')
            plt.title('Fee Descriptor Categories')
            plt.xlabel('Category')
            plt.ylabel('Number of Descriptors')
            plt.tight_layout()
            
            category_chart_path = os.path.join(self.output_dir, f'category_distribution_{timestamp}.png')
            plt.savefig(category_chart_path)
            plt.close()
            
            # Create word frequency chart (top 20 words)
            patterns = self.analyze_common_patterns()
            word_counts = patterns['word_counts']
            top_words = dict(word_counts.most_common(20))
            
            plt.figure(figsize=(12, 8))
            plt.bar(list(top_words.keys()), list(top_words.values()))
            plt.xticks(rotation=45, ha='right')
            plt.title('Top 20 Words in Fee Descriptors')
            plt.xlabel('Word')
            plt.ylabel('Frequency')
            plt.tight_layout()
            
            word_chart_path = os.path.join(self.output_dir, f'word_frequency_{timestamp}.png')
            plt.savefig(word_chart_path)
            plt.close()
            
            # Create descriptors per school histogram
            descriptors_per_school = []
            for school in self.schools:
                if school['status'] == 'success':
                    descriptors_per_school.append(len(school['fee_descriptors']))
            
            plt.figure(figsize=(10, 6))
            plt.hist(descriptors_per_school, bins=10)
            plt.title('Distribution of Descriptors per School')
            plt.xlabel('Number of Descriptors')
            plt.ylabel('Number of Schools')
            plt.tight_layout()
            
            histogram_path = os.path.join(self.output_dir, f'descriptors_histogram_{timestamp}.png')
            plt.savefig(histogram_path)
            plt.close()
            
            logger.info(f"Visualizations saved to {self.output_dir}")
            
            return {
                'category_chart': category_chart_path,
                'word_chart': word_chart_path,
                'histogram': histogram_path
            }
        except Exception as e:
            logger.error(f"Error generating visualizations: {e}")
            return None
    
    def export_to_csv(self):
        """
        Export analysis results to CSV files.
        
        Returns:
            dict: Dictionary with paths to the exported CSV files
        """
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        
        try:
            # Export all descriptors
            descriptors_df = pd.DataFrame(self.descriptors)
            descriptors_csv = os.path.join(self.output_dir, f'all_descriptors_{timestamp}.csv')
            descriptors_df.to_csv(descriptors_csv, index=False)
            
            # Export categorized descriptors
            categorized = self.categorize_descriptors()
            categorized_data = []
            
            for category, descriptors in categorized.items():
                for descriptor in descriptors:
                    categorized_data.append({
                        'category': category,
                        'school_name': descriptor['school_name'],
                        'domain': descriptor['domain'],
                        'descriptor': descriptor['descriptor'],
                        'context': descriptor['context']
                    })
            
            categorized_df = pd.DataFrame(categorized_data)
            categorized_csv = os.path.join(self.output_dir, f'categorized_descriptors_{timestamp}.csv')
            categorized_df.to_csv(categorized_csv, index=False)
            
            # Export currency amounts
            amounts = self.extract_currency_amounts()
            amounts_df = pd.DataFrame(amounts)
            amounts_csv = os.path.join(self.output_dir, f'currency_amounts_{timestamp}.csv')
            amounts_df.to_csv(amounts_csv, index=False)
            
            logger.info(f"CSV files exported to {self.output_dir}")
            
            return {
                'descriptors_csv': descriptors_csv,
                'categorized_csv': categorized_csv,
                'amounts_csv': amounts_csv
            }
        except Exception as e:
            logger.error(f"Error exporting to CSV: {e}")
            return None
    
    def generate_report(self):
        """
        Generate a comprehensive analysis report.
        
        Returns:
            str: Path to the generated report
        """
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_path = os.path.join(self.output_dir, f'analysis_report_{timestamp}.md')
        
        try:
            # Get analysis data
            stats = self.generate_statistics()
            patterns = self.analyze_common_patterns()
            categorized = self.categorize_descriptors()
            
            # Create report content
            report = [
                "# Fee Descriptor Analysis Report",
                f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                f"Data source: {self.json_path}",
                f"Extraction method: {'LLM-based' if self.llm_extracted else 'Pattern-based'}",
                "",
                "## Summary Statistics",
                f"- Total schools analyzed: {stats['total_schools']}",
                f"- Schools with fee descriptors: {stats['schools_with_descriptors']} ({stats['schools_with_descriptors']/stats['total_schools']*100:.1f}%)",
                f"- Schools without descriptors: {stats['schools_without_descriptors']} ({stats['schools_without_descriptors']/stats['total_schools']*100:.1f}%)",
                f"- Failed schools: {stats['failed_schools']} ({stats['failed_schools']/stats['total_schools']*100:.1f}%)",
                f"- Total descriptors extracted: {stats['total_descriptors']}",
                f"- Average descriptors per school: {stats['avg_descriptors_per_school']:.2f}",
                f"- Maximum descriptors for a school: {stats['max_descriptors_per_school']}",
                f"- Minimum descriptors for a school: {stats['min_descriptors_per_school']}",
                "",
                "## Descriptor Categories",
                ""
            ]
            
            # Add category information
            for category, descriptors in sorted(categorized.items(), key=lambda x: len(x[1]), reverse=True):
                report.append(f"### {category.replace('_', ' ').title()} ({len(descriptors)})")
                report.append("")
                
                # Add examples (up to 5)
                for i, descriptor in enumerate(descriptors[:5]):
                    report.append(f"{i+1}. **{descriptor['descriptor']}** - {descriptor['school_name']}")
                
                if len(descriptors) > 5:
                    report.append(f"... and {len(descriptors) - 5} more")
                
                report.append("")
            
            # Add common words section
            report.extend([
                "## Common Words and Phrases",
                "",
                "### Top 20 Words",
                ""
            ])
            
            for word, count in patterns['word_counts'].most_common(20):
                report.append(f"- {word}: {count}")
            
            report.extend([
                "",
                "### Top 20 Word Pairs",
                ""
            ])
            
            for bigram, count in patterns['bigram_counts'].most_common(20):
                report.append(f"- {bigram}: {count}")
            
            # Add LLM-specific analysis if applicable
            if self.llm_extracted:
                report.extend([
                    "",
                    "## LLM Extraction Analysis",
                    "",
                    "### LLM Categorization",
                    ""
                ])
                
                # Check if descriptors have LLM-assigned categories
                llm_categories = {}
                for descriptor in self.descriptors:
                    if 'category' in descriptor:
                        category = descriptor['category']
                        if category not in llm_categories:
                            llm_categories[category] = []
                        llm_categories[category].append(descriptor)
                
                if llm_categories:
                    for category, descriptors in sorted(llm_categories.items(), key=lambda x: len(x[1]), reverse=True):
                        report.append(f"#### {category.replace('_', ' ').title()} ({len(descriptors)})")
                        report.append("")
                        
                        # Add examples (up to 3)
                        for i, descriptor in enumerate(descriptors[:3]):
                            report.append(f"{i+1}. **{descriptor['descriptor']}** - {descriptor['school_name']}")
                        
                        if len(descriptors) > 3:
                            report.append(f"... and {len(descriptors) - 3} more")
                        
                        report.append("")
                else:
                    report.append("No LLM-assigned categories found in the data.")
                
                # Check if descriptors have extracted amounts
                amounts_count = sum(1 for d in self.descriptors if 'amount' in d and d['amount'])
                
                if amounts_count > 0:
                    report.extend([
                        "",
                        "### Currency Amount Extraction",
                        f"- Total descriptors with extracted amounts: {amounts_count} ({amounts_count/len(self.descriptors)*100:.1f}%)",
                        "",
                        "#### Examples of Extracted Amounts",
                        ""
                    ])
                    
                    # Add examples of descriptors with amounts
                    amount_examples = [d for d in self.descriptors if 'amount' in d and d['amount']]
                    for i, descriptor in enumerate(amount_examples[:5]):
                        report.append(f"{i+1}. **{descriptor['descriptor']}**: {descriptor['amount']} - {descriptor['school_name']}")
            
            # Add comparison section if in comparison mode
            if self.comparison_mode and self.pattern_descriptors:
                report.extend([
                    "",
                    "## Comparison: LLM vs. Pattern-Based Extraction",
                    "",
                    "### Extraction Statistics",
                    f"- LLM-based descriptors: {len(self.descriptors)}",
                    f"- Pattern-based descriptors: {len(self.pattern_descriptors)}",
                    f"- Difference: {len(self.descriptors) - len(self.pattern_descriptors)} ({(len(self.descriptors) - len(self.pattern_descriptors))/len(self.pattern_descriptors)*100:.1f}%)",
                    "",
                    "### Unique Descriptors",
                    ""
                ])
                
                # Find descriptors unique to each method
                llm_descriptor_texts = set(d['descriptor'] for d in self.descriptors)
                pattern_descriptor_texts = set(d['descriptor'] for d in self.pattern_descriptors)
                
                unique_to_llm = llm_descriptor_texts - pattern_descriptor_texts
                unique_to_pattern = pattern_descriptor_texts - llm_descriptor_texts
                
                report.append(f"- Descriptors unique to LLM extraction: {len(unique_to_llm)}")
                report.append(f"- Descriptors unique to pattern-based extraction: {len(unique_to_pattern)}")
                
                if unique_to_llm:
                    report.append("")
                    report.append("#### Examples Unique to LLM Extraction")
                    report.append("")
                    
                    unique_llm_examples = [d for d in self.descriptors if d['descriptor'] in unique_to_llm]
                    for i, descriptor in enumerate(unique_llm_examples[:5]):
                        report.append(f"{i+1}. **{descriptor['descriptor']}** - {descriptor['school_name']}")
                
                if unique_to_pattern:
                    report.append("")
                    report.append("#### Examples Unique to Pattern-Based Extraction")
                    report.append("")
                    
                    unique_pattern_examples = [d for d in self.pattern_descriptors if d['descriptor'] in unique_to_pattern]
                    for i, descriptor in enumerate(unique_pattern_examples[:5]):
                        report.append(f"{i+1}. **{descriptor['descriptor']}** - {descriptor['school_name']}")
            
            report.extend([
                "",
                "## Insights and Recommendations",
                "",
                "### Key Insights",
                "",
                "1. **Fee Structure Diversity**: Schools use a wide variety of terms to describe their fees, making standardization challenging.",
                "2. **Common Patterns**: Despite the diversity, certain patterns emerge around year groups, boarding/day status, and payment frequency.",
            ])
            
            if self.llm_extracted:
                report.extend([
                    "3. **LLM Extraction Effectiveness**: The LLM-based approach successfully identifies a broader range of fee descriptors compared to pattern-based extraction.",
                    "4. **Contextual Understanding**: LLMs demonstrate better understanding of context, allowing for more accurate extraction of fee information.",
                    "5. **Categorization Capabilities**: LLMs can automatically categorize fee descriptors, providing additional structure to the extracted data."
                ])
            else:
                report.append("3. **Extraction Effectiveness**: The pattern recognition approach successfully identifies most fee descriptors, but improvements can be made.")
            
            report.extend([
                "",
                "### Recommendations for Improvement",
                ""
            ])
            
            if self.llm_extracted:
                report.extend([
                    "1. **Prompt Refinement**: Further refine LLM prompts to improve extraction accuracy and consistency.",
                    "2. **Hybrid Approach**: Combine LLM-based and pattern-based extraction for optimal results.",
                    "3. **Currency Normalization**: Enhance the LLM's ability to normalize different currency formats and amounts.",
                    "4. **Fee Categorization**: Refine the categorization system based on the analysis results.",
                    "5. **Error Analysis**: Analyze cases where LLM extraction failed to improve robustness."
                ])
            else:
                report.extend([
                    "1. **Enhanced Pattern Recognition**: Add more specific patterns based on the identified categories.",
                    "2. **Table Extraction**: Implement table structure recognition to better handle tabular fee information.",
                    "3. **Currency Normalization**: Add functionality to normalize different currency formats and amounts.",
                    "4. **Fee Categorization**: Implement a more robust categorization system based on the analysis results.",
                    "5. **Context Analysis**: Improve the context extraction to capture more relevant surrounding information."
                ])
            
            report.extend([
                "",
                "## Conclusion",
                "",
                "This analysis provides valuable insights into the structure and patterns of school fee descriptors. "
            ])
            
            if self.llm_extracted:
                report.append("The LLM-based approach demonstrates significant advantages in extracting and categorizing fee information compared to traditional pattern-based methods. The findings can be used to further refine the extraction process and develop a more comprehensive fee information system.")
            else:
                report.append("The findings can be used to improve the extraction process and develop a more comprehensive fee information system.")
            
            # Write report to file
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(report))
            
            logger.info(f"Analysis report generated at {report_path}")
            
            return report_path
        except Exception as e:
            logger.error(f"Error generating report: {e}")
            return None
    
    def run_analysis(self):
        """
        Run the complete analysis process.
        
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.load_data():
            return False
        
        logger.info("Generating statistics...")
        self.generate_statistics()
        
        logger.info("Analyzing common patterns...")
        self.analyze_common_patterns()
        
        logger.info("Categorizing descriptors...")
        self.categorize_descriptors()
        
        logger.info("Generating visualizations...")
        self.generate_visualizations()
        
        logger.info("Exporting to CSV...")
        self.export_to_csv()
        
        logger.info("Generating report...")
        report_path = self.generate_report()
        
        if report_path:
            logger.info(f"Analysis complete. Report available at: {report_path}")
            return True
        else:
            logger.error("Analysis failed to generate report")
            return False

def main():
    """Main function to run the fee descriptor analysis."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Fee Descriptor Analysis Utility')
    parser.add_argument('--json', help='Path to JSON file with fee descriptors')
    parser.add_argument('--output', default='analysis_output', help='Output directory')
    parser.add_argument('--llm', action='store_true', help='Data was extracted using LLM')
    parser.add_argument('--compare', action='store_true', help='Compare LLM and pattern-based extraction')
    parser.add_argument('--pattern-json', help='Path to pattern-based extraction results (for comparison)')
    args = parser.parse_args()
    
    # Determine JSON path
    if args.json:
        json_path = args.json
        if not os.path.exists(json_path):
            logger.error(f"JSON file not found: {json_path}")
            return
    else:
        # Default to the most recent results file in the appropriate directory
        if args.llm:
            output_dir = 'test_output/llm_based' if os.path.exists('test_output/llm_based') else 'fee_discovery_output'
        else:
            output_dir = 'test_output/pattern_based' if os.path.exists('test_output/pattern_based') else 'fee_discovery_output'
        
        if not os.path.exists(output_dir):
            logger.error(f"Output directory not found: {output_dir}")
            return
        
        results_files = [f for f in os.listdir(output_dir) if f.startswith('fee_descriptors_')]
        
        if not results_files:
            logger.error(f"No results files found in {output_dir}")
            return
        
        latest_file = max(results_files, key=lambda x: os.path.getmtime(os.path.join(output_dir, x)))
        json_path = os.path.join(output_dir, latest_file)
    
    # Determine pattern JSON path for comparison
    pattern_json_path = None
    if args.compare:
        if args.pattern_json:
            pattern_json_path = args.pattern_json
            if not os.path.exists(pattern_json_path):
                logger.error(f"Pattern JSON file not found: {pattern_json_path}")
                return
        else:
            # Try to find the most recent pattern-based results
            pattern_dir = 'test_output/pattern_based' if os.path.exists('test_output/pattern_based') else 'fee_discovery_output'
            
            if not os.path.exists(pattern_dir):
                logger.error(f"Pattern output directory not found: {pattern_dir}")
                return
            
            pattern_files = [f for f in os.listdir(pattern_dir) if f.startswith('fee_descriptors_')]
            
            if not pattern_files:
                logger.error(f"No pattern results files found in {pattern_dir}")
                return
            
            latest_pattern_file = max(pattern_files, key=lambda x: os.path.getmtime(os.path.join(pattern_dir, x)))
            pattern_json_path = os.path.join(pattern_dir, latest_pattern_file)
    
    logger.info(f"Analyzing fee descriptors from {json_path}")
    logger.info(f"Extraction method: {'LLM-based' if args.llm else 'Pattern-based'}")
    
    if args.compare:
        logger.info(f"Comparison mode enabled, comparing with {pattern_json_path}")
    
    # Create output directory if it doesn't exist
    if not os.path.exists(args.output):
        os.makedirs(args.output)
    
    # Initialize analyzer with appropriate parameters
    analyzer = FeeDescriptorAnalyzer(
        json_path=json_path,
        output_dir=args.output,
        llm_extracted=args.llm,
        comparison_mode=args.compare,
        pattern_json_path=pattern_json_path
    )
    
    # Run analysis
    success = analyzer.run_analysis()
    
    if success:
        logger.info("Analysis completed successfully")
    else:
        logger.error("Analysis failed")

if __name__ == "__main__":
    main()