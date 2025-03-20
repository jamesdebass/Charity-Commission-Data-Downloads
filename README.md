# Charity Financial Health Analysis

This system analyzes charity financial data to assess financial health and identify potential risks. It calculates key financial ratios and assigns risk scores based on various financial indicators.

## Installation

1. Ensure you have Python 3.7+ installed
2. Install required packages:
   ```bash
   pip install streamlit pandas requests openpyxl numpy
   ```
3. Set up your Charity Commission API keys:
   - Copy `config.py.template` to `config.py`
   - Add your API keys to `config.py`:
     ```python
     PRIMARY_API_KEY = "your-primary-key"
     SECONDARY_API_KEY = "your-secondary-key"
     ```

## Usage

1. Run the Streamlit application:
   ```bash
   streamlit run charity_data_extractor.py
   ```

2. Use the interface to:
   - Enter charity numbers directly or upload a file
   - Select data to include (Basic Details, Financial Information, Classifications, Risk Analysis)
   - Click "Extract Data" to process
   - View risk analysis summary and download Excel report

3. Input File Formats:
   - TXT file: One charity number per line
   - CSV file: First column must contain charity numbers

## Financial Ratios

The system calculates the following financial ratios:

### 1. Current Ratio (Liquidity)
- **Formula**: Current Assets / Current Liabilities
- **Purpose**: Measures a charity's ability to pay short-term obligations
- **Interpretation**: 
  - Ratio < 1.0: Potential liquidity issues
  - Ratio ≥ 1.0: Adequate liquid assets to cover short-term liabilities

### 2. Financial Stability Ratio
- **Formula**: Long-term Investments / Total Liabilities
- **Purpose**: Assesses long-term financial stability
- **Interpretation**: Higher ratio indicates better long-term financial security

### 3. Net Asset Position
- **Formula**: (Own Use Assets + Long Term Investments + Other Assets) - Total Liabilities
- **Purpose**: Evaluates overall financial position
- **Interpretation**: Negative value indicates potential financial distress

### 4. Program Efficiency
- **Formula**: Expenditure on Charitable Activities / Total Expenditure
- **Purpose**: Measures how much of the charity's spending goes to its charitable mission
- **Interpretation**: 
  - Ratio < 65%: Low program efficiency
  - Ratio ≥ 65%: Acceptable program efficiency

### 5. Fundraising Efficiency
- **Formula**: Fundraising Costs / Donation Income
- **Purpose**: Evaluates cost-effectiveness of fundraising activities
- **Interpretation**: Lower ratio indicates more efficient fundraising

### 6. Income Retention
- **Formula**: (Total Income - Total Expenditure) / Total Income
- **Purpose**: Measures financial sustainability
- **Interpretation**: 
  - Negative value: Spending exceeds income
  - Positive value: Operating surplus

## Risk Assessment

The risk assessment system assigns points based on various risk factors:

### Risk Factors (2 points each):
1. Current Ratio < 1.0
2. Negative Net Asset Position
3. Significant negative income retention (< -10%)
4. Consistent decline in income over multiple years

### Risk Factors (1 point each):
1. Negative pension fund position
2. Low program efficiency (< 65%)
3. Expenditure exceeding income in any year

### Risk Level Classification:
- **High Risk**: 6 or more points
- **Medium Risk**: 3-5 points
- **Low Risk**: 0-2 points

## Data Analysis Features

1. **Historical Trend Analysis**
   - Analyzes up to 5 years of financial history
   - Identifies consistent income decline patterns
   - Monitors expenditure vs income trends

2. **Financial Health Metrics**
   - Calculates and displays all financial ratios
   - Provides risk scores and risk factors
   - Summarizes overall financial health

3. **Reporting**
   - Risk level distribution summary
   - Detailed view of high-risk charities
   - Comprehensive Excel export with all metrics

## Data Quality Handling

The system includes robust error handling for:
- Missing financial data
- Invalid numeric values
- Division by zero scenarios
- Date parsing and sorting

All calculations are performed with proper type conversion and error checking to ensure reliable results even with incomplete or inconsistent data.
