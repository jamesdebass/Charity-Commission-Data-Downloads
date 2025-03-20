# Charity Commission Data Extractor

A Streamlit application that extracts data from the Charity Commission API and exports it to Excel.

## Overview

This application allows you to:

1. Input a list of charity registration numbers (either directly or via a file upload)
2. Extract the following data from the Charity Commission API:
   - Basic charity details (name, registration number, contact info)
   - Financial information (income, expenditure, assets)
   - Classification data (what they do, who they help, how they operate)
3. Export the data to an Excel file with separate sheets for each data type

## Installation

1. Ensure you have Python 3.8 or higher installed
2. Clone this repository or download the files
3. Install the required dependencies:

```bash
pip install -r requirements.txt
```

## Usage

1. Run the Streamlit application:

```bash
streamlit run charity_data_extractor.py
```

2. The application will open in your default web browser
3. Input charity registration numbers using one of the following methods:
   - Enter numbers directly in the text area (one per line)
   - Upload a text file with charity numbers (one per line)
4. Select which types of data you want to extract
5. Click "Extract Data" to start the process
6. Once processing is complete, you can:
   - View a summary of the extracted data
   - Preview the data in the browser
   - Download the data as an Excel file

## API Information

This application uses the Charity Commission API to extract data. The API endpoints used are:

- `charitydetails/{reg_number}/{suffix}` - Basic charity details
- `charityfinancialhistory/{reg_number}/{suffix}` - Financial information
- `charityassetsliabilities/{reg_number}/{suffix}` - Assets and liabilities
- `charitywhowhathow/{reg_number}/{suffix}` - Classification data

### API Configuration

The application uses API keys stored in `config.py`. A template for this file is provided as `config.py.template`. To set up:

1. Copy `config.py.template` to `config.py`
2. Add your API keys to `config.py`:
   ```python
   # API Configuration
   PRIMARY_API_KEY = "your_primary_key_here"
   SECONDARY_API_KEY = "your_secondary_key_here"
   ```

The application will use the primary key by default. You can switch to the secondary key using the checkbox in the "API Configuration" section of the application. This is useful if you need to handle API rate limits or if one key becomes temporarily unavailable.

Note: `config.py` is included in `.gitignore` to prevent accidentally committing your API keys to version control.

## Notes

- The application includes a small delay between API requests to avoid rate limiting
- For large numbers of charities, the extraction process may take some time
- The Excel file includes separate sheets for each data type
- If you encounter API errors, check that:
  - Your API key is correct
  - The charity registration numbers are valid
  - You haven't exceeded API rate limits

## Data Structure

The Excel file contains the following sheets:

### Basic Details
- Charity Number
- Organization Number
- Charity Name
- Registration Status
- Registration Date
- Address
- Phone
- Email
- Website

### Financial Information
- Charity Number
- Financial Period End Date
- Income
- Expenditure
- Income from Donations
- Income from Charitable Activities
- Income from Investments
- Income from Other Trading
- Income from Other
- Total Income
- Expenditure on Charitable Activities
- Expenditure on Raising Funds
- Expenditure on Other
- Total Expenditure
- Assets Own Use
- Long Term Investments
- Other Assets
- Total Liabilities
- Pension Fund Assets/Liabilities

### Classifications
- Charity Number
- Classification Type
- Classification Description
