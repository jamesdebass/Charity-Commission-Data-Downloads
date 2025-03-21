import streamlit as st
import pandas as pd
import numpy as np
import requests
import time
import io
import re
from datetime import datetime
from urllib.parse import urlparse
from fuzzywuzzy import fuzz

# Set page config
st.set_page_config(
    page_title="Charity Commission Matcher",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import API keys
from config import PRIMARY_API_KEY, SECONDARY_API_KEY

# API configuration
API_BASE_URL = "https://api.charitycommission.gov.uk/register/api/"

# Matching configuration
CONFIDENCE_THRESHOLDS = {
    "high": 85,
    "medium": 70,
    "low": 50
}

MATCHING_WEIGHTS = {
    "name": 0.40,
    "postcode": 0.25,
    "website": 0.20,
    "email": 0.15
}

# Initialize session state
if 'results' not in st.session_state:
    st.session_state.results = []

if 'use_secondary_key' not in st.session_state:
    st.session_state.use_secondary_key = False

# Utility functions
def normalize_name(name):
    """Normalize a name for comparison."""
    if not name:
        return ""
    
    # Convert to lowercase
    normalized = name.lower()
    
    # Remove common suffixes
    common_suffixes = [
        r'\blimited\b', r'\bltd\b', r'\btrust\b', r'\bfoundation\b',
        r'\bschool\b', r'\beducational\b', r'\bcharity\b'
    ]
    
    for suffix in common_suffixes:
        normalized = re.sub(suffix, '', normalized)
    
    # Remove punctuation and extra whitespace
    normalized = re.sub(r'[^\w\s]', ' ', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    
    return normalized

def normalize_postcode(postcode):
    """Normalize a postcode for comparison."""
    if not postcode:
        return ""
    
    # Remove spaces and convert to uppercase
    return postcode.upper().replace(' ', '')

def normalize_url(url):
    """Normalize a URL for comparison."""
    if not url:
        return ""
    
    # Add http:// if missing
    if not url.startswith(('http://', 'https://')):
        url = 'http://' + url
    
    # Extract domain
    parsed = urlparse(url.lower())
    domain = parsed.netloc
    
    # Remove www.
    if domain.startswith('www.'):
        domain = domain[4:]
    
    return domain

# API functions
def make_api_request(endpoint, params=None, retry_count=0, max_retries=3):
    """Make a request to the Charity Commission API with retry logic."""
    url = f"{API_BASE_URL}{endpoint}"
    
    # Use default headers if none provided
    headers = {}
    # Try primary key first, fall back to secondary if specified
    api_key = st.session_state.get('use_secondary_key', False)
    headers['Ocp-Apim-Subscription-Key'] = SECONDARY_API_KEY if api_key else PRIMARY_API_KEY
    
    try:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()  # Raise an exception for HTTP errors
        return response.json()
    except requests.exceptions.HTTPError as e:
        if response.status_code == 429:  # Too many requests
            st.warning("API rate limit reached. Waiting before retrying...")
            time.sleep(2)  # Wait before retrying
            return make_api_request(endpoint, params, retry_count, max_retries)
        elif response.status_code == 500:  # Internal Server Error
            if retry_count < max_retries:
                # Exponential backoff: wait longer with each retry
                wait_time = 2 ** retry_count
                st.warning(f"Server error (500). Retrying in {wait_time} seconds... (Attempt {retry_count + 1}/{max_retries})")
                time.sleep(wait_time)
                return make_api_request(endpoint, params, retry_count + 1, max_retries)
            else:
                st.error(f"Server error persisted after {max_retries} retries. Skipping this request.")
                return None
        elif response.status_code == 401:  # Unauthorized
            if not st.session_state.get('use_secondary_key', False):
                st.warning("Switching to secondary API key...")
                st.session_state.use_secondary_key = True
                return make_api_request(endpoint, params, retry_count, max_retries)
            else:
                st.error("Both API keys failed. Please check your API keys.")
                return None
        else:
            st.error(f"API request error: {str(e)}")
            return None
    except requests.exceptions.RequestException as e:
        if retry_count < max_retries:
            wait_time = 2 ** retry_count
            st.warning(f"Request error. Retrying in {wait_time} seconds... (Attempt {retry_count + 1}/{max_retries})")
            time.sleep(wait_time)
            return make_api_request(endpoint, params, retry_count + 1, max_retries)
        else:
            st.error(f"Request error persisted after {max_retries} retries: {str(e)}")
            return None

def search_charity_by_name(name):
    """Search for charities by name."""
    # URL encode the name to handle special characters
    import urllib.parse
    encoded_name = urllib.parse.quote(name)
    endpoint = f"searchCharityName/{encoded_name}"
    
    try:
        return make_api_request(endpoint)
    except Exception as e:
        st.error(f"Error searching for charity '{name}': {str(e)}")
        # Return empty list instead of None to avoid errors in calling code
        return []

def get_charity_details(reg_number, suffix="0"):
    """Get detailed information about a charity."""
    endpoint = f"charitydetails/{reg_number}/{suffix}"
    try:
        return make_api_request(endpoint) or {}
    except Exception as e:
        st.error(f"Error getting details for charity {reg_number}: {str(e)}")
        return {}

def get_charity_contact(reg_number, suffix="0"):
    """Get contact information for a charity."""
    endpoint = f"charitycontactinformation/{reg_number}/{suffix}"
    try:
        return make_api_request(endpoint) or {}
    except Exception as e:
        st.error(f"Error getting contact info for charity {reg_number}: {str(e)}")
        return {}

# Matching functions
def calculate_name_similarity(proprietor_name, charity_name):
    """Calculate similarity between proprietor name and charity name."""
    if not proprietor_name or not charity_name:
        return 0.0
    
    # Exact match
    if proprietor_name.lower() == charity_name.lower():
        return 1.0
    
    # Normalized match
    norm_proprietor = normalize_name(proprietor_name)
    norm_charity = normalize_name(charity_name)
    if norm_proprietor == norm_charity:
        return 0.95
    
    # Fuzzy matching
    ratio = fuzz.ratio(norm_proprietor, norm_charity) / 100
    token_sort_ratio = fuzz.token_sort_ratio(norm_proprietor, norm_charity) / 100
    
    return max(ratio, token_sort_ratio)

def calculate_postcode_similarity(input_postcode, charity_postcode):
    """Calculate similarity between postcodes."""
    if not input_postcode or not charity_postcode:
        return 0.0
    
    # Normalize postcodes
    input_pc = normalize_postcode(input_postcode)
    charity_pc = normalize_postcode(charity_postcode)
    
    # Exact match
    if input_pc == charity_pc:
        return 1.0
    
    # Outward code match (first part of postcode)
    input_outward = input_pc.split(input_pc[-3:])[0] if len(input_pc) >= 3 else input_pc
    charity_outward = charity_pc.split(charity_pc[-3:])[0] if len(charity_pc) >= 3 else charity_pc
    
    if input_outward == charity_outward:
        return 0.7
    
    # Area code match (first 1-2 characters)
    input_area = input_pc[:2] if len(input_pc) >= 2 else input_pc[:1]
    charity_area = charity_pc[:2] if len(charity_pc) >= 2 else charity_pc[:1]
    
    if input_area == charity_area:
        return 0.3
    
    return 0.0

def calculate_website_similarity(input_website, charity_website):
    """Calculate similarity between websites."""
    if not input_website or not charity_website:
        return 0.0
    
    # Normalize URLs
    input_domain = normalize_url(input_website)
    charity_domain = normalize_url(charity_website)
    
    # Exact domain match
    if input_domain == charity_domain:
        return 1.0
    
    # Partial domain match
    if input_domain in charity_domain or charity_domain in input_domain:
        return 0.5
    
    return 0.0

def calculate_email_similarity(input_website, charity_email):
    """Calculate similarity between website and email domain."""
    if not input_website or not charity_email:
        return 0.0
    
    # Extract domains
    website_domain = normalize_url(input_website)
    
    # Extract email domain
    email_parts = charity_email.lower().split('@')
    if len(email_parts) != 2:
        return 0.0
    
    email_domain = email_parts[1]
    
    # Domain match
    if website_domain == email_domain:
        return 1.0
    
    # Check if organizational email (not common providers)
    common_providers = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'aol.com', 'icloud.com']
    if email_domain not in common_providers:
        return 0.5
    
    return 0.0

def calculate_confidence_score(name_score, postcode_score, website_score, email_score):
    """Calculate overall confidence score."""
    # Weights for each component
    name_weight = MATCHING_WEIGHTS["name"]
    postcode_weight = MATCHING_WEIGHTS["postcode"]
    website_weight = MATCHING_WEIGHTS["website"]
    email_weight = MATCHING_WEIGHTS["email"]
    
    # Calculate weighted score
    composite_score = (
        name_score * name_weight +
        postcode_score * postcode_weight +
        website_score * website_weight +
        email_score * email_weight
    )
    
    # Convert to percentage
    return composite_score * 100

def find_charity_match(proprietor_name, school_name, postcode=None, website=None, exact_match_only=False):
    """Find the best charity match for a school."""
    # Initialize match result
    match = {
        "input_data": {
            "proprietor_name": proprietor_name,
            "school_name": school_name,
            "postcode": postcode,
            "website": website
        },
        "charity_number": None,
        "charity_name": None,
        "confidence_score": 0.0,
        "match_status": "No Match",
        "component_scores": {},
        "charity_details": {}
    }
    
    # Search for charities by proprietor name
    search_results = search_charity_by_name(proprietor_name)
    
    if not search_results:
        return match
    
    # Check for exact name match
    exact_matches = [
        charity for charity in search_results 
        if charity.get('charity_name', '').lower() == proprietor_name.lower()
    ]
    
    if len(exact_matches) == 1:
        # Single exact match found
        charity = exact_matches[0]
        charity_number = charity.get('reg_charity_number')
        
        # Get additional details
        details = get_charity_details(charity_number)
        contact = get_charity_contact(charity_number)
        
        match["charity_number"] = charity_number
        match["charity_name"] = charity.get('charity_name')
        match["confidence_score"] = 100.0
        match["match_status"] = "Confirmed"
        match["charity_details"] = {**charity, **details, **contact} if details else charity
        match["component_scores"] = {
            "name": 1.0,
            "postcode": 1.0 if details and details.get('address_post_code') == postcode else 0.0,
            "website": 1.0 if contact and contact.get('web') == website else 0.0,
            "email": 0.0  # No email comparison for exact matches
        }
        
        return match
    
    if exact_match_only:
        # User only wants exact matches
        return match
    
    # Apply matching logic to find best match
    best_match = None
    best_score = 0.0
    
    for charity in search_results:
        charity_number = charity.get('reg_charity_number')
        
        # Get additional details for scoring
        details = get_charity_details(charity_number)
        contact = get_charity_contact(charity_number)
        
        if not details:
            continue
        
        # Calculate component scores
        name_score = calculate_name_similarity(
            proprietor_name, 
            charity.get('charity_name', '')
        )
        
        postcode_score = calculate_postcode_similarity(
            postcode, 
            details.get('address_post_code', '')
        ) if postcode else 0.0
        
        website_score = calculate_website_similarity(
            website, 
            contact.get('web', '')
        ) if website and contact else 0.0
        
        email_score = calculate_email_similarity(
            website,
            contact.get('email', '')
        ) if website and contact and contact.get('email') else 0.0
        
        # Calculate composite score
        composite_score = calculate_confidence_score(
            name_score, postcode_score, website_score, email_score
        )
        
        # Track best match
        if composite_score > best_score:
            best_score = composite_score
            best_match = {
                'charity': charity,
                'details': details,
                'contact': contact,
                'score': composite_score,
                'component_scores': {
                    'name': name_score,
                    'postcode': postcode_score,
                    'website': website_score,
                    'email': email_score
                }
            }
    
    # Determine match status based on confidence score
    if best_match:
        if best_score >= CONFIDENCE_THRESHOLDS['high']:
            match_status = "Confirmed"
        elif best_score >= CONFIDENCE_THRESHOLDS['medium']:
            match_status = "Probable"
        elif best_score >= CONFIDENCE_THRESHOLDS['low']:
            match_status = "Possible"
        else:
            match_status = "No Match"
        
        # Update match with best result
        match["charity_number"] = best_match['charity'].get('reg_charity_number')
        match["charity_name"] = best_match['charity'].get('charity_name')
        match["confidence_score"] = best_score
        match["match_status"] = match_status
        match["component_scores"] = best_match['component_scores']
        match["charity_details"] = {
            **best_match['charity'], 
            **(best_match['details'] or {}), 
            **(best_match['contact'] or {})
        }
    
    return match

# CSV parsing function
def parse_csv_file(file_content):
    """Parse CSV file content into structured data."""
    try:
        df = pd.read_csv(io.StringIO(file_content))
        
        # Check if we have at least two columns
        if len(df.columns) < 2:
            raise ValueError("CSV must have at least two columns: Proprietor Name and School Name")
        
        # Rename columns if needed
        col_mapping = {
            0: 'proprietor_name',
            1: 'school_name',
            2: 'postcode',
            3: 'website'
        }
        
        # Apply column mapping for positional columns
        for pos, name in col_mapping.items():
            if pos < len(df.columns) and name not in df.columns:
                df = df.rename(columns={df.columns[pos]: name})
        
        # Ensure we have the minimum required columns
        if 'proprietor_name' not in df.columns or 'school_name' not in df.columns:
            raise ValueError("CSV must contain proprietor_name and school_name columns")
        
        # Add missing columns with None values
        for col in ['postcode', 'website']:
            if col not in df.columns:
                df[col] = None
        
        # Convert to list of dictionaries
        schools = []
        for _, row in df.iterrows():
            school = {
                'proprietor_name': row['proprietor_name'],
                'school_name': row['school_name'],
                'postcode': row['postcode'] if pd.notna(row['postcode']) else None,
                'website': row['website'] if pd.notna(row['website']) else None
            }
            schools.append(school)
        
        return schools
    except Exception as e:
        raise ValueError(f"Error parsing CSV: {str(e)}")

# UI Components
def render_confidence_badge(confidence_score):
    """Render a colored badge for confidence score."""
    if confidence_score >= 85:
        return f"<span style='background-color:#28a745;color:white;padding:3px 8px;border-radius:10px'>{confidence_score:.1f}%</span>"
    elif confidence_score >= 70:
        return f"<span style='background-color:#ffc107;color:black;padding:3px 8px;border-radius:10px'>{confidence_score:.1f}%</span>"
    elif confidence_score >= 50:
        return f"<span style='background-color:#fd7e14;color:white;padding:3px 8px;border-radius:10px'>{confidence_score:.1f}%</span>"
    else:
        return f"<span style='background-color:#6c757d;color:white;padding:3px 8px;border-radius:10px'>{confidence_score:.1f}%</span>"

def render_match_details(match):
    """Render detailed information about a match."""
    with st.expander(f"Match Details for {match['input_data']['school_name']}"):
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Input Data")
            st.write(f"**Proprietor Name:** {match['input_data']['proprietor_name']}")
            st.write(f"**School Name:** {match['input_data']['school_name']}")
            if match['input_data']['postcode']:
                st.write(f"**Postcode:** {match['input_data']['postcode']}")
            if match['input_data']['website']:
                st.write(f"**Website:** {match['input_data']['website']}")
        
        with col2:
            st.subheader("Matched Charity")
            st.write(f"**Charity Number:** {match['charity_number']}")
            st.write(f"**Charity Name:** {match['charity_name']}")
            if match['charity_details'].get('date_of_registration'):
                st.write(f"**Registration Date:** {match['charity_details'].get('date_of_registration')}")
            if match['charity_details'].get('address_post_code'):
                st.write(f"**Postcode:** {match['charity_details'].get('address_post_code')}")
            if match['charity_details'].get('web'):
                st.write(f"**Website:** {match['charity_details'].get('web')}")
            if match['charity_details'].get('email'):
                st.write(f"**Email:** {match['charity_details'].get('email')}")
        
        st.subheader("Confidence Analysis")
        st.write(f"**Overall Confidence:** {match['confidence_score']:.1f}%")
        
        # Component scores
        component_data = {
            'Component': ['Name Match', 'Postcode Match', 'Website Match', 'Email Match'],
            'Score': [
                match['component_scores'].get('name', 0) * 100,
                match['component_scores'].get('postcode', 0) * 100,
                match['component_scores'].get('website', 0) * 100,
                match['component_scores'].get('email', 0) * 100
            ]
        }
        
        df = pd.DataFrame(component_data)
        
        # Create bar chart
        st.bar_chart(df.set_index('Component'))
        
        # Action buttons
        col1, col2, col3 = st.columns(3)
        with col1:
            st.button("Accept Match", key=f"accept_{match['charity_number']}")
        with col2:
            st.button("Reject Match", key=f"reject_{match['charity_number']}")
        with col3:
            st.button("Search Alternatives", key=f"search_{match['charity_number']}")

# Export function
def export_to_excel(results):
    """Export results to Excel file."""
    output = io.BytesIO()
    
    # Create a DataFrame for the results
    data = []
    for match in results:
        data.append({
            "School Name": match["input_data"]["school_name"],
            "Proprietor Name": match["input_data"]["proprietor_name"],
            "Postcode": match["input_data"]["postcode"],
            "Website": match["input_data"]["website"],
            "Match Status": match["match_status"],
            "Confidence Score": match["confidence_score"],
            "Charity Number": match["charity_number"],
            "Charity Name": match["charity_name"],
            "Charity Postcode": match["charity_details"].get("address_post_code"),
            "Charity Website": match["charity_details"].get("web"),
            "Charity Email": match["charity_details"].get("email"),
            "Registration Date": match["charity_details"].get("date_of_registration"),
            "Name Match Score": match["component_scores"].get("name", 0) * 100,
            "Postcode Match Score": match["component_scores"].get("postcode", 0) * 100,
            "Website Match Score": match["component_scores"].get("website", 0) * 100,
            "Email Match Score": match["component_scores"].get("email", 0) * 100
        })
    
    df = pd.DataFrame(data)
    
    # Write to Excel
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name="Matching Results", index=False)
    
    output.seek(0)
    return output

