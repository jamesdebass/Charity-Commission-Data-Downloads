import streamlit as st
import requests
import pandas as pd
import io
import time
from datetime import datetime

st.set_page_config(page_title="Charity Commission Data Extractor", layout="wide")

# Title and description great
st.title("Charity Commission Data Extractor")
st.markdown("""
This application extracts data from the Charity Commission API for a list of charities and exports it to Excel.
""")

from config import PRIMARY_API_KEY, SECONDARY_API_KEY

# API configuration
API_BASE_URL = "https://api.charitycommission.gov.uk/register/api/"

# Function to make API requests
def make_api_request(endpoint, params=None, headers=None):
    """Make a request to the Charity Commission API."""
    url = f"{API_BASE_URL}{endpoint}"
    
    # Use default headers if none provided
    if headers is None:
        headers = {}
        # Try primary key first, fall back to secondary if specified
        api_key = st.session_state.get('use_secondary_key', False)
        headers['Ocp-Apim-Subscription-Key'] = SECONDARY_API_KEY if api_key else PRIMARY_API_KEY
    
    try:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()  # Raise an exception for HTTP errors
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"API request error: {str(e)}")
        return None

# Function to get basic charity details
def get_charity_details(reg_number, suffix="0"):
    """Get basic details for a charity."""
    endpoint = f"charitydetails/{reg_number}/{suffix}"
    return make_api_request(endpoint)

# Function to get financial information
def get_charity_financial(reg_number, suffix="0"):
    """Get financial information for a charity."""
    endpoint = f"charityfinancialhistory/{reg_number}/{suffix}"
    return make_api_request(endpoint)

# Function to get assets and liabilities
def get_charity_assets(reg_number, suffix="0"):
    """Get assets and liabilities for a charity."""
    endpoint = f"charityassetsliabilities/{reg_number}/{suffix}"
    return make_api_request(endpoint)

# Function to get classification data
def get_charity_classification(reg_number, suffix="0"):
    """Get classification data for a charity."""
    endpoint = f"charitywhowhathow/{reg_number}/{suffix}"
    return make_api_request(endpoint)

