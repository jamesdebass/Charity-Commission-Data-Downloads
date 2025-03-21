# Charity Commission Matcher

This application helps match school information to Charity Commission records by searching for charities based on proprietor names and verifying matches using additional data like postcodes and websites.

## Features

- Upload CSV files with school information
- Search for matching charities in the Charity Commission database
- Calculate confidence scores based on multiple matching criteria
- Filter and view detailed match information
- Export results to Excel or CSV

## Installation

1. Ensure you have Python 3.7+ installed
2. Install required packages:
   ```bash
   pip install -r requirements.txt
   ```
3. Set up your Charity Commission API keys:
   - Copy `config.py.template` to `config.py` if you haven't already
   - Add your API keys to `config.py`:
     ```python
     PRIMARY_API_KEY = "your-primary-key"
     SECONDARY_API_KEY = "your-secondary-key"
     ```

## Usage

1. Run the application:
   ```bash
   streamlit run charity_matcher.py
   ```
   Or use the provided batch file:
   ```bash
   run_charity_matcher.bat
   ```

2. Upload a CSV file with the following columns:
   - Proprietor Name (required) - Should match the charity name in the Charity Commission database
   - School Name (required)
   - Postcode (optional) - Helps improve matching accuracy
   - Website (optional) - Helps improve matching accuracy

   See `sample_schools.csv` for an example of the expected format.

3. Configure matching options:
   - "Exact matches only" - Only return exact name matches
   - "Minimum confidence threshold" - Set the minimum confidence score for matches

4. Click "Find Charity Matches" to process the data

5. View results:
   - Summary statistics
   - Detailed match information
   - Export options (Excel or CSV)

## Matching Logic

The application uses a sophisticated matching algorithm with the following components:

### Name Matching (40% of total score)
- Exact match: 100% confidence
- Normalized match (removing common words like "Limited", "Trust", etc.): 95% confidence
- Fuzzy matching using Levenshtein distance and token sorting

### Postcode Matching (25% of total score)
- Exact match: 100% confidence
- Outward code match (first part of postcode): 70% confidence
- Area code match (first 1-2 characters): 30% confidence

### Website Matching (20% of total score)
- Exact domain match: 100% confidence
- Partial domain match: 50% confidence

### Email Domain Matching (15% of total score)
- Email domain matches website domain: 100% confidence
- Organizational email (not common providers like gmail): 50% confidence

### Confidence Levels
- Confirmed Match (≥85%): High confidence
- Probable Match (70-84%): Medium confidence
- Possible Match (50-69%): Low confidence
- No Match (<50%): Insufficient confidence

## Troubleshooting

- **API Key Issues**: If you encounter API errors, check your API keys in `config.py`
- **Rate Limiting**: The application includes automatic rate limiting and will retry requests if needed
- **CSV Format**: Ensure your CSV file follows the expected format (see `sample_schools.csv`)
- **Missing Data**: The more data you provide (postcode, website), the more accurate the matching will be