# Main application
def main():
    st.title("Charity Commission Matcher")
    
    # Sidebar
    st.sidebar.header("Options")
    
    # API key selection
    st.sidebar.subheader("API Configuration")
    st.session_state.use_secondary_key = st.sidebar.checkbox(
        "Use Secondary API Key",
        value=st.session_state.use_secondary_key,
        help="Check this box to use the secondary API key instead of the primary key"
    )
    
    # Navigation
    page = st.sidebar.radio("Navigation", ["Home", "Results"], index=0)
    
    if page == "Home":
        st.header("Upload Data")
        
        st.markdown("""
        Upload a CSV file with school information to find matching charities in the Charity Commission database.
        
        The CSV file should contain the following columns:
        1. Proprietor Name (required) - Should match the charity name in the Charity Commission database
        2. School Name (required)
        3. Postcode (optional) - Helps improve matching accuracy
        4. Website (optional) - Helps improve matching accuracy
        """)
        
        # File upload
        uploaded_file = st.file_uploader(
            "Upload CSV file", 
            type=["csv"], 
            help="CSV file with school information"
        )
        
        # Options
        st.subheader("Matching Options")
        
        exact_match_only = st.checkbox(
            "Exact matches only", 
            value=False,
            help="Only return exact name matches"
        )
        
        confidence_threshold = st.slider(
            "Minimum confidence threshold", 
            min_value=50, 
            max_value=95, 
            value=70,
            help="Minimum confidence score to consider a match valid"
        )
        
        # Process button
        if st.button("Find Charity Matches") and uploaded_file:
            try:
                # Read file content
                file_content = uploaded_file.getvalue().decode("utf-8")
                
                # Parse CSV
                schools = parse_csv_file(file_content)
                
                if not schools:
                    st.error("No valid school data found in the CSV file.")
                    return
                
                st.success(f"Successfully loaded {len(schools)} schools from CSV.")
                
                # Initialize progress
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                # Process schools
                results = []
                
                for i, school in enumerate(schools):
                    # Update progress
                    progress = (i + 1) / len(schools)
                    progress_bar.progress(progress)
                    status_text.text(f"Processing {i+1} of {len(schools)}: {school['school_name']}")
                    
                    # Find match
                    match = find_charity_match(
                        school['proprietor_name'],
                        school['school_name'],
                        school['postcode'],
                        school['website'],
                        exact_match_only
                    )
                    results.append(match)
                    
                    # Add small delay to avoid rate limiting
                    time.sleep(0.2)
                
                # Store results in session state
                st.session_state.results = results
                st.session_state.confidence_threshold = confidence_threshold
                
                # Clear progress
                status_text.empty()
                
                # Show success message and navigation instruction
                st.success(f"Processing complete! Found matches for {len(results)} schools.")
                st.info("Go to the Results page in the sidebar to view detailed results.")
                
            except Exception as e:
                st.error(f"Error processing file: {str(e)}")
    
    elif page == "Results":
        results = st.session_state.get('results', [])
        confidence_threshold = st.session_state.get('confidence_threshold', 70)
        
        if not results:
            st.warning("No results to display. Please upload a file on the home page.")
            return
        
        st.header("Matching Results")
        
        # Summary statistics
        confirmed = sum(1 for r in results if r['confidence_score'] >= 85)
        probable = sum(1 for r in results if 70 <= r['confidence_score'] < 85)
        possible = sum(1 for r in results if 50 <= r['confidence_score'] < 70)
        no_match = sum(1 for r in results if r['confidence_score'] < 50)
        
        st.write(f"**Processing Complete:** {len(results)} records processed")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Confirmed Matches", confirmed, f"{confirmed/len(results):.1%}")
        with col2:
            st.metric("Probable Matches", probable, f"{probable/len(results):.1%}")
        with col3:
            st.metric("Possible Matches", possible, f"{possible/len(results):.1%}")
        with col4:
            st.metric("No Match", no_match, f"{no_match/len(results):.1%}")
        
        # Filter controls
        st.subheader("Filter Results")
        
        show_options = st.multiselect(
            "Show match types",
            ["Confirmed", "Probable", "Possible", "No Match"],
            default=["Confirmed", "Probable", "Possible"]
        )
        
        # Filter results based on selection
        filtered_results = [
            r for r in results 
            if (r['match_status'] == "Confirmed" and "Confirmed" in show_options) or
               (r['match_status'] == "Probable" and "Probable" in show_options) or
               (r['match_status'] == "Possible" and "Possible" in show_options) or
               (r['match_status'] == "No Match" and "No Match" in show_options)
        ]
        
        # Create dataframe for display
        if filtered_results:
            data = []
            for match in filtered_results:
                data.append({
                    "School Name": match['input_data']['school_name'],
                    "Proprietor Name": match['input_data']['proprietor_name'],
                    "Match Status": match['match_status'],
                    "Confidence": match['confidence_score'],
                    "Charity Number": match['charity_number'],
                    "Charity Name": match['charity_name']
                })
            
            df = pd.DataFrame(data)
            
            # Display table
            st.dataframe(df)
            
            # Detailed results
            st.subheader("Detailed Match Information")
            
            for match in filtered_results:
                if match['confidence_score'] >= confidence_threshold:
                    render_match_details(match)
        else:
            st.info("No results match the selected filters.")
        
        # Export options
        st.subheader("Export Results")
        
        export_format = st.radio(
            "Export format",
            ["Excel", "CSV"],
            horizontal=True
        )
        
        if st.button("Download Results"):
            if export_format == "Excel":
                output = export_to_excel(results)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                st.download_button(
                    label="Download Excel File",
                    data=output,
                    file_name=f"charity_matches_{timestamp}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
            else:
                # Create CSV
                data = []
                for match in results:
                    data.append({
                        "School Name": match['input_data']['school_name'],
                        "Proprietor Name": match['input_data']['proprietor_name'],
                        "Postcode": match['input_data']['postcode'],
                        "Website": match['input_data']['website'],
                        "Match Status": match['match_status'],
                        "Confidence Score": match['confidence_score'],
                        "Charity Number": match['charity_number'],
                        "Charity Name": match['charity_name']
                    })
                
                df = pd.DataFrame(data)
                csv = df.to_csv(index=False)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                
                st.download_button(
                    label="Download CSV File",
                    data=csv,
                    file_name=f"charity_matches_{timestamp}.csv",
                    mime="text/csv"
                )

if __name__ == "__main__":
    main()
