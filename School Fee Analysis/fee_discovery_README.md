# School Fee Discovery Module

This module is designed to discover and extract fee descriptors from school websites. It processes URLs from a CSV file, visits each school's fee page, and extracts fee-related information using pattern recognition and NLP techniques.

## Features

- **URL Processing**: Reads school URLs from a CSV file
- **Web Scraping**: Visits each school's fee page and extracts content
- **Content Type Handling**: Supports both HTML pages and PDF documents
- **Pattern Recognition**: Uses regex patterns and NLP techniques to identify fee descriptors
- **Flexible Schema**: Creates a structured JSON output that accommodates different fee structure formats
- **Error Handling**: Includes comprehensive error handling and logging
- **Batch Processing**: Processes multiple schools in batch with intermediate result saving

## Requirements

- Python 3.6+
- Required packages:
  - pandas
  - requests
  - beautifulsoup4
  - nltk
  - PyPDF2

## Installation

1. Clone the repository
2. Install the required packages:
   ```
   pip install pandas requests beautifulsoup4 nltk PyPDF2
   ```
3. Download NLTK data (the script will do this automatically on first run)

## Usage

### Basic Usage

```python
from fee_discovery import FeeDiscovery

# Initialize the discovery module
discovery = FeeDiscovery('successful_searches_20250527-163148.csv', 'output')

# Run the discovery process
discovery.run()
```

### Running the Test Script

```bash
python test_fee_discovery.py
```

This will:
1. Create a test subset of schools (first 5 by default)
2. Run the discovery process on this subset
3. Display the results

## Input Format

The module expects a CSV file with the following columns:
- `domain`: The domain of the school's website
- `school_name`: The name of the school
- `fees_url`: The URL where the school's fee information can be found

Example:
```
domain,school_name,fees_url
carletonhouse.co.uk,Carleton House Preparatory School,https://carletonhouse.co.uk/
cransleyschool.org.uk,Cransley School,https://cransleyschool.com/fees
```

## Output Format

The module generates a JSON file with the following structure:

```json
[
  {
    "domain": "example.org.uk",
    "school_name": "Example School",
    "fees_url": "https://example.org.uk/fees",
    "timestamp": "2025-06-10T15:30:45.123456",
    "fee_descriptors": [
      {
        "descriptor": "year 7-9 termly fee",
        "context": "Our year 7-9 termly fee is £5,000 per term, covering all tuition and basic materials."
      },
      {
        "descriptor": "boarding fees",
        "context": "Boarding fees are £12,000 per term, which includes accommodation, all meals, and evening activities."
      }
    ],
    "status": "success",
    "error": null
  }
]
```

### Output Fields

- **domain**: The domain of the school's website
- **school_name**: The name of the school
- **fees_url**: The URL where the fee information was found
- **timestamp**: When the processing occurred
- **fee_descriptors**: Array of extracted fee descriptors
  - **descriptor**: The extracted fee descriptor text
  - **context**: The surrounding text for context
- **status**: Processing status (success, no_descriptors_found, failed)
- **error**: Error message if processing failed

## Fee Descriptor Extraction

The module uses several techniques to extract fee descriptors:

1. **Pattern Matching**: Uses regular expressions to identify common fee descriptor patterns
2. **Keyword Detection**: Identifies sentences containing fee-related keywords
3. **Context Analysis**: Captures surrounding text to provide context for each descriptor

Common patterns detected include:
- Year group fees (e.g., "Year 7-9 termly fees")
- Boarding/day fees (e.g., "Weekly boarding fees")
- Term/annual fees (e.g., "Annual tuition cost")
- School section fees (e.g., "Junior school fees")

## Limitations and Future Improvements

- **PDF Handling**: Current PDF text extraction is basic and may not handle complex layouts
- **Table Recognition**: Does not currently extract structured data from tables
- **Currency Conversion**: Does not normalize different currency formats
- **Fee Categorization**: Does not categorize fees into types (tuition, boarding, etc.)

Future versions could include:
- Improved PDF handling with OCR capabilities
- Table structure recognition and extraction
- Currency normalization and conversion
- Fee categorization and classification
- Integration with a database for persistent storage