# Function to process charity data
def process_charity_data(reg_numbers):
    """Process data for a list of charity registration numbers."""
    # Initialize list to store charity data
    charity_data = []
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for i, reg_number in enumerate(reg_numbers):
        # Update progress
        progress = (i + 1) / len(reg_numbers)
        progress_bar.progress(progress)
        status_text.text(f"Processing charity {i+1} of {len(reg_numbers)}: {reg_number}")
        
        # Initialize charity record
        charity_record = {}
        
        # Get basic details
        details = get_charity_details(reg_number)
        if details:
            charity_record.update({
                'Charity Number': details.get('reg_charity_number'),
                'Organization Number': details.get('organisation_number'),
                'Charity Name': details.get('charity_name'),
                'Registration Status': details.get('reg_status'),
                'Registration Date': details.get('date_of_registration'),
                'Address': f"{details.get('address_line_one', '')} {details.get('address_line_two', '')} {details.get('address_post_code', '')}",
                'Phone': details.get('phone'),
                'Email': details.get('email'),
                'Website': details.get('web')
            })
        
        # Get classification data
        classifications = get_charity_classification(reg_number)
        if classifications:
            # Group classifications by type
            class_dict = {}
            for classification in classifications:
                class_type = classification.get('classification_type', '')
                class_desc = classification.get('classification_desc', '')
                if class_type not in class_dict:
                    class_dict[class_type] = []
                class_dict[class_type].append(class_desc)
            
            # Add classifications to charity record
            for class_type, descriptions in class_dict.items():
                charity_record[f'Classification - {class_type}'] = '; '.join(descriptions)
        
        # Get financial information and assets
        financials = get_charity_financial(reg_number)
        assets = get_charity_assets(reg_number)
        
        # Process financial data by year
        if financials:
            # Sort financials by date
            financials.sort(key=lambda x: x.get('financial_period_end_date', ''), reverse=True)
            
            # Process each financial year
            for idx, financial in enumerate(financials):
                year_suffix = f" - Year {idx + 1}"
                period_end_date = financial.get('financial_period_end_date', '')
                
                if period_end_date:
                    charity_record.update({
                        f'Financial Period End Date{year_suffix}': period_end_date,
                        f'Income{year_suffix}': financial.get('income'),
                        f'Expenditure{year_suffix}': financial.get('expenditure'),
                        f'Income from Donations{year_suffix}': financial.get('inc_donations_and_legacies'),
                        f'Income from Charitable Activities{year_suffix}': financial.get('inc_charitable_activities'),
                        f'Income from Investments{year_suffix}': financial.get('inc_investment'),
                        f'Income from Other Trading{year_suffix}': financial.get('inc_other_trading_activities'),
                        f'Income from Other{year_suffix}': financial.get('inc_other'),
                        f'Total Income{year_suffix}': financial.get('inc_total'),
                        f'Expenditure on Charitable Activities{year_suffix}': financial.get('exp_charitable_activities'),
                        f'Expenditure on Raising Funds{year_suffix}': financial.get('exp_raising_funds'),
                        f'Expenditure on Other{year_suffix}': financial.get('exp_other'),
                        f'Total Expenditure{year_suffix}': financial.get('exp_total')
                    })
                    
                    # Match assets data with financial period if available
                    if assets:
                        matching_asset = next(
                            (asset for asset in assets 
                             if asset.get('fin_period_end_date') == period_end_date),
                            None
                        )
                        if matching_asset:
                            charity_record.update({
                                f'Assets Own Use{year_suffix}': matching_asset.get('assets_own_use'),
                                f'Long Term Investments{year_suffix}': matching_asset.get('assets_long_term_investment'),
                                f'Other Assets{year_suffix}': matching_asset.get('assets_other_assets'),
                                f'Total Liabilities{year_suffix}': matching_asset.get('assets_total_liabilities'),
                                f'Pension Fund Assets/Liabilities{year_suffix}': matching_asset.get('defined_net_assets_pension')
                            })
        
        charity_data.append(charity_record)
        # Add a small delay to avoid rate limiting
        time.sleep(0.2)
    
    # Convert to dataframe
    df = pd.DataFrame(charity_data)
    
    # Reorder columns to group data logically
    # Start with basic details
    basic_cols = ['Charity Number', 'Organization Number', 'Charity Name', 'Registration Status', 
                 'Registration Date', 'Address', 'Phone', 'Email', 'Website']
    
    # Get classification columns
    class_cols = [col for col in df.columns if col.startswith('Classification')]
    
    # Get financial columns grouped by year
    financial_cols = []
    year_count = max([int(col.split('Year ')[-1]) for col in df.columns if ' - Year ' in col]) if any(' - Year ' in col for col in df.columns) else 0
    
    for year in range(1, year_count + 1):
        year_suffix = f" - Year {year}"
        financial_cols.extend([col for col in df.columns if col.endswith(year_suffix)])
    
    # Reorder columns
    df = df[basic_cols + class_cols + financial_cols]
    
    return df

def get_column_letter(n):
    """Convert column number to Excel column letter (A, B, C, ..., Z, AA, AB, etc.)"""
    result = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result

# Function to export data to Excel
def export_to_excel(df):
    """Export dataframe to an Excel file with proper formatting."""
    output = io.BytesIO()
    
    # Create a copy of the dataframe to avoid modifying the original
    df = df.copy()
    
    # Convert date columns to datetime and format as dd-mmm-yyyy
    date_columns = ['Registration Date'] + [col for col in df.columns if 'Period End Date' in col]
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%d-%b-%Y')
    
    # Create Excel writer
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # Write dataframe to Excel
        df.to_excel(writer, sheet_name='Charity Data', index=False)
        
        # Get the worksheet
        worksheet = writer.sheets['Charity Data']
        
        # Auto-adjust column widths and apply formatting
        for idx, col in enumerate(df.columns, start=1):  # Excel columns start at 1
            col_letter = get_column_letter(idx)
            
            # Get column width
            max_length = max(
                df[col].astype(str).apply(len).max(),  # max length of values
                len(str(col))  # length of column name
            )
            # Set column width (min 10, max 50)
            worksheet.column_dimensions[col_letter].width = max(min(max_length + 2, 50), 10)
            
            # Format Charity Number as text
            if col == 'Charity Number':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        cell.number_format = '@'  # Format as text
            
            # Apply number format to numeric columns
            elif any(keyword in col for keyword in ['Income', 'Expenditure', 'Assets', 'Liabilities', 'Pension']):
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:  # Only format cells with values
                        try:
                            cell.value = float(cell.value)  # Convert to float
                            cell.number_format = '#,##0'  # Use thousands separator
                        except (ValueError, TypeError):
                            pass  # Skip if value cannot be converted to float
        
        # Freeze panes to keep headers visible
        worksheet.freeze_panes = 'A2'
    
    output.seek(0)
    return output

