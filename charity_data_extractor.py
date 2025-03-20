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
    # Initialize dataframes for each data type
    basic_details_data = []
    financial_data = []
    classification_data = []
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for i, reg_number in enumerate(reg_numbers):
        # Update progress
        progress = (i + 1) / len(reg_numbers)
        progress_bar.progress(progress)
        status_text.text(f"Processing charity {i+1} of {len(reg_numbers)}: {reg_number}")
        
        # Get basic details
        details = get_charity_details(reg_number)
        if details:
            basic_details_data.append({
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
        
        # Get financial information
        financials = get_charity_financial(reg_number)
        if financials:
            for financial in financials:
                financial_data.append({
                    'Charity Number': reg_number,
                    'Financial Period End Date': financial.get('financial_period_end_date'),
                    'Income': financial.get('income'),
                    'Expenditure': financial.get('expenditure'),
                    'Income from Donations': financial.get('inc_donations_and_legacies'),
                    'Income from Charitable Activities': financial.get('inc_charitable_activities'),
                    'Income from Investments': financial.get('inc_investment'),
                    'Income from Other Trading': financial.get('inc_other_trading_activities'),
                    'Income from Other': financial.get('inc_other'),
                    'Total Income': financial.get('inc_total'),
                    'Expenditure on Charitable Activities': financial.get('exp_charitable_activities'),
                    'Expenditure on Raising Funds': financial.get('exp_raising_funds'),
                    'Expenditure on Other': financial.get('exp_other'),
                    'Total Expenditure': financial.get('exp_total')
                })
        
        # Get assets and liabilities
        assets = get_charity_assets(reg_number)
        if assets:
            for asset in assets:
                financial_data.append({
                    'Charity Number': reg_number,
                    'Financial Period End Date': asset.get('fin_period_end_date'),
                    'Assets Own Use': asset.get('assets_own_use'),
                    'Long Term Investments': asset.get('assets_long_term_investment'),
                    'Other Assets': asset.get('assets_other_assets'),
                    'Total Liabilities': asset.get('assets_total_liabilities'),
                    'Pension Fund Assets/Liabilities': asset.get('defined_net_assets_pension')
                })
        
        # Get classification data
        classifications = get_charity_classification(reg_number)
        if classifications:
            for classification in classifications:
                classification_data.append({
                    'Charity Number': reg_number,
                    'Classification Type': classification.get('classification_type'),
                    'Classification Description': classification.get('classification_desc')
                })
        
        # Add a small delay to avoid rate limiting
        time.sleep(0.2)
    
    # Convert to dataframes
    basic_df = pd.DataFrame(basic_details_data)
    financial_df = pd.DataFrame(financial_data)
    classification_df = pd.DataFrame(classification_data)
    
    return basic_df, financial_df, classification_df

# Function to export data to Excel
def export_to_excel(basic_df, financial_df, classification_df):
    """Export dataframes to an Excel file."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        basic_df.to_excel(writer, sheet_name='Basic Details', index=False)
        financial_df.to_excel(writer, sheet_name='Financial Information', index=False)
        classification_df.to_excel(writer, sheet_name='Classifications', index=False)
    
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
        basic_df, financial_df, classification_df = process_charity_data(reg_numbers)
        
        # Display summary
        st.header("Summary")
        st.write(f"Basic details: {len(basic_df)} records")
        st.write(f"Financial information: {len(financial_df)} records")
        st.write(f"Classifications: {len(classification_df)} records")
        
        # Export to Excel
        excel_data = export_to_excel(basic_df, financial_df, classification_df)
        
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
        
        if include_basic and not basic_df.empty:
            st.subheader("Basic Details")
            st.dataframe(basic_df.head())
        
        if include_financial and not financial_df.empty:
            st.subheader("Financial Information")
            st.dataframe(financial_df.head())
        
        if include_classification and not classification_df.empty:
            st.subheader("Classifications")
            st.dataframe(classification_df.head())

if __name__ == "__main__":
    main()
