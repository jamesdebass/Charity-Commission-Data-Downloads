#!/usr/bin/env python3
"""
Table Extractor Module

This module provides functionality to extract tables from HTML and PDF sources,
with specialized handling for school fee tables. It includes support for complex
table structures, merged cells, and various fee presentation patterns.
"""

import re
import io
import logging
import pandas as pd
import numpy as np
import math
from typing import List, Dict, Tuple, Optional, Union, Any, Sequence
from bs4 import BeautifulSoup, Tag, NavigableString
import PyPDF2
from dataclasses import dataclass, field
import importlib.util
import json
import os
from collections import defaultdict, Counter

from fee_schema import (
    Fee, FeeStructure, YearGroup, FeeType,
    FeeFrequency, VATStatus, YearGroupType
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('table_extractor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('table_extractor')

# Check for optional PDF table extraction libraries
def check_for_tabula():
    """Check if tabula-py is installed."""
    return importlib.util.find_spec("tabula") is not None

def check_for_pdfplumber():
    """Check if pdfplumber is installed."""
    return importlib.util.find_spec("pdfplumber") is not None

def check_for_pytesseract():
    """Check if pytesseract is installed."""
    return importlib.util.find_spec("pytesseract") is not None

def check_for_pdf2image():
    """Check if pdf2image is installed."""
    return importlib.util.find_spec("pdf2image") is not None

def check_for_opencv():
    """Check if opencv-python is installed."""
    return importlib.util.find_spec("cv2") is not None

TABULA_AVAILABLE = check_for_tabula()
PDFPLUMBER_AVAILABLE = check_for_pdfplumber()
PYTESSERACT_AVAILABLE = check_for_pytesseract()
PDF2IMAGE_AVAILABLE = check_for_pdf2image()
OPENCV_AVAILABLE = check_for_opencv()
OCR_AVAILABLE = PYTESSERACT_AVAILABLE and PDF2IMAGE_AVAILABLE and OPENCV_AVAILABLE

ADVANCED_PDF_EXTRACTION = TABULA_AVAILABLE or PDFPLUMBER_AVAILABLE
ADVANCED_OCR_EXTRACTION = OCR_AVAILABLE

if not ADVANCED_PDF_EXTRACTION:
    logger.warning("Advanced PDF extraction libraries (tabula-py, pdfplumber) not found. "
                  "Will use basic PDF extraction. Install with: pip install tabula-py pdfplumber")

if not ADVANCED_OCR_EXTRACTION:
    logger.warning("OCR libraries (pytesseract, pdf2image, opencv-python) not found. "
                  "OCR capabilities will be disabled. Install with: pip install pytesseract pdf2image opencv-python")


@dataclass
class ExtractedTable:
    """
    Representation of an extracted table.
    
    Attributes:
        data (List[List[str]]): 2D array of table cells
        headers_row (Optional[List[str]]): Row headers if identified
        headers_col (Optional[List[str]]): Column headers if identified
        caption (Optional[str]): Table caption or title if available
        source_type (str): Source type (HTML, PDF)
        page_num (Optional[int]): Page number for PDF tables
        confidence (float): Confidence score for table extraction (0-1)
        extraction_method (str): Method used to extract the table
    """
    data: List[List[str]]
    headers_row: Optional[List[str]] = None
    headers_col: Optional[List[str]] = None
    caption: Optional[str] = None
    source_type: str = "html"
    page_num: Optional[int] = None
    confidence: float = 1.0
    extraction_method: str = "standard"
    
    def __post_init__(self):
        """Ensure all cells are strings."""
        # Convert any None values to empty strings
        self.data = [[str(cell) if cell is not None else '' for cell in row] for row in self.data]
        
        # Convert header values to strings if present
        if self.headers_row:
            self.headers_row = [str(cell) if cell is not None else '' for cell in self.headers_row]
        
        if self.headers_col:
            self.headers_col = [str(cell) if cell is not None else '' for cell in self.headers_col]


class TableExtractor:
    """Class for extracting tables from various sources."""
    
    def __init__(self):
        """Initialize the TableExtractor."""
        # Common fee-related keywords to help with identifying relevant tables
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
        ]
        
        # Regex patterns for identifying fee columns/rows
        self.amount_pattern = r'(?:£|\$|€|USD|GBP|EUR)?\s?[\d,]+(?:\.\d{1,2})?'
        self.fee_heading_pattern = r'(?:fee|cost|charge|price|tuition|boarding)'
        
        # Common CSS class names that might indicate table-like structures
        self.table_class_patterns = [
            r'(?:^|\s)table(?:\s|$)', 
            r'(?:^|\s)grid(?:\s|$)', 
            r'(?:^|\s)fees?(?:\s|$)',
            r'(?:^|\s)pricing(?:\s|$)', 
            r'(?:^|\s)costs?(?:\s|$)',
            r'(?:^|\s)row(?:\s|$)', 
            r'(?:^|\s)col(?:\s|$)',
            r'(?:^|\s)data(?:\s|$)'
        ]
        
        # CSS grid/flexbox related attributes that might indicate table-like structures
        self.grid_attributes = [
            'display: grid', 'display:grid', 'display: flex', 'display:flex',
            'grid-template', 'grid-column', 'grid-row',
            'flex-direction', 'justify-content', 'align-items'
        ]

    def extract_tables_from_html(self, html_content: str) -> List[ExtractedTable]:
        """
        Extract tables from HTML content using multiple methods.
        
        Args:
            html_content (str): HTML content to extract tables from
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        logger.info("Extracting tables from HTML content")
        extracted_tables = []
        
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Method 1: Extract traditional HTML tables
            traditional_tables = self._extract_traditional_tables(soup)
            extracted_tables.extend(traditional_tables)
            logger.info(f"Found {len(traditional_tables)} traditional table elements in HTML")
            
            # Method 2: Extract div-based tables
            div_tables = self._extract_div_tables(soup)
            extracted_tables.extend(div_tables)
            logger.info(f"Found {len(div_tables)} div-based table structures in HTML")
            
            # Method 3: Extract list-based fee structures
            list_tables = self._extract_list_tables(soup)
            extracted_tables.extend(list_tables)
            logger.info(f"Found {len(list_tables)} list-based fee structures in HTML")
            
            # Method 4: Extract grid-based layouts
            grid_tables = self._extract_grid_tables(soup)
            extracted_tables.extend(grid_tables)
            logger.info(f"Found {len(grid_tables)} grid-based layouts in HTML")
            
            # Method 5: Extract structured paragraphs
            paragraph_tables = self._extract_paragraph_tables(soup)
            extracted_tables.extend(paragraph_tables)
            logger.info(f"Found {len(paragraph_tables)} structured paragraph tables in HTML")
            
            # Method 6: Extract from generic visually aligned elements
            visual_tables = self._extract_visual_tables(soup)
            extracted_tables.extend(visual_tables)
            logger.info(f"Found {len(visual_tables)} visually aligned tables in HTML")

            # Sort tables by confidence
            extracted_tables.sort(key=lambda t: t.confidence, reverse=True)
            
            logger.info(f"Successfully extracted {len(extracted_tables)} tables from HTML")
            return extracted_tables
            
        except Exception as e:
            logger.error(f"Error extracting tables from HTML: {e}")
            return []

    def extract_tables_from_pdf(self, pdf_content: bytes) -> List[ExtractedTable]:
        """
        Extract tables from PDF content using multiple methods.
        
        Args:
            pdf_content (bytes): Raw PDF content
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        logger.info("Extracting tables from PDF content")
        extracted_tables = []
        
        try:
            # Method 1: Use tabula-py for table extraction (if available)
            if TABULA_AVAILABLE:
                tabula_tables = self._extract_tables_with_tabula(pdf_content)
                extracted_tables.extend(tabula_tables)
                logger.info(f"Extracted {len(tabula_tables)} tables using tabula-py")
            
            # Method 2: Use pdfplumber for table extraction (if available)
            if PDFPLUMBER_AVAILABLE and (not extracted_tables or len(extracted_tables) < 1):
                pdfplumber_tables = self._extract_tables_with_pdfplumber(pdf_content)
                extracted_tables.extend(pdfplumber_tables)
                logger.info(f"Extracted {len(pdfplumber_tables)} tables using pdfplumber")
            
            # Method 3: Use OCR for scanned PDFs (if available and other methods failed)
            if OCR_AVAILABLE and (not extracted_tables or len(extracted_tables) < 1):
                ocr_tables = self._extract_tables_with_ocr(pdf_content)
                extracted_tables.extend(ocr_tables)
                logger.info(f"Extracted {len(ocr_tables)} tables using OCR")
            
            # Method 4: Fallback to text-based extraction
            if not extracted_tables or len(extracted_tables) < 1:
                text_tables = self._extract_tables_from_pdf_text(pdf_content)
                extracted_tables.extend(text_tables)
                logger.info(f"Extracted {len(text_tables)} tables using text-based extraction")
            
            # Sort tables by confidence
            extracted_tables.sort(key=lambda t: t.confidence, reverse=True)
            
            logger.info(f"Successfully extracted {len(extracted_tables)} tables from PDF")
            return extracted_tables
            
        except Exception as e:
            logger.error(f"Error extracting tables from PDF: {e}")
            return []

    def _calculate_table_confidence(self, table_data: List[List[str]], caption: Optional[str] = None) -> float:
        """
        Calculate confidence score for a table based on relevance to fees.
        
        Args:
            table_data (List[List[str]]): Table data
            caption (Optional[str]): Table caption
            
        Returns:
            float: Confidence score (0-1)
        """
        confidence = 0.0
        
        # Check caption for fee keywords
        if caption:
            if any(keyword in caption.lower() for keyword in self.fee_keywords):
                confidence += 0.3
            if re.search(self.fee_heading_pattern, caption.lower()):
                confidence += 0.2
        
        # Check for currency symbols and amounts in table
        table_text = ' '.join([' '.join(row) for row in table_data])
        currency_matches = re.findall(r'[£$€]', table_text)
        amount_matches = re.findall(self.amount_pattern, table_text)
        
        if currency_matches:
            confidence += 0.2
        
        if amount_matches:
            # More amounts means higher confidence
            confidence += min(0.3, len(amount_matches) / 20)
        
        # Check for fee keywords in table
        if any(keyword in table_text.lower() for keyword in self.fee_keywords):
            confidence += 0.2
        
        # Check for year groups or educational stages
        year_pattern = r'year\s+\d+'
        stage_pattern = r'nursery|reception|pre-prep|prep|junior|senior|sixth\s+form'
        
        if re.search(year_pattern, table_text.lower()) or re.search(stage_pattern, table_text.lower()):
            confidence += 0.2
        
        # Cap confidence at 1.0
        return min(1.0, confidence)
    
    def _extract_traditional_tables(self, soup: BeautifulSoup) -> List[ExtractedTable]:
        """
        Extract traditional HTML <table> elements.
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        extracted_tables = []
        
        # Find all table elements
        tables = soup.find_all('table')
        
        for table_idx, table in enumerate(tables):
            try:
                # Extract table caption if available
                caption = None
                caption_tag = table.find('caption')
                if caption_tag:
                    caption = caption_tag.get_text(strip=True)
                
                # Process rows
                rows = table.find_all('tr')
                if not rows:
                    continue
                
                # Prepare data structure
                table_data = []
                row_spans = {}  # Track row spans: {(row_idx, col_idx): (remaining_rows, text)}
                
                # Process each row
                for row_idx, row in enumerate(rows):
                    row_data = []
                    
                    # Fill in cells from previous rowspans
                    col_offset = 0
                    rowspan_cols = sorted([c for r, c in row_spans.keys() if r == row_idx])
                    for col_idx in rowspan_cols:
                        adjusted_col_idx = col_idx + col_offset
                        while len(row_data) < adjusted_col_idx:
                            row_data.append('')
                            
                        remaining_rows, text = row_spans[(row_idx, col_idx)]
                        row_data.insert(adjusted_col_idx, text)
                        
                        if remaining_rows > 1:
                            # Update for next row
                            row_spans[(row_idx + 1, col_idx)] = (remaining_rows - 1, text)
                        
                        col_offset += 1
                    
                    # Handle header cells (th) and data cells (td)
                    actual_col_idx = 0
                    cells = row.find_all(['th', 'td'])
                    for cell in cells:
                        # Skip columns that are already filled by rowspans
                        while any((row_idx, actual_col_idx) in row_spans for row_idx in range(row_idx, row_idx + 1)):
                            actual_col_idx += 1
                        
                        # Handle colspan and rowspan
                        colspan = int(cell.get('colspan', 1))
                        rowspan = int(cell.get('rowspan', 1))
                        
                        # Get cell text
                        cell_text = cell.get_text(strip=True)
                        
                        # Repeat cell text for colspan
                        for _ in range(colspan):
                            row_data.append(cell_text)
                            
                            # Handle rowspan > 1
                            if rowspan > 1:
                                for rs_row in range(1, rowspan):
                                    row_spans[(row_idx + rs_row, actual_col_idx)] = (rowspan - rs_row, cell_text)
                            
                            actual_col_idx += 1
                    
                    if row_data:
                        table_data.append(row_data)
                
                if not table_data:
                    continue
                
                # Normalize table (make all rows the same length)
                max_cols = max(len(row) for row in table_data)
                normalized_data = [row + [''] * (max_cols - len(row)) for row in table_data]
                
                # Identify headers (first row or cells in <th> tags)
                headers_row = None
                if len(normalized_data) > 1:
                    first_row = normalized_data[0]
                    # Check if first row contains headers (no amounts, contains fee keywords)
                    if (not any(re.search(self.amount_pattern, cell) for cell in first_row) and
                        any(keyword in ' '.join(first_row).lower() for keyword in self.fee_keywords)):
                        headers_row = first_row
                        normalized_data = normalized_data[1:]  # Remove header row from data
                
                # Identify column headers (first column might be headers)
                headers_col = None
                if normalized_data and all(len(row) > 1 for row in normalized_data):
                    first_col = [row[0] for row in normalized_data]
                    # Check if first column contains headers (no amounts, contains fee keywords)
                    if (not any(re.search(self.amount_pattern, cell) for cell in first_col) and
                        any(keyword in ' '.join(first_col).lower() for keyword in self.fee_keywords)):
                        headers_col = first_col
                        # Remove header column from data
                        normalized_data = [row[1:] for row in normalized_data]
                
                # Calculate confidence score
                confidence = self._calculate_table_confidence(normalized_data, caption)
                
                # Create ExtractedTable object
                extracted_table = ExtractedTable(
                    data=normalized_data,
                    headers_row=headers_row,
                    headers_col=headers_col,
                    caption=caption,
                    confidence=confidence,
                    extraction_method="traditional_table"
                )
                
                extracted_tables.append(extracted_table)
                
            except Exception as e:
                logger.warning(f"Error processing table {table_idx}: {e}")
                continue
        
        return extracted_tables

    def _extract_div_tables(self, soup: BeautifulSoup) -> List[ExtractedTable]:
        """
        Extract tables from div-based structures.
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        extracted_tables = []
        
        # Look for div elements with table-like class names
        potential_tables = []
        for pattern in self.table_class_patterns:
            for div in soup.find_all('div', class_=re.compile(pattern)):
                potential_tables.append(div)
        
        # Process each potential table
        for table_idx, div in enumerate(potential_tables):
            try:
                # Look for row elements
                row_elements = div.find_all('div', class_=re.compile(r'(?:^|\s)row(?:\s|$)'))
                
                if not row_elements:
                    # Try to find other div children that might represent rows
                    row_elements = div.find_all('div', recursive=False)
                
                if not row_elements or len(row_elements) < 2:
                    continue
                
                # Extract data from rows
                table_data = []
                for row in row_elements:
                    # Look for cell elements
                    cell_elements = row.find_all('div', class_=re.compile(r'(?:^|\s)(?:cell|col)(?:\s|$)'))
                    
                    if not cell_elements:
                        # Try to find other div children that might represent cells
                        cell_elements = row.find_all('div', recursive=False)
                    
                    if not cell_elements:
                        continue
                    
                    # Extract text from cells
                    row_data = [cell.get_text(strip=True) for cell in cell_elements]
                    if row_data:
                        table_data.append(row_data)
                
                if not table_data or len(table_data) < 2:
                    continue
                
                # Normalize table (make all rows the same length)
                max_cols = max(len(row) for row in table_data)
                normalized_data = [row + [''] * (max_cols - len(row)) for row in table_data]
                
                # Try to identify headers (first row)
                headers_row = None
                if len(normalized_data) > 1:
                    first_row = normalized_data[0]
                    # Check if first row contains headers (no amounts, contains fee keywords)
                    if (not any(re.search(self.amount_pattern, cell) for cell in first_row) and
                        any(keyword in ' '.join(first_row).lower() for keyword in self.fee_keywords)):
                        headers_row = first_row
                        normalized_data = normalized_data[1:]  # Remove header row from data
                
                # Calculate confidence score
                confidence = self._calculate_table_confidence(normalized_data)
                
                # Create ExtractedTable object
                extracted_table = ExtractedTable(
                    data=normalized_data,
                    headers_row=headers_row,
                    confidence=confidence,
                    extraction_method="div_table"
                )
                
                extracted_tables.append(extracted_table)
                
            except Exception as e:
                logger.warning(f"Error processing div table {table_idx}: {e}")
                continue
        
        return extracted_tables

    def _extract_list_tables(self, soup: BeautifulSoup) -> List[ExtractedTable]:
        """
        Extract tables from list-based structures (ul/li).
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        extracted_tables = []
        
        # Find lists that might contain fee information
        lists = soup.find_all(['ul', 'ol'])
        
        for list_idx, list_elem in enumerate(lists):
            try:
                # Check if list contains fee-related keywords
                list_text = list_elem.get_text().lower()
                if not any(keyword in list_text for keyword in self.fee_keywords):
                    continue
                
                # Extract list items
                items = list_elem.find_all('li')
                if len(items) < 3:  # Need at least a few items to be a meaningful table
                    continue
                
                # Process list items
                table_data = []
                
                for item in items:
                    item_text = item.get_text(strip=True)
                    
                    # Try to split item into label and value
                    if ':' in item_text:
                        label, value = item_text.split(':', 1)
                        table_data.append([label.strip(), value.strip()])
                    elif '-' in item_text and not item_text.startswith('-'):
                        label, value = item_text.split('-', 1)
                        table_data.append([label.strip(), value.strip()])
                    elif re.search(self.amount_pattern, item_text):
                        # Try to extract label and amount
                        amount_match = re.search(self.amount_pattern, item_text)
                        if amount_match:
                            amount = amount_match.group(0)
                            label = item_text[:amount_match.start()].strip()
                            if label:
                                table_data.append([label, amount])
                            else:
                                table_data.append([item_text])
                    else:
                        table_data.append([item_text])
                
                if not table_data:
                    continue
                
                # Calculate confidence score
                confidence = self._calculate_table_confidence(table_data)
                
                # Create ExtractedTable object
                extracted_table = ExtractedTable(
                    data=table_data,
                    confidence=confidence,
                    extraction_method="list_table"
                )
                
                extracted_tables.append(extracted_table)
                
            except Exception as e:
                logger.warning(f"Error processing list table {list_idx}: {e}")
                continue
        
        return extracted_tables

    def _extract_grid_tables(self, soup: BeautifulSoup) -> List[ExtractedTable]:
        """
        Extract tables from grid-based layouts (CSS Grid or Flexbox).
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        extracted_tables = []
        
        # Find elements with grid-related styles
        grid_containers = []
        
        # Look for elements with grid-related attributes in style
        for elem in soup.find_all(style=True):
            style = elem.get('style', '')
            if any(attr in style for attr in self.grid_attributes):
                grid_containers.append(elem)
        
        # Look for elements with grid-related classes
        grid_classes = ['grid', 'flex', 'row', 'container']
        for cls in grid_classes:
            for elem in soup.find_all(class_=re.compile(f'(?:^|\\s){cls}(?:\\s|$)')):
                if elem not in grid_containers:
                    grid_containers.append(elem)
        
        # Process each potential grid container
        for grid_idx, container in enumerate(grid_containers):
            try:
                # Check if container contains fee-related keywords
                container_text = container.get_text().lower()
                if not any(keyword in container_text for keyword in self.fee_keywords):
                    continue
                
                # Get all direct children
                children = container.find_all(recursive=False)
                if len(children) < 4:  # Need at least a few items to be a meaningful grid
                    continue
                
                # Estimate number of columns
                num_cols = 2  # Default to 2 columns
                
                # Check for grid-template-columns in style
                if container.get('style'):
                    style = container.get('style')
                    if 'grid-template-columns' in style:
                        # Count the number of values in grid-template-columns
                        col_values = re.findall(r'[\w\d%]+', style.split('grid-template-columns')[1].split(';')[0])
                        if col_values:
                            num_cols = len(col_values)
                
                # Organize children into rows and columns
                table_data = []
                row_data = []
                
                for i, child in enumerate(children):
                    cell_text = child.get_text(strip=True)
                    row_data.append(cell_text)
                    
                    # Start a new row after num_cols cells
                    if (i + 1) % num_cols == 0:
                        table_data.append(row_data)
                        row_data = []
                
                # Add any remaining cells
                if row_data:
                    table_data.append(row_data)
                
                if not table_data:
                    continue
                
                # Normalize table (make all rows the same length)
                max_cols = max(len(row) for row in table_data)
                normalized_data = [row + [''] * (max_cols - len(row)) for row in table_data]
                
                # Try to identify headers (first row)
                headers_row = None
                if len(normalized_data) > 1:
                    first_row = normalized_data[0]
                    # Check if first row contains headers (no amounts, contains fee keywords)
                    if (not any(re.search(self.amount_pattern, cell) for cell in first_row) and
                        any(keyword in ' '.join(first_row).lower() for keyword in self.fee_keywords)):
                        headers_row = first_row
                        normalized_data = normalized_data[1:]  # Remove header row from data
                
                # Calculate confidence score
                confidence = self._calculate_table_confidence(normalized_data)
                
                # Create ExtractedTable object
                extracted_table = ExtractedTable(
                    data=normalized_data,
                    headers_row=headers_row,
                    confidence=confidence,
                    extraction_method="grid_table"
                )
                
                extracted_tables.append(extracted_table)
                
            except Exception as e:
                logger.warning(f"Error processing grid table {grid_idx}: {e}")
                continue
        
        return extracted_tables

    def _extract_paragraph_tables(self, soup: BeautifulSoup) -> List[ExtractedTable]:
        """
        Extract tables from structured paragraphs.
        
        Args:
            soup (BeautifulSoup): Parsed HTML content
            
        Returns:
            List[ExtractedTable]: List of extracted tables
        """
        extracted_tables = []
        
        # Find paragraphs that might contain fee information
        paragraphs = soup.find_all('p')
        
        for para_idx, para in enumerate(paragraphs):
            try:
                # Check if paragraph contains fee-related keywords
                para_text = para.get_text().lower()
                if not any(keyword in para_text for keyword in self.fee_keywords):
                    continue
                
                # Check if paragraph contains amounts
                if not re.search(self.amount_pattern, para_text):
                    continue
                
                # Try to extract structured data from paragraph
                table_data = []
                
                # Split by common separators
                if ';' in para_text:
                    # Split by semicolons
                    items = para_text.split(';')
                    for item in items:
                        item = item.strip()
                        if not item:
                            continue
                        
                        # Try to split item into label and value
                        if ':' in item:
                            label, value = item.split(':', 1)
                            table_data.append([label.strip(), value.strip()])
                        elif '-' in item and not item.start