# Main application
def main():
    # Initialize session state for API key selection
    if 'use_secondary_key' not in st.session_state:
        st.session_state.use_secondary_key = False
    
    # API Configuration
    st.header("API Configuration")
    st.session_state.use_secondary_key = st.checkbox(
        "Use Secondary API Key",
        value=st.session_state.use_secondary_key,
        help="Check this box to use the secondary API key instead of the primary key"
    )
    
    # Input section
    st.header("Input")
    
    # Option to input charity numbers directly or upload a file
    input_method = st.radio(
        "Choose input method:",
        ("Enter charity numbers", "Upload a file")
    )
    
    reg_numbers = []
    
    if input_method == "Enter charity numbers":
        charity_numbers_input = st.text_area(
            "Enter charity registration numbers (one per line):",
            value="1093166",
            height=150
        )
        if charity_numbers_input:
            reg_numbers = [num.strip() for num in charity_numbers_input.split('\n') if num.strip()]
    else:
        st.markdown("""
        ### File Format Requirements:
        - File must be CSV or TXT format
        - First column must contain the charity number
        - One charity per line
        - For CSV files, charity number must be the first column
        
        Example formats:
        ```
        # TXT file:
        1164021
        1098294
        
        # CSV file:
        charity_number,other_data
        1164021,notes
        1098294,more notes
        ```
        """)
        
        uploaded_file = st.file_uploader("Upload a file with charity registration numbers", type=["txt", "csv"])
        if uploaded_file:
            try:
                content = uploaded_file.read().decode("utf-8")
                if uploaded_file.name.endswith('.csv'):
                    # For CSV, read first column only
                    df = pd.read_csv(io.StringIO(content))
                    if len(df.columns) == 0:
                        st.error("CSV file appears to be empty")
                        return
                    # Get first column regardless of its name
                    first_col = df.iloc[:, 0]
                    reg_numbers = [str(num).strip() for num in first_col if str(num).strip()]
                else:
                    # For TXT, read one number per line
                    reg_numbers = [num.strip() for num in content.split('\n') if num.strip()]
                
                # Validate numbers
                invalid_numbers = [num for num in reg_numbers if not num.isdigit()]
                if invalid_numbers:
                    st.error(f"Invalid charity numbers found: {', '.join(invalid_numbers)}")
                    return
                
                if not reg_numbers:
                    st.error("No valid charity numbers found in file")
                    return
                
                st.success(f"Successfully loaded {len(reg_numbers)} charity numbers")
                
            except Exception as e:
                st.error(f"Error processing file: {str(e)}")
                return
    
    # Data selection
    st.header("Data Selection")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        include_basic = st.checkbox("Basic Details", value=True)
    with col2:
        include_financial = st.checkbox("Financial Information", value=True)
    with col3:
        include_classification = st.checkbox("Classifications", value=True)
    
    # Process button
    if st.button("Extract Data") and reg_numbers:
        st.header("Processing")
        
        # Display the number of charities to process
        st.write(f"Processing data for {len(reg_numbers)} charities...")
        
        # Process the data
        df = process_charity_data(reg_numbers)
        
        # Display summary
        st.header("Summary")
        st.write(f"Processed {len(df)} charities")
        
        # Export to Excel
        excel_data = export_to_excel(df)
        
        # Generate a timestamp for the filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"charity_data_{timestamp}.xlsx"
        
        # Download button
        st.download_button(
            label="Download Excel File",
            data=excel_data,
            file_name=filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
        # Display preview of the data
        st.header("Data Preview")
        st.dataframe(df.head())

if __name__ == "__main__":
    main()
