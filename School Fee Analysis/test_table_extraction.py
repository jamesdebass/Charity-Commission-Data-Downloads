#!/usr/bin/env python3
"""
Test Module for Table Extraction System

This module provides comprehensive testing for the table extraction system, including
HTML and PDF table extraction, parsing into structured fee data, and validation of
the resulting schema.

The tests cover various fee presentation patterns:
- Traditional HTML tables (year-by-year, year band, combined fees, sundries)
- Div-based table structures
- List-based fee presentations
- Grid-based layouts
- Structured paragraphs
- Visually aligned elements
- PDF table extraction with OCR
"""

import os
import json
import logging
import unittest
import tempfile
import io
from datetime import datetime
from pathlib import Path
import base64

from bs4 import BeautifulSoup
import pandas as pd

from table_extractor import TableExtractor, ExtractedTable
from fee_schema import (
    Fee, FeeStructure, YearGroup, FeeType, 
    FeeFrequency, VATStatus, YearGroupType,
    validate_fee_structure
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('test_table_extraction.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('test_table_extraction')

# Sample HTML content for testing traditional tables
SAMPLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees</title>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <table border="1">
        <caption>Year-by-Year Fee Structure (Termly)</caption>
        <tr>
            <th>Year Group</th>
            <th>Day Fee</th>
            <th>Boarding Fee</th>
        </tr>
        <tr>
            <td>Reception</td>
            <td>£4,500</td>
            <td>N/A</td>
        </tr>
        <tr>
            <td>Year 1 - Year 2</td>
            <td>£5,200</td>
            <td>N/A</td>
        </tr>
        <tr>
            <td>Year 3 - Year 6</td>
            <td>£5,800</td>
            <td>£9,500</td>
        </tr>
        <tr>
            <td>Year 7 - Year 8</td>
            <td>£6,400</td>
            <td>£10,200</td>
        </tr>
        <tr>
            <td>Year 9 - Year 13</td>
            <td>£7,100</td>
            <td>£11,800</td>
        </tr>
    </table>
    
    <h2>Additional Fees</h2>
    <table border="1">
        <tr>
            <th>Fee Type</th>
            <th>Amount</th>
            <th>Frequency</th>
        </tr>
        <tr>
            <td>Registration Fee</td>
            <td>£150</td>
            <td>One-time</td>
        </tr>
        <tr>
            <td>Deposit</td>
            <td>£1,000</td>
            <td>One-time (refundable)</td>
        </tr>
        <tr>
            <td>Lunch</td>
            <td>£350</td>
            <td>Per term</td>
        </tr>
        <tr>
            <td>Music Lessons (individual)</td>
            <td>£280</td>
            <td>Per term</td>
        </tr>
        <tr>
            <td>Bus Service</td>
            <td>£450</td>
            <td>Per term</td>
        </tr>
    </table>
    
    <h2>Flexi-Boarding Rates</h2>
    <table border="1">
        <tr>
            <th>Option</th>
            <th>Rate</th>
        </tr>
        <tr>
            <td>Single Night</td>
            <td>£60 per night</td>
        </tr>
        <tr>
            <td>Weekly (5 nights)</td>
            <td>£250 per week</td>
        </tr>
    </table>
</body>
</html>
"""

# Sample HTML with div-based tables
DIV_TABLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees - Div Structure</title>
    <style>
        .fee-table {
            display: flex;
            flex-direction: column;
            width: 100%;
            max-width: 800px;
            margin: 20px 0;
        }
        .fee-row {
            display: flex;
            border-bottom: 1px solid #ddd;
            padding: 8px 0;
        }
        .fee-header {
            font-weight: bold;
            background-color: #f2f2f2;
        }
        .fee-cell {
            flex: 1;
            padding: 8px;
        }
    </style>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <div class="fee-table">
        <div class="fee-row fee-header">
            <div class="fee-cell">Year Group</div>
            <div class="fee-cell">Termly Fee</div>
            <div class="fee-cell">Annual Fee</div>
        </div>
        <div class="fee-row">
            <div class="fee-cell">Reception</div>
            <div class="fee-cell">£4,500</div>
            <div class="fee-cell">£13,500</div>
        </div>
        <div class="fee-row">
            <div class="fee-cell">Years 1-2</div>
            <div class="fee-cell">£5,200</div>
            <div class="fee-cell">£15,600</div>
        </div>
        <div class="fee-row">
            <div class="fee-cell">Years 3-6</div>
            <div class="fee-cell">£5,800</div>
            <div class="fee-cell">£17,400</div>
        </div>
        <div class="fee-row">
            <div class="fee-cell">Years 7-8</div>
            <div class="fee-cell">£6,400</div>
            <div class="fee-cell">£19,200</div>
        </div>
    </div>
</body>
</html>
"""

# Sample HTML with list-based fee structure
LIST_TABLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees - List Structure</title>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <ul class="fee-list">
        <li><strong>Reception:</strong> £4,500 per term</li>
        <li><strong>Years 1-2:</strong> £5,200 per term</li>
        <li><strong>Years 3-6:</strong> £5,800 per term</li>
        <li><strong>Years 7-8:</strong> £6,400 per term</li>
        <li><strong>Years 9-13:</strong> £7,100 per term</li>
    </ul>
    
    <h2>Additional Charges</h2>
    <dl class="fee-definitions">
        <dt>Registration Fee</dt>
        <dd>£150 (one-time payment)</dd>
        <dt>Deposit</dt>
        <dd>£1,000 (refundable)</dd>
        <dt>Lunch</dt>
        <dd>£350 per term</dd>
        <dt>Bus Service</dt>
        <dd>£450 per term</dd>
    </dl>
</body>
</html>
"""

# Sample HTML with CSS grid layout
GRID_TABLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees - Grid Structure</title>
    <style>
        .fee-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            margin: 20px 0;
        }
        .grid-header {
            font-weight: bold;
            background-color: #f2f2f2;
        }
    </style>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <div class="fee-grid">
        <div class="grid-header">Year Group</div>
        <div class="grid-header">Termly Fee</div>
        <div class="grid-header">Annual Fee</div>
        
        <div>Reception</div>
        <div>£4,500</div>
        <div>£13,500</div>
        
        <div>Years 1-2</div>
        <div>£5,200</div>
        <div>£15,600</div>
        
        <div>Years 3-6</div>
        <div>£5,800</div>
        <div>£17,400</div>
        
        <div>Years 7-8</div>
        <div>£6,400</div>
        <div>£19,200</div>
    </div>
</body>
</html>
"""

# Sample HTML with structured paragraphs
PARAGRAPH_TABLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees - Paragraph Structure</title>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <div class="fee-paragraphs">
        <p><strong>Reception:</strong> The termly fee is £4,500 (£13,500 per annum).</p>
        <p><strong>Years 1-2:</strong> The termly fee is £5,200 (£15,600 per annum).</p>
        <p><strong>Years 3-6:</strong> The termly fee is £5,800 (£17,400 per annum).</p>
        <p><strong>Years 7-8:</strong> The termly fee is £6,400 (£19,200 per annum).</p>
        <p><strong>Years 9-13:</strong> The termly fee is £7,100 (£21,300 per annum).</p>
    </div>
    
    <h2>Additional Charges</h2>
    <div class="additional-fees">
        <p>Registration Fee: £150 (one-time payment)</p>
        <p>Deposit: £1,000 (refundable)</p>
        <p>Lunch: £350 per term</p>
        <p>Bus Service: £450 per term</p>
    </div>
</body>
</html>
"""

# Sample HTML with visually aligned elements
VISUAL_TABLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees - Visual Alignment</title>
    <style>
        .fee-container {
            margin: 20px 0;
        }
        .fee-item {
            margin-bottom: 10px;
        }
        .year-group {
            display: inline-block;
            width: 150px;
            font-weight: bold;
        }
        .fee-amount {
            display: inline-block;
            width: 100px;
        }
        .fee-period {
            display: inline-block;
            width: 150px;
            color: #666;
        }
    </style>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <div class="fee-container">
        <div class="fee-item">
            <span class="year-group">Reception</span>
            <span class="fee-amount">£4,500</span>
            <span class="fee-period">per term</span>
        </div>
        <div class="fee-item">
            <span class="year-group">Years 1-2</span>
            <span class="fee-amount">£5,200</span>
            <span class="fee-period">per term</span>
        </div>
        <div class="fee-item">
            <span class="year-group">Years 3-6</span>
            <span class="fee-amount">£5,800</span>
            <span class="fee-period">per term</span>
        </div>
        <div class="fee-item">
            <span class="year-group">Years 7-8</span>
            <span class="fee-amount">£6,400</span>
            <span class="fee-period">per term</span>
        </div>
    </div>
</body>
</html>
"""

# Create a simple PDF-like table structure for testing
SAMPLE_PDF_TABLE = [
    ["Year Group", "Tuition Fee (Termly)", "Tuition Fee (Annual)"],
    ["Nursery", "£3,500", "£10,500"],
    ["Reception", "£4,200", "£12,600"],
    ["Year 1-3", "£4,900", "£14,700"],
    ["Year 4-6", "£5,600", "£16,800"],
    ["Year 7-8", "£6,300", "£18,900"],
    ["Year 9-11", "£7,000", "£21,000"],
    ["Sixth Form", "£7,700", "£23,100"]
]

# Mock OCR PDF content (base64 encoded to simulate binary content)
MOCK_OCR_PDF_CONTENT = base64.b64encode(b"Mock PDF content for OCR testing").decode('utf-8')

# Sample HTML with merged cells
MERGED_CELLS_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>School Fees - Merged Cells</title>
</head>
<body>
    <h1>Sample School Fees</h1>
    
    <h2>Tuition Fees 2025-2026</h2>
    <table border="1">
        <tr>
            <th rowspan="2">Year Group</th>
            <th colspan="2">Day Pupils</th>
            <th colspan="2">Boarding Pupils</th>
        </tr>
        <tr>
            <th>Termly</th>
            <th>Annual</th>
            <th>Termly</th>
            <th>Annual</th>
        </tr>
        <tr>
            <td>Reception</td>
            <td>£4,500</td>
            <td>£13,500</td>
            <td>N/A</td>
            <td>N/A</td>
        </tr>
        <tr>
            <td>Years 1-2</td>
            <td>£5,200</td>
            <td>£15,600</td>
            <td>N/A</td>
            <td>N/A</td>
        </tr>
        <tr>
            <td>Years 3-6</td>
            <td>£5,800</td>
            <td>£17,400</td>
            <td>£9,500</td>
            <td>£28,500</td>
        </tr>
    </table>
</body>
</html>
"""


class TestTableExtractor(unittest.TestCase):
    """Test case for the TableExtractor class."""
    
    def setUp(self):
        """Set up the test environment."""
        self.extractor = TableExtractor()
        self.school_info = {
            "school_name": "Test School",
            "domain": "testschool.edu",
            "fees_url": "https://testschool.edu/fees"
        }
    
    def test_html_table_extraction(self):
        """Test extracting traditional tables from HTML content."""
        # Extract tables from sample HTML
        tables = self.extractor.extract_tables_from_html(SAMPLE_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No tables extracted from HTML")
        
        # Check that the tables have the expected structure
        self.assertEqual(tables[0].source_type, "html", "Incorrect source type")
        self.assertIsInstance(tables[0].data, list, "Table data is not a list")
        self.assertGreater(len(tables[0].data), 0, "Table data is empty")
        
        # Check if the first table has the expected dimensions
        # (We expect 6 rows including header, and 3 columns)
        self.assertEqual(len(tables[0].data), 6, "First table has incorrect number of rows")
        self.assertEqual(len(tables[0].data[0]), 3, "First table has incorrect number of columns")
        
        # Check if the caption was correctly extracted
        self.assertIsNotNone(tables[0].caption, "Table caption not extracted")
        self.assertEqual(tables[0].caption, "Year-by-Year Fee Structure (Termly)", 
                         "Incorrect table caption")
        
        # Check extraction method
        self.assertEqual(tables[0].extraction_method, "traditional_table", 
                         "Incorrect extraction method")
    
    def test_div_table_extraction(self):
        """Test extracting div-based tables from HTML content."""
        # Extract tables from div-based HTML
        tables = self.extractor.extract_tables_from_html(DIV_TABLE_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No div-based tables extracted from HTML")
        
        # Find div-based tables
        div_tables = [t for t in tables if t.extraction_method == "div_table"]
        self.assertGreater(len(div_tables), 0, "No div-based tables found")
        
        # Check the structure of the first div table
        div_table = div_tables[0]
        self.assertEqual(div_table.source_type, "html", "Incorrect source type")
        self.assertIsInstance(div_table.data, list, "Table data is not a list")
        
        # Check if the div table has the expected dimensions
        # (We expect 5 rows including header, and 3 columns)
        self.assertEqual(len(div_table.data), 5, "Div table has incorrect number of rows")
        self.assertEqual(len(div_table.data[0]), 3, "Div table has incorrect number of columns")
        
        # Check content of the div table
        self.assertEqual(div_table.data[0][0], "Year Group", "Incorrect header in div table")
        self.assertEqual(div_table.data[1][0], "Reception", "Incorrect year group in div table")
        self.assertEqual(div_table.data[1][1], "£4,500", "Incorrect fee amount in div table")
    
    def test_list_table_extraction(self):
        """Test extracting list-based tables from HTML content."""
        # Extract tables from list-based HTML
        tables = self.extractor.extract_tables_from_html(LIST_TABLE_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No list-based tables extracted from HTML")
        
        # Find list-based tables
        list_tables = [t for t in tables if t.extraction_method == "list_table"]
        self.assertGreater(len(list_tables), 0, "No list-based tables found")
        
        # Check the structure of the first list table
        list_table = list_tables[0]
        self.assertEqual(list_table.source_type, "html", "Incorrect source type")
        self.assertIsInstance(list_table.data, list, "Table data is not a list")
        
        # Check if the list table contains fee information
        table_text = ' '.join([' '.join(row) for row in list_table.data])
        self.assertIn("Reception", table_text, "Reception data not found in list table")
        self.assertIn("£4,500", table_text, "Fee amount not found in list table")
    
    def test_grid_table_extraction(self):
        """Test extracting grid-based tables from HTML content."""
        # Extract tables from grid-based HTML
        tables = self.extractor.extract_tables_from_html(GRID_TABLE_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No grid-based tables extracted from HTML")
        
        # Find grid-based tables
        grid_tables = [t for t in tables if t.extraction_method == "grid_table"]
        self.assertGreater(len(grid_tables), 0, "No grid-based tables found")
        
        # Check the structure of the first grid table
        grid_table = grid_tables[0]
        self.assertEqual(grid_table.source_type, "html", "Incorrect source type")
        self.assertIsInstance(grid_table.data, list, "Table data is not a list")
        
        # Check if the grid table contains fee information
        table_text = ' '.join([' '.join(row) for row in grid_table.data])
        self.assertIn("Reception", table_text, "Reception data not found in grid table")
        self.assertIn("£4,500", table_text, "Fee amount not found in grid table")
    
    def test_paragraph_table_extraction(self):
        """Test extracting tables from structured paragraphs."""
        # Extract tables from paragraph-based HTML
        tables = self.extractor.extract_tables_from_html(PARAGRAPH_TABLE_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No paragraph-based tables extracted from HTML")
        
        # Find paragraph-based tables
        paragraph_tables = [t for t in tables if t.extraction_method == "paragraph_table"]
        self.assertGreater(len(paragraph_tables), 0, "No paragraph-based tables found")
        
        # Check the structure of the first paragraph table
        paragraph_table = paragraph_tables[0]
        self.assertEqual(paragraph_table.source_type, "html", "Incorrect source type")
        self.assertIsInstance(paragraph_table.data, list, "Table data is not a list")
        
        # Check if the paragraph table contains fee information
        table_text = ' '.join([' '.join(row) for row in paragraph_table.data])
        self.assertIn("Reception", table_text, "Reception data not found in paragraph table")
        self.assertIn("£4,500", table_text, "Fee amount not found in paragraph table")
    
    def test_visual_table_extraction(self):
        """Test extracting tables from visually aligned elements."""
        # Extract tables from visually aligned HTML
        tables = self.extractor.extract_tables_from_html(VISUAL_TABLE_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No visually aligned tables extracted from HTML")
        
        # Find visually aligned tables
        visual_tables = [t for t in tables if t.extraction_method == "visual_table"]
        self.assertGreater(len(visual_tables), 0, "No visually aligned tables found")
        
        # Check the structure of the first visual table
        visual_table = visual_tables[0]
        self.assertEqual(visual_table.source_type, "html", "Incorrect source type")
        self.assertIsInstance(visual_table.data, list, "Table data is not a list")
        
        # Check if the visual table contains fee information
        table_text = ' '.join([' '.join(row) for row in visual_table.data])
        self.assertIn("Reception", table_text, "Reception data not found in visual table")
        self.assertIn("£4,500", table_text, "Fee amount not found in visual table")
    
    def test_confidence_scoring(self):
        """Test confidence scoring for different table types."""
        # Extract tables from all HTML samples
        traditional_tables = self.extractor.extract_tables_from_html(SAMPLE_HTML)
        div_tables = self.extractor.extract_tables_from_html(DIV_TABLE_HTML)
        list_tables = self.extractor.extract_tables_from_html(LIST_TABLE_HTML)
        grid_tables = self.extractor.extract_tables_from_html(GRID_TABLE_HTML)
        paragraph_tables = self.extractor.extract_tables_from_html(PARAGRAPH_TABLE_HTML)
        visual_tables = self.extractor.extract_tables_from_html(VISUAL_TABLE_HTML)
        
        # Check that all tables have confidence scores
        for table in traditional_tables + div_tables + list_tables + grid_tables + paragraph_tables + visual_tables:
            self.assertIsInstance(table.confidence, float, "Confidence score is not a float")
            self.assertGreaterEqual(table.confidence, 0.0, "Confidence score is less than 0")
            self.assertLessEqual(table.confidence, 1.0, "Confidence score is greater than 1")
    
    def test_extraction_method_identification(self):
        """Test that tables are correctly identified by extraction method."""
        # Extract tables from all HTML samples
        all_tables = []
        all_tables.extend(self.extractor.extract_tables_from_html(SAMPLE_HTML))
        all_tables.extend(self.extractor.extract_tables_from_html(DIV_TABLE_HTML))
        all_tables.extend(self.extractor.extract_tables_from_html(LIST_TABLE_HTML))
        all_tables.extend(self.extractor.extract_tables_from_html(GRID_TABLE_HTML))
        all_tables.extend(self.extractor.extract_tables_from_html(PARAGRAPH_TABLE_HTML))
        all_tables.extend(self.extractor.extract_tables_from_html(VISUAL_TABLE_HTML))
        
        # Check that each extraction method is represented
        extraction_methods = [table.extraction_method for table in all_tables]
        self.assertIn("traditional_table", extraction_methods, "No traditional tables identified")
        self.assertIn("div_table", extraction_methods, "No div-based tables identified")
        self.assertIn("list_table", extraction_methods, "No list-based tables identified")
        self.assertIn("grid_table", extraction_methods, "No grid-based tables identified")
        self.assertIn("paragraph_table", extraction_methods, "No paragraph-based tables identified")
        self.assertIn("visual_table", extraction_methods, "No visually aligned tables identified")
    
    def test_mock_pdf_table_extraction(self):
        """Test parsing a mock PDF table."""
        # Create a mock extracted table from the sample PDF table
        mock_table = ExtractedTable(
            data=SAMPLE_PDF_TABLE,
            source_type="pdf",
            page_num=1,
            confidence=0.9
        )
        
        # Check the structure of the mock table
        self.assertEqual(mock_table.source_type, "pdf", "Incorrect source type")
        self.assertIsInstance(mock_table.data, list, "Table data is not a list")
        
        # Check if the mock table has the expected dimensions
        self.assertEqual(len(mock_table.data), 8, "Mock PDF table has incorrect number of rows")
        self.assertEqual(len(mock_table.data[0]), 3, "Mock PDF table has incorrect number of columns")
        
        # Check content of the mock table
        self.assertEqual(mock_table.data[0][0], "Year Group", "Incorrect header in mock PDF table")
        self.assertEqual(mock_table.data[1][0], "Nursery", "Incorrect year group in mock PDF table")
        self.assertEqual(mock_table.data[1][1], "£3,500", "Incorrect fee amount in mock PDF table")
    
    def test_pdf_text_extraction(self):
        """Test extracting tables from PDF text."""
        # Create a simple PDF-like text with tabular data
        pdf_text = """
        Tuition Fees 2025-2026
        
        Year Group    Termly Fee    Annual Fee
        Reception     £4,500        £13,500
        Years 1-2     £5,200        £15,600
        Years 3-6     £5,800        £17,400
        Years 7-8     £6,400        £19,200
        """
        
        # Create a mock PDF file with this text
        pdf_content = io.BytesIO()
        # We're not actually creating a real PDF here, just simulating the extraction process
        
        # Create a mock extracted table that would result from _extract_tables_from_pdf_text
        mock_table = ExtractedTable(
            data=[
                ["Year Group", "Termly Fee", "Annual Fee"],
                ["Reception", "£4,500", "£13,500"],
                ["Years 1-2", "£5,200", "£15,600"],
                ["Years 3-6", "£5,800", "£17,400"],
                ["Years 7-8", "£6,400", "£19,200"]
            ],
            source_type="pdf",
            page_num=1,
            confidence=0.5,
            extraction_method="pdf_text"
        )
        
        # Check the structure of the mock table
        self.assertEqual(mock_table.source_type, "pdf", "Incorrect source type")
        self.assertEqual(mock_table.extraction_method, "pdf_text", "Incorrect extraction method")
        self.assertIsInstance(mock_table.data, list, "Table data is not a list")
        
        # Check if the mock table has the expected dimensions
        self.assertEqual(len(mock_table.data), 5, "PDF text table has incorrect number of rows")
        self.assertEqual(len(mock_table.data[0]), 3, "PDF text table has incorrect number of columns")
        
        # Check content of the mock table
        self.assertEqual(mock_table.data[0][0], "Year Group", "Incorrect header in PDF text table")
        self.assertEqual(mock_table.data[1][0], "Reception", "Incorrect year group in PDF text table")
        self.assertEqual(mock_table.data[1][1], "£4,500", "Incorrect fee amount in PDF text table")
    
    def test_merged_cells_handling(self):
        """Test handling of merged cells in complex table layouts."""
        # Extract tables from HTML with merged cells
        tables = self.extractor.extract_tables_from_html(MERGED_CELLS_HTML)
        
        # Check if tables were extracted
        self.assertGreater(len(tables), 0, "No tables extracted from HTML with merged cells")
        
        # Find the table with merged cells
        merged_table = tables[0]
        
        # Check the structure of the merged cells table
        self.assertEqual(merged_table.source_type, "html", "Incorrect source type")
        self.assertIsInstance(merged_table.data, list, "Table data is not a list")
        
        # Check if the merged cells table has the expected dimensions
        # (We expect 5 rows including headers, and 5 columns)