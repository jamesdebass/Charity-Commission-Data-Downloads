#!/usr/bin/env python3
"""
Fee Discovery Module

This module processes school fee pages to extract fee descriptors and create a flexible schema
that can accommodate different fee structure formats across various schools.

Features:
- Processes URLs from CSV file
- Visits each school's fee page
- Extracts fee descriptors using pattern recognition and NLP techniques
- Handles different content types (HTML, PDF)
- Stores extracted data in a structured JSON format
- Includes error handling and logging
"""

import os
import re
import json
import logging
import pandas as pd
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import io
import time
from datetime import datetime
import random
import nltk
from nltk.tokenize import sent_tokenize
import PyPDF2
from llm_processor import LLMProcessor
from table_extractor import TableExtractor, FeeTableParser
from fee_schema import FeeStructure, Fee, FeeType, FeeFrequency, VATStatus, YearGroup

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('fee_discovery.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('fee_discovery')

# Download NLTK data if not already present
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

# Fix for punkt_tab error
try:
    nltk.data.find('tokenizers/punkt_tab')
except LookupError:
    # Create a custom tokenizer that doesn't rely on punkt_tab
    class CustomSentenceTokenizer:
        def tokenize(self, text):
            # Simple sentence tokenization based on common sentence endings
            import re
            sentences = re.split(r'(?<=[.!?])\s+', text)
            return [s for s in sentences if s.strip()]
    
    # Monkey patch the sent_tokenize function
    nltk.tokenize.sent_tokenize = CustomSentenceTokenizer().tokenize

class FeeDiscovery:
    """Main class for discovering and extracting fee information from school websites."""
    
    def __init__(self, csv_path, output_dir='output', use_llm=True, llm_provider="openai", llm_model=None, llm_api_key=None, use_table_extractor=True, num_schools=None):
        """
        Initialize the FeeDiscovery module.
        
        Args:
            csv_path (str): Path to the CSV file containing school information
            output_dir (str): Directory to store output files
            use_llm (bool): Whether to use LLM for fee extraction
            llm_provider (str): LLM provider to use ("openai" or "anthropic")
            llm_model (str): LLM model to use (defaults to appropriate model for provider)
            llm_api_key (str): API key for the LLM provider (defaults to environment variable)
            use_table_extractor (bool): Whether to use table extraction
            num_schools (int, optional): Limit the number of schools to process
        """
        self.csv_path = csv_path
        self.output_dir = output_dir
        self.schools_data = None
        self.results = []
        self.use_llm = use_llm
        self.use_table_extractor = use_table_extractor
        self.num_schools = num_schools
        
        # Create output directory if it doesn't exist
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # Initialize LLM processor if enabled
        if self.use_llm:
            try:
                self.llm_processor = LLMProcessor(
                    provider=llm_provider,
                    model=llm_model,
                    api_key=llm_api_key
                )
                logger.info(f"Initialized LLM processor with provider: {llm_provider}")
            except Exception as e:
                logger.error(f"Error initializing LLM processor: {e}")
                logger.warning("Falling back to pattern-based extraction")
                self.use_llm = False
        
        # Initialize table extractor if enabled
        if self.use_table_extractor:
            try:
                self.table_extractor = TableExtractor()
                self.fee_table_parser = FeeTableParser()
                logger.info("Initialized table extractor")
            except Exception as e:
                logger.error(f"Error initializing table extractor: {e}")
                logger.warning("Falling back to text-based extraction only")
                self.use_table_extractor = False
            
        # Common fee-related keywords to help with pattern matching
        self.fee_keywords = [
            # Basic fee terms
            'fee', 'fees', 'tuition', 'cost', 'costs', 'charge', 'charges', 'price', 'pricing',
            # Payment periods
            'termly', 'term', 'annual', 'yearly', 'monthly', 'quarterly', 'per annum', 'per term',
            # Student types
            'boarding', 'day', 'weekly', 'full boarding', 'flexi-boarding', 'international',
            # School sections
            'nursery', 'kindergarten', 'reception', 'pre-prep', 'prep', 'pre-school',
            'junior', 'senior', 'sixth form', 'sixth-form', 'lower school', 'upper school',
            # Year groups
            'year', 'grade', 'class', 'form', 'key stage',
            # Additional fees
            'registration', 'deposit', 'admission', 'application', 'enrollment',
            'lunch', 'meal', 'uniform', 'transport', 'bus', 'examination', 'exam',
            'extra-curricular', 'activity', 'music', 'instrument', 'sport',
            # Discounts
            'sibling', 'discount', 'bursary', 'scholarship', 'financial aid'
        ]
        
        # Regular expressions for fee pattern matching
        self.fee_patterns = [
            # Pattern for currency amounts with context
            r'(?:£|\$|€|USD|GBP|EUR)\s?[\d,]+(?:\.\d{2})?(?:\s+(?:per|a|each|every)\s+(?:term|annum|year|month|week|child|pupil|student))?',
            
            # Pattern for fee descriptors with year groups - more flexible word order
            r'(?:year|grade|form|key stage)\s+\d+(?:\s*(?:-|to|and)\s*\d+)?\s+(?:.*?)(?:fee|fees|tuition|cost|charge|price)',
            r'(?:fee|fees|tuition|cost|charge|price)(?:.*?)(?:year|grade|form|key stage)\s+\d+(?:\s*(?:-|to|and)\s*\d+)?',
            
            # Pattern for boarding/day fee descriptors - more variations
            r'(?:boarding|day|weekly boarding|full boarding|flexi-boarding|international)\s+(?:pupil|student|child)?\s*(?:fee|fees|tuition|cost|charge|price)',
            r'(?:fee|fees|tuition|cost|charge|price)\s+(?:for|of)\s+(?:boarding|day|weekly|full boarding|flexi-boarding|international)',
            
            # Pattern for term/annual fee descriptors - more variations
            r'(?:termly|annual|yearly|monthly|quarterly|per term|per annum|per year|per month)\s+(?:fee|fees|tuition|cost|charge|price)',
            r'(?:fee|fees|tuition|cost|charge|price)\s+(?:per|a|each|every)\s+(?:term|annum|year|month|week)',
            
            # Pattern for fee descriptors with school sections - more variations
            r'(?:nursery|kindergarten|reception|pre-prep|prep|pre-school|junior|senior|sixth form|sixth-form|lower school|upper school)\s+(?:fee|fees|tuition|cost|charge|price)',
            r'(?:fee|fees|tuition|cost|charge|price)\s+(?:for|of)\s+(?:nursery|kindergarten|reception|pre-prep|prep|pre-school|junior|senior|sixth form|sixth-form|lower school|upper school)',
            
            # Pattern for additional fees
            r'(?:registration|deposit|admission|application|enrollment)\s+(?:fee|fees|cost|charge|price)',
            r'(?:lunch|meal|uniform|transport|bus|examination|exam)\s+(?:fee|fees|cost|charge|price)',
            r'(?:extra-curricular|activity|music|instrument|sport)\s+(?:fee|fees|cost|charge|price)',
            
            # Pattern for discounts
            r'(?:sibling|discount|bursary|scholarship|financial aid)\s+(?:discount|reduction|allowance|fee|fees)',
            
            # Table header patterns (for tabular fee information)
            r'(?:fee|cost|charge|price)\s+(?:schedule|structure|table|list|information)',
            
            # Pattern for currency amounts in tables (numbers with currency symbols in proximity to fee keywords)
            r'(?:[\d,]+(?:\.\d{2})?)\s*(?:£|\$|€|USD|GBP|EUR)'
        ]
        
        # User agent list for rotating requests
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.1.1 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.107 Safari/537.36'
        ]
    
    def load_schools_data(self):
        """Load school data from the CSV file."""
        try:
            self.schools_data = pd.read_csv(self.csv_path)
            logger.info(f"Successfully loaded {len(self.schools_data)} schools from {self.csv_path}")
            
            # Remove duplicates based on fees_url
            self.schools_data = self.schools_data.drop_duplicates(subset=['fees_url'])
            logger.info(f"After removing duplicates: {len(self.schools_data)} unique schools")
            
            # Limit number of schools if specified
            if self.num_schools is not None and self.num_schools > 0:
                self.schools_data = self.schools_data.head(self.num_schools)
                logger.info(f"Limited to {len(self.schools_data)} schools as requested")
            
            return True
        except Exception as e:
            logger.error(f"Error loading CSV file: {e}")
            return False
    
    def get_random_user_agent(self):
        """Return a random user agent from the list."""
        return random.choice(self.user_agents)
    
    def fetch_url_content(self, url, max_retries=3, retry_delay=2):
        """
        Fetch content from a URL, handling different content types and access restrictions.
        
        Args:
            url (str): URL to fetch
            max_retries (int): Maximum number of retry attempts
            retry_delay (int): Delay between retries in seconds
            
        Returns:
            tuple: (content_type, content) where content_type is 'html', 'pdf', or None
                  and content is the raw content
        """
        # Normalize URL
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        
        # Prepare headers with various options to bypass restrictions
        headers = {
            'User-Agent': self.get_random_user_agent(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',  # Do Not Track
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0',
            'Referer': 'https://www.google.com/'  # Pretend we're coming from Google
        }
        
        # Try to fetch the URL with retries
        for attempt in range(max_retries):
            try:
                # Add a small delay between retries
                if attempt > 0:
                    time.sleep(retry_delay)
                    # Rotate user agent on retry
                    headers['User-Agent'] = self.get_random_user_agent()
                    logger.info(f"Retry attempt {attempt+1}/{max_retries} for {url}")
                
                # Make the request
                response = requests.get(url, headers=headers, timeout=30)
                
                # Handle different status codes
                if response.status_code == 200:
                    # Success
                    content_type = response.headers.get('Content-Type', '').lower()
                    
                    if 'text/html' in content_type:
                        return 'html', response.text
                    elif 'application/pdf' in content_type:
                        return 'pdf', response.content
                    else:
                        # Try to guess based on URL
                        if url.lower().endswith('.pdf'):
                            return 'pdf', response.content
                        else:
                            # Default to HTML
                            return 'html', response.text
                
                elif response.status_code == 403:
                    # Forbidden - might be blocking scrapers
                    logger.warning(f"Access forbidden (HTTP 403) for {url} - might be blocking scrapers")
                    if attempt == max_retries - 1:
                        # Try with a different approach on last attempt
                        try:
                            # Use a session with different settings
                            session = requests.Session()
                            session.headers.update({
                                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
                            })
                            # Try to get the page with a session
                            response = session.get(url, timeout=30)
                            if response.status_code == 200:
                                content_type = response.headers.get('Content-Type', '').lower()
                                if 'text/html' in content_type:
                                    return 'html', response.text
                                elif 'application/pdf' in content_type:
                                    return 'pdf', response.content
                                else:
                                    # Try to guess based on URL
                                    if url.lower().endswith('.pdf'):
                                        return 'pdf', response.content
                                    else:
                                        # Default to HTML
                                        return 'html', response.text
                        except Exception as e:
                            logger.error(f"Error in alternative fetch attempt for {url}: {e}")
                
                elif response.status_code == 404:
                    # Not found - no point in retrying
                    logger.warning(f"Page not found (HTTP 404) for {url}")
                    return None, None
                
                elif response.status_code == 429:
                    # Too many requests - wait longer before retry
                    logger.warning(f"Rate limited (HTTP 429) for {url}")
                    time.sleep(retry_delay * 2)  # Wait longer for rate limiting
                
                else:
                    # Other status codes
                    logger.warning(f"Failed to fetch {url}: HTTP {response.status_code}")
            
            except requests.RequestException as e:
                logger.error(f"Error fetching {url} (attempt {attempt+1}/{max_retries}): {e}")
                # Continue to next retry attempt
        
        # If we get here, all attempts failed
        logger.error(f"All {max_retries} attempts to fetch {url} failed")
        return None, None
    
    def extract_text_from_pdf(self, pdf_content):
        """
        Extract text from PDF content with improved handling for complex layouts.
        
        Args:
            pdf_content (bytes): Raw PDF content
            
        Returns:
            str: Extracted text from the PDF
        """
        try:
            pdf_file = io.BytesIO(pdf_content)
            reader = PyPDF2.PdfReader(pdf_file)
            text = ""
            
            # First try to extract text with PyPDF2
            for page_num in range(len(reader.pages)):
                page = reader.pages[page_num]
                try:
                    # Extract text with standard method
                    page_text = page.extract_text()
                    
                    # If page text is empty or very short, try alternative extraction
                    if not page_text or len(page_text.strip()) < 50:
                        logger.warning(f"Limited text extracted from page {page_num+1}, trying alternative method")
                        # Try alternative extraction methods for complex PDFs
                        try:
                            # Try to extract text from page resources if available
                            if hasattr(page, 'get_contents'):
                                contents = page.get_contents()
                                if contents:
                                    logger.info(f"Attempting alternative extraction for page {page_num+1}")
                                    # This is a simplified approach - in a production system,
                                    # you might want to use more advanced PDF extraction libraries
                                    # like pdfminer.six or pdf2image + OCR
                            
                            # Look for text in any available page attributes
                            for attr in dir(page):
                                if attr.startswith('_'):
                                    continue
                                try:
                                    attr_value = getattr(page, attr)
                                    if isinstance(attr_value, str) and len(attr_value) > 20:
                                        page_text += " " + attr_value
                                except:
                                    pass
                        except Exception as alt_error:
                            logger.warning(f"Error in alternative extraction for page {page_num+1}: {alt_error}")
                    
                    # Add page number reference for better context
                    text += f"[Page {page_num+1}]\n{page_text}\n\n"
                    
                except Exception as page_error:
                    logger.error(f"Error extracting text from page {page_num+1}: {page_error}")
                    text += f"[Page {page_num+1} - extraction error]\n\n"
            
            # Post-process the extracted text
            # Remove excessive whitespace
            text = re.sub(r'\s+', ' ', text)
            # Fix common OCR/extraction issues
            text = text.replace('£ ', '£')  # Fix currency spacing
            text = re.sub(r'(\d),(\d)', r'\1\2', text)  # Fix broken numbers
            
            # If extracted text is too short, it might be a scanned PDF or have other issues
            if len(text.strip()) < 200:
                logger.warning("Very little text extracted from PDF, might be scanned or have complex layout")
            
            return text
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return ""
    
    def extract_fee_descriptors_from_text(self, text, school_name):
        """
        Extract fee descriptors from text using LLM or pattern matching.
        
        Args:
            text (str): Text to analyze
            school_name (str): Name of the school (for context)
            
        Returns:
            list: List of extracted fee descriptors
        """
        # Clean and normalize text
        text = re.sub(r'\s+', ' ', text)
        text = text.replace('\n', ' ').replace('\t', ' ')
        
        # Try LLM-based extraction if enabled
        if self.use_llm:
            try:
                logger.info(f"Using LLM to extract fee descriptors for {school_name}")
                llm_descriptors = self.llm_processor.extract_fee_descriptors(text, school_name)
                
                # If LLM extraction was successful, return the results
                if llm_descriptors:
                    logger.info(f"LLM extraction successful: {len(llm_descriptors)} descriptors found")
                    return llm_descriptors
                else:
                    logger.warning("LLM extraction returned no results, falling back to pattern-based extraction")
            except Exception as e:
                logger.error(f"Error in LLM extraction: {e}")
                logger.warning("Falling back to pattern-based extraction")
        
        # Fallback to pattern-based extraction
        logger.info(f"Using pattern-based extraction for {school_name}")
        
        # Split text into sentences for better context
        try:
            sentences = sent_tokenize(text)
        except Exception as e:
            logger.warning(f"Error using sent_tokenize: {e}. Using fallback tokenization.")
            # Fallback to simple sentence splitting
            sentences = re.split(r'(?<=[.!?])\s+', text)
            sentences = [s for s in sentences if s.strip()]
        
        fee_descriptors = []
        
        # Process each sentence
        for sentence in sentences:
            # Skip very short sentences
            if len(sentence) < 10:
                continue
                
            # Check if sentence contains fee-related keywords
            if any(keyword in sentence.lower() for keyword in self.fee_keywords):
                # Apply regex patterns to extract fee descriptors
                for pattern in self.fee_patterns:
                    matches = re.finditer(pattern, sentence.lower())
                    for match in matches:
                        # Get the matched text
                        descriptor = match.group(0)
                        
                        # Get surrounding context (up to 100 chars before and after)
                        start = max(0, match.start() - 100)
                        end = min(len(sentence), match.end() + 100)
                        context = sentence[start:end].strip()
                        
                        # Add to fee descriptors if not already present
                        if descriptor not in [d['descriptor'] for d in fee_descriptors]:
                            fee_descriptors.append({
                                'descriptor': descriptor,
                                'context': context
                            })
        
        # If no descriptors found with regex, extract sentences containing fee keywords
        if not fee_descriptors:
            for sentence in sentences:
                if any(keyword in sentence.lower() for keyword in self.fee_keywords):
                    fee_descriptors.append({
                        'descriptor': 'general_fee_information',
                        'context': sentence.strip()
                    })
        
        logger.info(f"Pattern-based extraction found {len(fee_descriptors)} descriptors")
        return fee_descriptors
    
    def process_html_content(self, html_content, school_name, domain, fees_url):
        """
        Process HTML content to extract fee descriptors and structured fee data.
        
        Args:
            html_content (str): HTML content
            school_name (str): Name of the school
            domain (str): School domain
            fees_url (str): URL of the fees page
            
        Returns:
            tuple: (List of extracted fee descriptors, FeeStructure if available)
        """
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.extract()
            
            # Get text
            text = soup.get_text()
            
            # Extract fee descriptors from text
            fee_descriptors = self.extract_fee_descriptors_from_text(text, school_name)
            
            # Extract structured fee data from tables if enabled
            fee_structure = None
            if self.use_table_extractor:
                try:
                    school_info = {
                        'school_name': school_name,
                        'domain': domain,
                        'fees_url': fees_url
                    }
                    
                    # Extract tables from HTML
                    tables = self.table_extractor.extract_tables_from_html(html_content)
                    
                    if tables:
                        logger.info(f"Extracted {len(tables)} tables from HTML for {school_name}")
                        
                        # Parse tables into structured fee data
                        fee_structure = self.fee_table_parser.parse_tables(tables, school_info)
                        fee_structure.timestamp = datetime.now().isoformat()
                        
                        logger.info(f"Parsed {len(fee_structure.fees)} fees from tables for {school_name}")
                except Exception as table_error:
                    logger.error(f"Error extracting tables from HTML for {school_name}: {table_error}")
            
            return fee_descriptors, fee_structure
            
        except Exception as e:
            logger.error(f"Error processing HTML for {school_name}: {e}")
            return [], None
    
    def process_pdf_content(self, pdf_content, school_name, domain, fees_url):
        """
        Process PDF content to extract fee descriptors and structured fee data.
        
        Args:
            pdf_content (bytes): PDF content
            school_name (str): Name of the school
            domain (str): School domain
            fees_url (str): URL of the fees page
            
        Returns:
            tuple: (List of extracted fee descriptors, FeeStructure if available)
        """
        try:
            # Extract text from PDF
            text = self.extract_text_from_pdf(pdf_content)
            
            # Extract fee descriptors from text
            fee_descriptors = self.extract_fee_descriptors_from_text(text, school_name)
            
            # Extract structured fee data from tables if enabled
            fee_structure = None
            if self.use_table_extractor:
                try:
                    school_info = {
                        'school_name': school_name,
                        'domain': domain,
                        'fees_url': fees_url
                    }
                    
                    # Extract tables from PDF
                    tables = self.table_extractor.extract_tables_from_pdf(pdf_content)
                    
                    if tables:
                        logger.info(f"Extracted {len(tables)} tables from PDF for {school_name}")
                        
                        # Parse tables into structured fee data
                        fee_structure = self.fee_table_parser.parse_tables(tables, school_info)
                        fee_structure.timestamp = datetime.now().isoformat()
                        fee_structure.source_type = "pdf"
                        
                        logger.info(f"Parsed {len(fee_structure.fees)} fees from tables for {school_name}")
                except Exception as table_error:
                    logger.error(f"Error extracting tables from PDF for {school_name}: {table_error}")
            
            return fee_descriptors, fee_structure
            
        except Exception as e:
            logger.error(f"Error processing PDF for {school_name}: {e}")
            return [], None

    def process_school(self, school_row):
        """
        Process a single school to extract fee descriptors and structured fee data.
        
        Args:
            school_row (pandas.Series): Row containing school information
            
        Returns:
            dict: School data with extracted fee information
        """
        domain = school_row['domain']
        school_name = school_row['school_name']
        fees_url = school_row['fees_url']
        
        logger.info(f"Processing {school_name} ({fees_url})")
        
        result = {
            'domain': domain,
            'school_name': school_name,
            'fees_url': fees_url,
            'timestamp': datetime.now().isoformat(),
            'fee_descriptors': [],
            'structured_fees': None,
            'status': 'failed',
            'error': None
        }
        
        try:
            # Add a small delay to avoid overloading servers
            time.sleep(random.uniform(1, 3))
            
            # Fetch URL content
            content_type, content = self.fetch_url_content(fees_url)
            
            if not content:
                result['error'] = 'Failed to fetch content'
                return result
            
            # Process content based on type
            fee_descriptors = []
            fee_structure = None
            
            if content_type == 'html':
                fee_descriptors, fee_structure = self.process_html_content(content, school_name, domain, fees_url)
            elif content_type == 'pdf':
                fee_descriptors, fee_structure = self.process_pdf_content(content, school_name, domain, fees_url)
            
            result['fee_descriptors'] = fee_descriptors
            
            # Add structured fee data if available
            if fee_structure and fee_structure.fees:
                result['structured_fees'] = fee_structure.to_dict()
            
            # Update status
            if fee_descriptors or (fee_structure and fee_structure.fees):
                result['status'] = 'success'
            else:
                result['status'] = 'no_descriptors_found'
                
            return result
            
        except Exception as e:
            logger.error(f"Error processing {school_name}: {e}")
            result['error'] = str(e)
            return result
    
    def run(self):
        """
        Run the fee discovery process for all schools.
        
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.load_schools_data() or self.schools_data is None:
            logger.error("Failed to load schools data")
            return False
        
        total_schools = len(self.schools_data)
        logger.info(f"Starting discovery process for {total_schools} schools")
        
        for i, (_, row) in enumerate(self.schools_data.iterrows()):
            logger.info(f"Processing school {i+1}/{total_schools}: {row['school_name']}")
            result = self.process_school(row)
            self.results.append(result)
            
            # Save intermediate results every 10 schools
            if (i + 1) % 10 == 0 or i == total_schools - 1:
                self.save_results()
        
        logger.info(f"Discovery process completed. Processed {total_schools} schools.")
        return True
    
    def save_results(self):
        """Save results to a JSON file."""
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        output_file = os.path.join(self.output_dir, f"fee_descriptors_{timestamp}.json")
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(self.results, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Results saved to {output_file}")
            
            # Generate summary
            success_count = sum(1 for r in self.results if r['status'] == 'success')
            no_descriptors_count = sum(1 for r in self.results if r['status'] == 'no_descriptors_found')
            failed_count = sum(1 for r in self.results if r['status'] == 'failed')
            
            logger.info(f"Summary: {success_count} successful, {no_descriptors_count} with no descriptors, {failed_count} failed")
            
            return output_file
        except Exception as e:
            logger.error(f"Error saving results: {e}")
            return None

def main():
    """Main function to run the fee discovery module."""
    import argparse
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Fee Discovery Module')
    parser.add_argument('--csv', default='successful_searches_20250527-163148.csv', help='Path to CSV file with school data')
    parser.add_argument('--output', default='fee_discovery_output', help='Output directory')
    parser.add_argument('--use-llm', action='store_true', help='Use LLM for fee extraction')
    parser.add_argument('--llm-provider', default='openai', choices=['openai', 'anthropic'], help='LLM provider to use')
    parser.add_argument('--llm-model', help='LLM model to use (defaults to appropriate model for provider)')
    parser.add_argument('--use-table-extractor', action='store_true', default=True, help='Use table extraction for structured fee data')
    parser.add_argument('--num-schools', type=int, default=None, help='Number of schools to process (default: all)')
    args = parser.parse_args()
    
    logger.info("Starting Fee Discovery Module")
    logger.info(f"Using LLM: {args.use_llm}")
    
    if args.use_llm:
        logger.info(f"LLM Provider: {args.llm_provider}")
        logger.info(f"LLM Model: {args.llm_model or 'default'}")
    
    logger.info(f"Using Table Extractor: {args.use_table_extractor}")
    
    discovery = FeeDiscovery(
        csv_path=args.csv,
        output_dir=args.output,
        use_llm=args.use_llm,
        llm_provider=args.llm_provider,
        llm_model=args.llm_model,
        use_table_extractor=args.use_table_extractor,
        num_schools=args.num_schools
    )
    
    success = discovery.run()
    
    if success:
        logger.info("Fee Discovery Module completed successfully")
    else:
        logger.error("Fee Discovery Module failed")

if __name__ == "__main__":
    main()