import streamlit as st
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pandas as pd
import numpy as np
import io
import time
from datetime import datetime
import openpyxl.styles
import concurrent.futures
import functools
from threading import Lock

st.set_page_config(page_title="Charity Commission Data Extractor", layout="wide")

# Title and description great
st.title("Charity Commission Data Extractor")
st.markdown("""
This application extracts data from the Charity Commission API for a list of charities and exports it to Excel.
""")

from config import PRIMARY_API_KEY, SECONDARY_API_KEY

# API configuration
API_BASE_URL = "https://api.charitycommission.gov.uk/register/api/"

# Create a session with connection pooling and retry strategy
def create_api_session():
    session = requests.Session()
    retry_strategy = Retry(
        total=3,  # Maximum number of retries
        backoff_factor=0.5,  # Exponential backoff
        status_forcelist=[429, 500, 502, 503, 504]  # Retry on these HTTP status codes
    )
    adapter = HTTPAdapter(
        max_retries=retry_strategy,
        pool_connections=20,  # Number of connection pools
        pool_maxsize=20  # Maximum number of connections in each pool
    )
    session.mount("https://", adapter)
    return session

# Global session object
api_session = create_api_session()

# Simple in-memory cache
api_cache = {}

# Rate limiter class
class RateLimiter:
    def __init__(self, max_calls_per_second=20):
        self.max_calls_per_second = max_calls_per_second
        self.calls = []
        self.lock = Lock()
    
    def __call__(self, func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with self.lock:
                # Clean up old calls
                current_time = time.time()
                self.calls = [call_time for call_time in self.calls if current_time - call_time < 1]
                
                # Check if we're over the limit
                if len(self.calls) >= self.max_calls_per_second:
                    # Wait until we can make another call
                    sleep_time = 1 - (current_time - self.calls[0])
                    if sleep_time > 0:
                        time.sleep(sleep_time)
                
                # Add this call to the list
                self.calls.append(time.time())
            
            # Make the actual call
            return func(*args, **kwargs)
        return wrapper

# Apply rate limiting to the API request function
rate_limiter = RateLimiter(max_calls_per_second=20)

# Thread-safe error logging
error_lock = Lock()
errors = []

def log_error(message):
    """Thread-safe error logging that doesn't call Streamlit directly."""
    with error_lock:
        errors.append(message)

@rate_limiter
def make_api_request(endpoint, params=None, headers=None, use_cache=True, use_secondary_key=None, enable_caching=None):
    """Make a request to the Charity Commission API with connection pooling, retries, and caching."""
    url = f"{API_BASE_URL}{endpoint}"
    
    # Use default headers if none provided
    if headers is None:
        headers = {}
        # Try primary key first, fall back to secondary if specified
        # Get use_secondary_key from parameter or session state
        if use_secondary_key is None:
            use_secondary_key = st.session_state.get('use_secondary_key', False)
        headers['Ocp-Apim-Subscription-Key'] = SECONDARY_API_KEY if use_secondary_key else PRIMARY_API_KEY
    
    # Check if caching is enabled from parameter or session state
    if enable_caching is None:
        enable_caching = st.session_state.get('enable_caching', True)
    
    # Check cache if enabled
    if use_cache and enable_caching:
        cache_key = f"{endpoint}_{str(params)}"
        if cache_key in api_cache:
            return api_cache[cache_key]
    
    try:
        response = api_session.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()  # Raise an exception for HTTP errors
        result = response.json()
        
        # Cache the result if caching is enabled
        if use_cache and enable_caching:
            cache_key = f"{endpoint}_{str(params)}"
            api_cache[cache_key] = result
            
        return result
    except requests.exceptions.RequestException as e:
        # Use thread-safe error logging instead of calling st.error directly
        log_error(f"API request error for {endpoint}: {str(e)}")
        return None

# Function to get basic charity details
def get_charity_details(reg_number, suffix="0"):
    """Get basic details for a charity."""
    endpoint = f"charitydetails/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get other names (working names)
def get_charity_other_names(reg_number, suffix="0"):
    """Get other names (including working names) for a charity."""
    endpoint = f"charityothernames/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get other regulators information
def get_charity_other_regulators(reg_number, suffix="0"):
    """Get other regulators information for a charity."""
    endpoint = f"charityotherregulators/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get financial information
def get_charity_financial(reg_number, suffix="0"):
    """Get financial information for a charity."""
    endpoint = f"charityfinancialhistory/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get assets and liabilities
def get_charity_assets(reg_number, suffix="0"):
    """Get assets and liabilities for a charity."""
    endpoint = f"charityassetsliabilities/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get classification data
def get_charity_classification(reg_number, suffix="0"):
    """Get classification data for a charity."""
    endpoint = f"charitywhowhathow/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get local authority data
def get_charity_local_authorities(reg_number, suffix="0"):
    """Get local authority information for a charity."""
    endpoint = f"charityaoolocalauthority/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to get region data
def get_charity_regions(reg_number, suffix="0"):
    """Get region information for a charity."""
    endpoint = f"charityaooregion/{reg_number}/{suffix}"
    # Get session state values outside of the thread
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)

# Function to process charity data
def calculate_financial_ratios(financial_data, asset_data):
    """Calculate financial health ratios for a charity."""
    ratios = {}
    
    # Extract values, defaulting to None if not available
    other_assets = asset_data.get('assets_other_assets')
    total_liabilities = asset_data.get('assets_total_liabilities')
    long_term_investments = asset_data.get('assets_long_term_investment')
    own_use_assets = asset_data.get('assets_own_use')
    pension_position = asset_data.get('defined_net_assets_pension')
    
    exp_charitable = financial_data.get('exp_charitable_activities')
    exp_total = financial_data.get('exp_total')
    exp_fundraising = financial_data.get('exp_raising_funds')
    inc_donations = financial_data.get('inc_donations_and_legacies')
    inc_total = financial_data.get('inc_total')
    
    # Calculate Current Ratio
    try:
        if other_assets is not None and total_liabilities is not None:
            other_assets = float(other_assets)
            total_liabilities = float(total_liabilities)
            if total_liabilities != 0:
                ratios['current_ratio'] = other_assets / total_liabilities
            else:
                ratios['current_ratio'] = None
    except (ValueError, TypeError):
        ratios['current_ratio'] = None
    
    # Calculate Long-term Financial Stability
    try:
        if long_term_investments is not None and total_liabilities is not None:
            long_term_investments = float(long_term_investments)
            total_liabilities = float(total_liabilities)
            if total_liabilities != 0:
                ratios['financial_stability'] = long_term_investments / total_liabilities
            else:
                ratios['financial_stability'] = None
    except (ValueError, TypeError):
        ratios['financial_stability'] = None
    
    # Calculate Net Asset Position
    try:
        if all(v is not None for v in [own_use_assets, long_term_investments, other_assets, total_liabilities]):
            own_use_assets = float(own_use_assets)
            long_term_investments = float(long_term_investments)
            other_assets = float(other_assets)
            total_liabilities = float(total_liabilities)
            ratios['net_asset_position'] = (own_use_assets + long_term_investments + other_assets) - total_liabilities
        else:
            ratios['net_asset_position'] = None
    except (ValueError, TypeError):
        ratios['net_asset_position'] = None
    
    # Store Pension Position
    try:
        ratios['pension_position'] = float(pension_position) if pension_position is not None else None
    except (ValueError, TypeError):
        ratios['pension_position'] = None
    
    # Calculate Program Efficiency
    try:
        if exp_charitable is not None and exp_total is not None:
            exp_charitable = float(exp_charitable)
            exp_total = float(exp_total)
            if exp_total != 0:
                ratios['program_efficiency'] = exp_charitable / exp_total
            else:
                ratios['program_efficiency'] = None
    except (ValueError, TypeError):
        ratios['program_efficiency'] = None
    
    # Calculate Fundraising Efficiency
    try:
        if exp_fundraising is not None and inc_donations is not None:
            exp_fundraising = float(exp_fundraising)
            inc_donations = float(inc_donations)
            if inc_donations != 0:
                ratios['fundraising_efficiency'] = exp_fundraising / inc_donations
            else:
                ratios['fundraising_efficiency'] = None
    except (ValueError, TypeError):
        ratios['fundraising_efficiency'] = None
    
    # Calculate Surplus Percentage
    try:
        if inc_total is not None and exp_total is not None:
            inc_total = float(inc_total)
            exp_total = float(exp_total)
            if inc_total != 0:
                ratios['surplus_percentage'] = (inc_total - exp_total) / inc_total
            else:
                ratios['surplus_percentage'] = None
    except (ValueError, TypeError):
        ratios['surplus_percentage'] = None
    
    return ratios

def calculate_risk_score(ratios, financial_history):
    """Calculate a risk score based on financial ratios and history."""
    risk_score = 0
    risk_factors = []
    
    # Default risk level
    risk_level = "Low"
    
    # Check Current Ratio
    if ratios['current_ratio'] is not None:
        try:
            current_ratio = float(ratios['current_ratio'])
            if current_ratio < 1.0:
                risk_score += 2
                risk_factors.append("Low current ratio (< 1.0)")
        except (ValueError, TypeError):
            pass
    
    # Check Net Asset Position
    if ratios['net_asset_position'] is not None:
        try:
            net_asset_position = float(ratios['net_asset_position'])
            if net_asset_position < 0:
                risk_score += 2
                risk_factors.append("Negative net asset position")
        except (ValueError, TypeError):
            pass
    
    # Check Pension Position
    if ratios['pension_position'] is not None:
        try:
            pension_position = float(ratios['pension_position'])
            if pension_position < 0:
                risk_score += 1
                risk_factors.append("Negative pension fund position")
        except (ValueError, TypeError):
            pass
    
    
    # Check Surplus Percentage
    if ratios['surplus_percentage'] is not None:
        try:
            surplus_percentage = float(ratios['surplus_percentage'])
            if surplus_percentage < -0.1:  # -10% or worse
                risk_score += 2
                risk_factors.append("Significant negative surplus percentage")
        except (ValueError, TypeError):
            pass
    
    # Analyze financial history trends
    if financial_history and len(financial_history) >= 2:
        # Sort by date
        financial_history.sort(
            key=lambda x: pd.to_datetime(x.get('financial_period_end_date', ''), errors='coerce') or pd.Timestamp.min,
            reverse=True
        )
        
        # Calculate net asset trends
        net_assets = []
        for year in financial_history:
            try:
                inc = float(year.get('inc_total', 0))
                exp = float(year.get('exp_total', 0))
                net_assets.append(inc - exp)
            except (ValueError, TypeError):
                continue
        
        # Check for sustained reduction in net assets
        if len(net_assets) >= 3:
            reductions = 0
            total_reduction_pct = 0
            for i in range(len(net_assets) - 1):
                if net_assets[i] < net_assets[i + 1]:
                    reductions += 1
                    if net_assets[i + 1] != 0:
                        reduction_pct = (net_assets[i + 1] - net_assets[i]) / abs(net_assets[i + 1])
                        total_reduction_pct += reduction_pct
            
            if reductions >= 2 and total_reduction_pct <= -0.1:  # 3+ years of reduction and total 10%+ reduction
                risk_score += 3
                risk_factors.append(f"Sustained significant reduction in net assets over {reductions + 1} years")
        
        # Calculate deficit years ratio
        deficit_years = 0
        total_years = 0
        for year in financial_history:
            inc = year.get('inc_total')
            exp = year.get('exp_total')
            if inc is not None and exp is not None:
                try:
                    if float(exp) > float(inc):
                        deficit_years += 1
                    total_years += 1
                except (ValueError, TypeError):
                    continue
        
        if total_years > 0 and (deficit_years / total_years) > 0.5:
            risk_score += 2
            deficit_percentage = (deficit_years / total_years) * 100
            risk_factors.append(f"{deficit_percentage:.0f}% of years showing operational deficit")
        
        # Calculate CAGR of income
        if len(financial_history) >= 2:
            try:
                first_year = float(financial_history[-1].get('inc_total', 0))
                last_year = float(financial_history[0].get('inc_total', 0))
                years = len(financial_history) - 1
                
                if first_year > 0 and last_year > 0:
                    cagr = (pow(last_year / first_year, 1/years) - 1) * 100
                    if cagr < 2.5:
                        risk_score += 2
                        risk_factors.append(f"Low income growth rate ({cagr:.1f}% CAGR)")
            except (ValueError, TypeError):
                pass
    
        # Check for significant increase in donations
        donation_trend = []
        for year in financial_history:
            try:
                inc_donations = float(year.get('inc_donations_and_legacies', 0))
                donation_trend.append(inc_donations)
            except (ValueError, TypeError):
                continue
        
        if len(donation_trend) >= 2:
            latest_donations = donation_trend[0]
            prev_donations = donation_trend[1]
            # Get total income for materiality check
            latest_total_income = float(financial_history[0].get('inc_total', 0))
            prev_total_income = float(financial_history[1].get('inc_total', 0))
            
            # Only consider significant donations (>5% of total income) and minimum amount of £10,000
            if (prev_donations > 0 and latest_donations > prev_donations * 1.5  # 50% increase
                and latest_donations >= 10000  # Minimum amount threshold
                and (latest_donations / latest_total_income) >= 0.05):  # Materiality threshold
                risk_score += 2
                increase_pct = ((latest_donations - prev_donations) / prev_donations) * 100
                donation_pct = (latest_donations / latest_total_income) * 100
                risk_factors.append(
                    f"Significant increase in donations: {increase_pct:.0f}% increase "
                    f"(£{prev_donations:,.0f} to £{latest_donations:,.0f}, "
                    f"{donation_pct:.1f}% of total income)"
                )

        # Check for asset investment patterns
        asset_trend = []
        investment_trend = []
        liability_trend = []
        for year in financial_history:
            try:
                own_use = float(year.get('assets_own_use', 0))
                long_term = float(year.get('assets_long_term_investment', 0))
                liabilities = float(year.get('assets_total_liabilities', 0))
                asset_trend.append(own_use)
                investment_trend.append(long_term)
                liability_trend.append(liabilities)
            except (ValueError, TypeError):
                continue

        if len(asset_trend) >= 2 and len(liability_trend) >= 2:
            asset_increase = asset_trend[0] - asset_trend[1]
            liability_increase = liability_trend[0] - liability_trend[1]
            
            if asset_increase > 0 and liability_increase > 0 and liability_increase >= asset_increase * 0.5:  # Fixed assets increased with borrowing
                risk_score += 2
                risk_factors.append(f"Asset investment funded by borrowing (£{liability_increase:,.0f} increase in liabilities)")

        # Calculate risk level with new thresholds
        if risk_score >= 8:
            risk_level = "High"
        elif risk_score >= 4:
            risk_level = "Medium"
        else:
            risk_level = "Low"
    
    return {
        'score': risk_score,
        'level': risk_level,
        'factors': risk_factors
    }

def process_single_charity(reg_number, include_basic=True, include_financial=True, include_classification=False, include_risk=True, use_secondary_key=None, enable_caching=None):
    """Process data for a single charity registration number."""
    # Initialize charity record
    charity_record = {}
    
    # Define thread-local API request functions that use the passed parameters
    def thread_safe_get_charity_details(reg_number, suffix="0"):
        endpoint = f"charitydetails/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_other_names(reg_number, suffix="0"):
        endpoint = f"charityothernames/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_other_regulators(reg_number, suffix="0"):
        endpoint = f"charityotherregulators/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_financial(reg_number, suffix="0"):
        endpoint = f"charityfinancialhistory/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_assets(reg_number, suffix="0"):
        endpoint = f"charityassetsliabilities/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_classification(reg_number, suffix="0"):
        endpoint = f"charitywhowhathow/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_local_authorities(reg_number, suffix="0"):
        endpoint = f"charityaoolocalauthority/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    def thread_safe_get_charity_regions(reg_number, suffix="0"):
        endpoint = f"charityaooregion/{reg_number}/{suffix}"
        return make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    # Get basic details using thread-safe functions
    details = thread_safe_get_charity_details(reg_number)
    if details:
        charity_record.update({
            'Charity Number': details.get('reg_charity_number'),
            'Organization Number': details.get('organisation_number'),
            'Charity Name': details.get('charity_name'),
            'Registration Status': details.get('reg_status'),
            'Registration Date': details.get('date_of_registration'),
            'Address': f"{details.get('address_line_one', '')} {details.get('address_line_two', '')}".strip(),
            'Postcode': details.get('address_post_code', ''),
            'County': details.get('address_line_three', ''),
            'Operating Areas': '',
            'Metropolitan Counties': '',
            'Phone': details.get('phone'),
            'Email': details.get('email'),
            'Website': details.get('web'),
            'Company Number': details.get('charity_co_reg_number'),
            'Working Names': '',
            'Other Regulators': ''
        })
    
    # Get other names (working names)
    other_names = thread_safe_get_charity_other_names(reg_number)
    if other_names:
        # Filter for working names (name_type = "W")
        working_names = [name.get('other_name') for name in other_names if name.get('name_type') == 'W']
        charity_record['Working Names'] = '; '.join(working_names) if working_names else ''
    
    # Get other regulators
    other_regulators = thread_safe_get_charity_other_regulators(reg_number)
    if other_regulators:
        regulator_descs = [reg.get('regulator_desc') for reg in other_regulators]
        charity_record['Other Regulators'] = '; '.join(regulator_descs) if regulator_descs else ''
    
    # Get local authority data
    if include_basic:
        local_authorities = thread_safe_get_charity_local_authorities(reg_number)
        if local_authorities:
            # Get unique local authorities and metropolitan counties
            areas = []
            metro_counties = set()
            
            for la in local_authorities:
                if la.get('local_authority'):
                    areas.append(la.get('local_authority'))
                if la.get('metropolitan_county'):
                    metro_counties.add(la.get('metropolitan_county'))
            
            charity_record['Operating Areas'] = '; '.join(sorted(areas))
            charity_record['Metropolitan Counties'] = '; '.join(sorted(metro_counties))

    # Get classification data
    if include_classification:
        classifications = thread_safe_get_charity_classification(reg_number)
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
    if include_financial or include_risk:
        financials = thread_safe_get_charity_financial(reg_number)
        assets = thread_safe_get_charity_assets(reg_number)
        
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
    
    return charity_record

def process_charity_data(reg_numbers):
    """Process data for a list of charity registration numbers using parallel processing."""
    # Get UI selections from session state before starting threads
    include_basic = st.session_state.get('include_basic', True)
    include_financial = st.session_state.get('include_financial', True)
    include_classification = st.session_state.get('include_classification', False)
    include_risk = st.session_state.get('include_risk', True)
    max_workers = st.session_state.get('max_workers', 10)
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    
    # Clear any previous errors
    global errors
    errors = []
    
    # Initialize progress display
    progress_bar = st.progress(0)
    status_text = st.empty()
    processed_count = 0
    
    # Process charities in parallel
    charity_data = []
    processing_errors = []
    
    # Get session state values for API requests
    use_secondary_key = st.session_state.get('use_secondary_key', False)
    enable_caching = st.session_state.get('enable_caching', True)
    
    # Create a modified version of process_single_charity that includes the session state values
    def process_charity_with_params(reg_number):
        # Pass the session state values to the process_single_charity function
        return process_single_charity(
            reg_number, 
            include_basic, 
            include_financial, 
            include_classification, 
            include_risk,
            use_secondary_key,
            enable_caching
        )
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all charity processing tasks to the executor
        future_to_charity = {
            executor.submit(process_charity_with_params, reg_number): reg_number 
            for reg_number in reg_numbers
        }
        
        # Process results as they complete
        for future in concurrent.futures.as_completed(future_to_charity):
            reg_number = future_to_charity[future]
            try:
                charity_record = future.result()
                # Only add records that have at least a charity number and name
                if charity_record and charity_record.get('Charity Number') and charity_record.get('Charity Name'):
                    charity_data.append(charity_record)
                else:
                    processing_errors.append(f"No data found for charity {reg_number}")
            except Exception as e:
                processing_errors.append(f"Error processing charity {reg_number}: {str(e)}")
            
            # Update progress
            processed_count += 1
            progress = processed_count / len(reg_numbers)
            progress_bar.progress(progress)
            status_text.text(f"Processed {processed_count} of {len(reg_numbers)} charities ({progress:.1%})")
    
    # Display any API errors that occurred during processing
    if errors:
        st.warning(f"There were {len(errors)} API errors during processing. Some data may be incomplete.")
        with st.expander("View API Errors"):
            for error in errors:
                st.error(error)
    
    # Display any processing errors
    if processing_errors:
        st.warning(f"There were {len(processing_errors)} errors processing charities.")
        with st.expander("View Processing Errors"):
            for error in processing_errors:
                st.error(error)
    
    # Convert to dataframe
    df = pd.DataFrame(charity_data)
    
    # Check if we have any data to process
    if df.empty:
        st.error("No charity data was successfully retrieved. Please check the charity numbers and try again.")
        return df
    
    # Calculate financial health metrics for each charity
    financial_health_data = []
    for _, row in df.iterrows():
        health_metrics = {}
        
        # Get the most recent year's data
        year_suffix = " - Year 1"
        
        # Prepare financial and asset data for ratio calculation
        financial_data = {
            'exp_charitable_activities': row.get(f'Expenditure on Charitable Activities{year_suffix}'),
            'exp_total': row.get(f'Total Expenditure{year_suffix}'),
            'exp_raising_funds': row.get(f'Expenditure on Raising Funds{year_suffix}'),
            'inc_donations_and_legacies': row.get(f'Income from Donations{year_suffix}'),
            'inc_total': row.get(f'Total Income{year_suffix}')
        }
        
        asset_data = {
            'assets_own_use': row.get(f'Assets Own Use{year_suffix}'),
            'assets_long_term_investment': row.get(f'Long Term Investments{year_suffix}'),
            'assets_other_assets': row.get(f'Other Assets{year_suffix}'),
            'assets_total_liabilities': row.get(f'Total Liabilities{year_suffix}'),
            'defined_net_assets_pension': row.get(f'Pension Fund Assets/Liabilities{year_suffix}')
        }
        
        # Calculate ratios
        ratios = calculate_financial_ratios(financial_data, asset_data)
        
        # Get financial history for trend analysis
        financial_history = []
        for year in range(1, 6):  # Look at up to 5 years of history
            year_suffix = f" - Year {year}"
            if f'Total Income{year_suffix}' in row:
                financial_history.append({
                    'financial_period_end_date': row.get(f'Financial Period End Date{year_suffix}'),
                    'inc_total': row.get(f'Total Income{year_suffix}'),
                    'exp_total': row.get(f'Total Expenditure{year_suffix}'),
                    'inc_donations_and_legacies': row.get(f'Income from Donations{year_suffix}'),
                    'assets_own_use': row.get(f'Assets Own Use{year_suffix}'),
                    'assets_long_term_investment': row.get(f'Long Term Investments{year_suffix}'),
                    'assets_total_liabilities': row.get(f'Total Liabilities{year_suffix}')
                })
        
        # Calculate risk score
        risk_assessment = calculate_risk_score(ratios, financial_history)
        
        # Combine all metrics
        health_metrics.update({
            'Current Ratio': ratios['current_ratio'],
            'Financial Stability Ratio': ratios['financial_stability'],
            'Net Asset Position': ratios['net_asset_position'],
            'Pension Fund Position': ratios['pension_position'],
            'Program Efficiency': ratios['program_efficiency'],
            'Fundraising Efficiency': ratios['fundraising_efficiency'],
            'Surplus %': ratios['surplus_percentage'],
            'Risk Score': risk_assessment['score'],
            'Risk Level': risk_assessment['level'],
            'Risk Factors': '; '.join(risk_assessment['factors']) if risk_assessment['factors'] else 'None identified'
        })
        
        financial_health_data.append(health_metrics)
    
    # Add financial health metrics to dataframe
    health_df = pd.DataFrame(financial_health_data)
    df = pd.concat([df, health_df], axis=1)
    
    # Reorder columns to group data logically
    # Start with basic details and risk assessment
    basic_cols = ['Charity Number', 'Organization Number', 'Charity Name', 'Working Names', 'Company Number', 'Registration Status', 
                 'Registration Date', 'Risk Level', 'Risk Score', 'Risk Factors',
                 'Current Ratio', 'Financial Stability Ratio', 'Net Asset Position',
                 'Pension Fund Position', 'Fundraising Efficiency',
                 'Surplus %', 'Address', 'Postcode', 'County', 'Operating Areas', 'Metropolitan Counties', 'Phone', 'Email', 'Website', 'Other Regulators']
    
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
    
    # Sort by Risk Score (high to low)
    if 'Risk Score' in df.columns:
        df = df.sort_values('Risk Score', ascending=False)
    
    # Remove Program Efficiency column if it exists
    if 'Program Efficiency' in df.columns:
        df = df.drop(columns=['Program Efficiency'])
    
    # Convert date columns to datetime and format as dd-mmm-yyyy
    date_columns = ['Registration Date'] + [col for col in df.columns if 'Period End Date' in col]
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce').dt.strftime('%d-%b-%Y')
    
    # Create Excel writer
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # Write main data to Excel
        df.to_excel(writer, sheet_name='Charity Data', index=False)
        
        # Create Financial Ratios explanation sheet
        ratios_data = {
            'Ratio': [
                '1. Current Ratio (Liquidity)',
                '2. Financial Stability Ratio',
                '3. Net Asset Position',
                '4. Fundraising Efficiency',
                '5. Surplus %',
                '6. Compound Annual Growth Rate (CAGR)',
                '7. Donation Materiality',
                '8. Asset Investment Analysis'
            ],
            'Formula': [
                'Current Assets / Current Liabilities',
                'Long-term Investments / Total Liabilities',
                '(Own Use Assets + Long Term Investments + Other Assets) - Total Liabilities',
                'Fundraising Costs / Donation Income',
                '(Total Income - Total Expenditure) / Total Income',
                '(Final Value/Initial Value)^(1/n) - 1',
                'Donation Amount / Total Income',
                'Changes in Fixed Assets vs Changes in Liabilities'
            ],
            'Purpose': [
                'Measures a charity\'s ability to pay short-term obligations',
                'Assesses long-term financial stability',
                'Evaluates overall financial position',
                'Evaluates cost-effectiveness of fundraising activities',
                'Measures ability to maintain or grow financial resources',
                'Measures consistent growth rate over multiple years',
                'Assesses significance of donation income',
                'Identifies how asset growth is funded'
            ],
            'Interpretation': [
                'Ratio < 1.0: Potential liquidity issues\nRatio ≥ 1.0: Adequate liquid assets to cover short-term liabilities',
                'Higher ratio indicates better long-term financial security',
                'Negative value indicates potential financial distress',
                'Lower ratio indicates more efficient fundraising',
                'Negative value indicates operating deficit\nPositive value indicates surplus',
                'CAGR < 2.5%: Low growth rate\nCAGR ≥ 2.5%: Acceptable growth',
                'Must be ≥ 5% of income and ≥ £10,000 to be considered material',
                'Borrowing by ≥ 50% of asset increase indicates potential risk'
            ],
            'Risk Points': [
                '2 points if ratio < 1.0',
                'No direct points, supports overall analysis',
                '2 points if negative',
                'No direct points, supports overall analysis',
                '2 points if < -10%',
                '2 points if < 2.5%',
                '2 points if > 50% increase in material donations',
                '2 points if funded by borrowing'
            ]
        }
        
        # Convert to DataFrame and write to new sheet
        ratios_df = pd.DataFrame(ratios_data)
        ratios_df.to_excel(writer, sheet_name='Financial Ratios', index=False)
        
        # Format the Financial Ratios sheet
        worksheet_ratios = writer.sheets['Financial Ratios']
        for idx, col in enumerate(['A', 'B', 'C', 'D', 'E'], 1):
            # Set column width
            worksheet_ratios.column_dimensions[col].width = 40
            
            # Set wrap text for all cells in column
            for cell in worksheet_ratios[col]:  # Include header row
                if cell.value:
                    cell.alignment = openpyxl.styles.Alignment(wrap_text=True, vertical='top')
        
        # Format header row
        for cell in worksheet_ratios[1]:
            cell.font = openpyxl.styles.Font(bold=True)
            cell.fill = openpyxl.styles.PatternFill(start_color='E0E0E0', end_color='E0E0E0', fill_type='solid')
        
        # Adjust row heights
        for row in worksheet_ratios.rows:
            max_length = max(len(str(cell.value).split('\n')) for cell in row if cell.value)
            worksheet_ratios.row_dimensions[row[0].row].height = max_length * 15
        
        # Get the main data worksheet
        worksheet = writer.sheets['Charity Data']
        
        # Format as a table with minimal styling
        from openpyxl.worksheet.table import Table, TableStyleInfo
        
        # Get the dimensions of the data
        data_rows = len(df) + 1  # +1 for header
        data_cols = len(df.columns)
        table_ref = f"A1:{get_column_letter(data_cols)}{data_rows}"
        
        # Create a table
        table = Table(displayName="CharityData", ref=table_ref)
        
        # Add a default style (minimal)
        style = TableStyleInfo(
            name="TableStyleLight1", 
            showFirstColumn=False,
            showLastColumn=False, 
            showRowStripes=True, 
            showColumnStripes=False
        )
        table.tableStyleInfo = style
        
        # Add the table to the worksheet
        worksheet.add_table(table)
        
        # Apply text wrapping to header row
        for cell in worksheet[1]:
            cell.alignment = openpyxl.styles.Alignment(wrap_text=True, vertical='center')
        
        # Set column widths and apply formatting
        for idx, col in enumerate(df.columns, start=1):  # Excel columns start at 1
            col_letter = get_column_letter(idx)
            
            # Standardized column widths for specific metrics
            if col in ['Current Ratio', 'Financial Stability Ratio', 'Net Asset Position', 
                      'Fundraising Efficiency', 'Surplus %', 'Pension Fund Position']:
                worksheet.column_dimensions[col_letter].width = 10
            else:
                # Auto-adjust other column widths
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
            
            # Format Current Ratio with 2 decimals
            elif col == 'Current Ratio':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        try:
                            cell.value = float(cell.value)
                            cell.number_format = '0.00'  # 2 decimal places
                        except (ValueError, TypeError):
                            pass
            
            # Format Financial Stability Ratio with 2 decimals
            elif col == 'Financial Stability Ratio':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        try:
                            cell.value = float(cell.value)
                            cell.number_format = '0.00'  # 2 decimal places
                        except (ValueError, TypeError):
                            pass
            
            # Format Net Asset Position with commas
            elif col == 'Net Asset Position':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        try:
                            cell.value = float(cell.value)
                            cell.number_format = '#,##0'  # Comma format
                        except (ValueError, TypeError):
                            pass
            
            # Format Pension Fund Position with commas
            elif col == 'Pension Fund Position':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        try:
                            cell.value = float(cell.value)
                            cell.number_format = '#,##0'  # Comma format
                        except (ValueError, TypeError):
                            pass
            
            # Format Fundraising Efficiency with 2 decimals
            elif col == 'Fundraising Efficiency':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        try:
                            cell.value = float(cell.value)
                            cell.number_format = '0.00'  # 2 decimal places
                        except (ValueError, TypeError):
                            pass
            
            # Format Surplus % as percentage with 2 decimals
            elif col == 'Surplus %':
                for cell in worksheet[col_letter][1:]:  # Skip header row
                    if cell.value:
                        try:
                            cell.value = float(cell.value)
                            cell.number_format = '0.00%'  # Percentage with 2 decimal places
                        except (ValueError, TypeError):
                            pass
            
            # Apply number format to other numeric columns
            elif any(keyword in col for keyword in ['Income', 'Expenditure', 'Assets', 'Liabilities']):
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
    
    # Create two columns for API and Performance settings
    api_col, perf_col = st.columns(2)
    
    with api_col:
        st.session_state.use_secondary_key = st.checkbox(
            "Use Secondary API Key",
            value=st.session_state.use_secondary_key,
            help="Check this box to use the secondary API key instead of the primary key"
        )
    
    with perf_col:
        st.subheader("Performance Settings")
        st.session_state.max_workers = st.slider(
            "Max Concurrent Requests", 
            min_value=1, 
            max_value=20, 
            value=st.session_state.get('max_workers', 10),
            help="Higher values may speed up extraction but could trigger API rate limits"
        )
        
        st.session_state.enable_caching = st.checkbox(
            "Enable API Response Caching", 
            value=st.session_state.get('enable_caching', True),
            help="Cache API responses to avoid redundant calls"
        )
    
    # Input section
    st.header("Input")
    
    # Option to input charity numbers directly or upload a file
    input_method = st.radio(
        "Choose input method:",
        ("Upload a file", "Enter charity numbers"),
        index=0  # Default to "Upload a file"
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
                    # Convert float values to integers before converting to strings
                    reg_numbers = []
                    for num in first_col:
                        if pd.notna(num):  # Skip NaN values
                            try:
                                if isinstance(num, float) and num.is_integer():
                                    # Convert float to int if it's a whole number
                                    reg_numbers.append(str(int(num)).strip())
                                else:
                                    reg_numbers.append(str(num).strip())
                            except:
                                reg_numbers.append(str(num).strip())
                else:
                    # For TXT, read one number per line
                    reg_numbers = [num.strip() for num in content.split('\n') if num.strip()]
                
                # Validate numbers - check if string can be converted to integer
                invalid_numbers = []
                for num in reg_numbers:
                    try:
                        # Skip empty strings and special values
                        if num and num.lower() != "#n/a" and num.lower() != "nan":
                            int(num)  # Try to convert to integer
                    except ValueError:
                        invalid_numbers.append(num)
                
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
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.session_state.include_basic = st.checkbox(
            "Basic Details", 
            value=st.session_state.get('include_basic', True)
        )
    with col2:
        st.session_state.include_financial = st.checkbox(
            "Financial Information", 
            value=st.session_state.get('include_financial', True)
        )
    with col3:
        st.session_state.include_classification = st.checkbox(
            "Classifications", 
            value=st.session_state.get('include_classification', False)
        )
    with col4:
        st.session_state.include_risk = st.checkbox(
            "Risk Analysis", 
            value=st.session_state.get('include_risk', True)
        )
    
    # Process button
    if st.button("Extract Data") and reg_numbers:
        st.header("Processing")
        
        # Display the number of charities to process
        st.write(f"Processing data for {len(reg_numbers)} charities...")
        
        # Process the data
        df = process_charity_data(reg_numbers)
        
        # Check if we have any data to display
        if df.empty:
            return
        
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
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary"  # Makes the button green
        )
        
        # Display summary statistics
        st.header("Risk Analysis Summary")
        risk_summary = df['Risk Level'].value_counts()
        st.write("Risk Level Distribution:")
        st.write(risk_summary)
        
        # Display charities by risk level
        st.subheader("High Risk Charities")
        high_risk = df[df['Risk Level'] == 'High'][['Charity Name', 'Risk Score', 'Risk Factors']]
        if not high_risk.empty:
            st.dataframe(high_risk)
        else:
            st.write("No high-risk charities identified")

        # Display Top 5 Risk Metrics
        st.header("Top 5 Risk Metrics")
        
        # Financial Ratios Section
        with st.expander("Financial Ratios", expanded=True):
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("Lowest Current Ratio")
                current_ratio = df[['Charity Name', 'Current Ratio']].dropna()
                current_ratio = current_ratio.sort_values('Current Ratio').head(5)
                if not current_ratio.empty:
                    st.dataframe(current_ratio.style.format({'Current Ratio': '{:.2f}'}))
                
                st.subheader("Most Negative Net Asset Position")
                net_asset = df[['Charity Name', 'Net Asset Position']].dropna()
                net_asset = net_asset.sort_values('Net Asset Position').head(5)
                if not net_asset.empty:
                    st.dataframe(net_asset.style.format({'Net Asset Position': '{:,.0f}'}))
                
                # Program Efficiency removed as requested
            
            with col2:
                st.subheader("Lowest Financial Stability")
                fin_stability = df[['Charity Name', 'Financial Stability Ratio']].dropna()
                fin_stability = fin_stability.sort_values('Financial Stability Ratio').head(5)
                if not fin_stability.empty:
                    st.dataframe(fin_stability.style.format({'Financial Stability Ratio': '{:.2f}'}))
                
                st.subheader("Most Negative Pension Position")
                pension = df[['Charity Name', 'Pension Fund Position']].dropna()
                pension = pension.sort_values('Pension Fund Position').head(5)
                if not pension.empty:
                    st.dataframe(pension.style.format({'Pension Fund Position': '{:,.0f}'}))
                
                st.subheader("Lowest Surplus %")
                surplus_pct = df[['Charity Name', 'Surplus %']].dropna()
                surplus_pct = surplus_pct.sort_values('Surplus %').head(5)
                if not surplus_pct.empty:
                    st.dataframe(surplus_pct.style.format({'Surplus %': '{:.1%}'}))

        # Risk Trends Section
        with st.expander("Risk Trends", expanded=True):
            # Extract and sort risk factors
            def extract_metric(text, pattern, convert_func):
                import re
                match = re.search(pattern, text)
                return convert_func(match.group(1)) if match else None

            # Sustained reduction in net assets
            df['Net Asset Reduction Years'] = df['Risk Factors'].apply(
                lambda x: extract_metric(str(x), r"reduction in net assets over (\d+) years", int) if pd.notnull(x) else None
            )
            net_asset_reduction = df[['Charity Name', 'Net Asset Reduction Years']].dropna()
            net_asset_reduction = net_asset_reduction.sort_values('Net Asset Reduction Years', ascending=False).head(5)

            # Deficit years percentage
            df['Deficit Years Percentage'] = df['Risk Factors'].apply(
                lambda x: extract_metric(str(x), r"(\d+)% of years showing operational deficit", int) if pd.notnull(x) else None
            )
            deficit_years = df[['Charity Name', 'Deficit Years Percentage']].dropna()
            deficit_years = deficit_years.sort_values('Deficit Years Percentage', ascending=False).head(5)

            # Income growth rate
            df['CAGR'] = df['Risk Factors'].apply(
                lambda x: extract_metric(str(x), r"Low income growth rate \(([-\d.]+)% CAGR\)", float) if pd.notnull(x) else None
            )
            cagr = df[['Charity Name', 'CAGR']].dropna()
            cagr = cagr.sort_values('CAGR').head(5)

            # Calculate year-over-year changes for each charity
            def calculate_yoy_change(values):
                if len(values) >= 2:
                    current = values[0]
                    previous = values[1]
                    if previous and current and float(previous) > 0:
                        return ((float(current) - float(previous)) / float(previous)) * 100
                return None

            # Process donation increases with materiality check
            donation_changes = []
            for idx, row in df.iterrows():
                donations = []
                total_income = []
                for year in range(1, 6):
                    year_suffix = f" - Year {year}"
                    donation = row.get(f'Income from Donations{year_suffix}')
                    income = row.get(f'Total Income{year_suffix}')
                    if donation and income:
                        donations.append(float(donation))
                        total_income.append(float(income))
                
                if len(donations) >= 2 and len(total_income) >= 2:
                    change = calculate_yoy_change(donations)
                    if (change 
                        and change > 50  # 50% increase threshold
                        and donations[0] >= 10000  # Minimum amount threshold
                        and (donations[0] / total_income[0]) >= 0.05):  # Materiality threshold
                        donation_changes.append({
                            'Charity Name': row['Charity Name'],
                            'Donation Increase': change,
                            'Current Donations': donations[0],
                            'Previous Donations': donations[1],
                            'Donation Percentage': (donations[0] / total_income[0]) * 100
                        })
            
            donation_increases = pd.DataFrame(donation_changes)
            if not donation_increases.empty:
                donation_increases = donation_increases.sort_values('Donation Increase', ascending=False).head(5)

            # Process asset investment patterns
            asset_changes = []
            for idx, row in df.iterrows():
                assets = []
                investments = []
                liabilities = []
                for year in range(1, 6):
                    year_suffix = f" - Year {year}"
                    asset = row.get(f'Assets Own Use{year_suffix}')
                    investment = row.get(f'Long Term Investments{year_suffix}')
                    liability = row.get(f'Total Liabilities{year_suffix}')
                    if all(v is not None for v in [asset, investment, liability]):
                        assets.append(float(asset))
                        investments.append(float(investment))
                        liabilities.append(float(liability))
                
                if len(assets) >= 2 and len(investments) >= 2 and len(liabilities) >= 2:
                    asset_increase = assets[0] - assets[1]
                    investment_decrease = investments[1] - investments[0]
                    liability_increase = liabilities[0] - liabilities[1]
                    
                    if asset_increase > 0:
                        if liability_increase > 0 and liability_increase >= asset_increase * 0.5:
                            asset_changes.append({
                                'Charity Name': row['Charity Name'],
                                'Liability Increase': liability_increase,
                                'Type': 'borrowing'
                            })
                        elif investment_decrease > 0 and investment_decrease >= asset_increase * 0.5:
                            asset_changes.append({
                                'Charity Name': row['Charity Name'],
                                'Investment Decrease': investment_decrease,
                                'Type': 'investment'
                            })

            # Split and sort asset changes
            liability_increases = pd.DataFrame([
                {'Charity Name': change['Charity Name'], 'Liability Increase': change['Liability Increase']}
                for change in asset_changes if change['Type'] == 'borrowing'
            ])
            if not liability_increases.empty:
                liability_increases = liability_increases.sort_values('Liability Increase', ascending=False).head(5)

            investment_decreases = pd.DataFrame([
                {'Charity Name': change['Charity Name'], 'Investment Decrease': change['Investment Decrease']}
                for change in asset_changes if change['Type'] == 'investment'
            ])
            if not investment_decreases.empty:
                investment_decreases = investment_decreases.sort_values('Investment Decrease', ascending=False).head(5)

            # Display metrics in columns
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.subheader("Longest Net Asset Reduction")
                if not net_asset_reduction.empty:
                    st.dataframe(net_asset_reduction.style.format({'Net Asset Reduction Years': '{} years'}))
                
                st.subheader("Lowest Income Growth Rate")
                if not cagr.empty:
                    st.dataframe(cagr.style.format({'CAGR': '{:.1f}%'}))
            
            with col2:
                st.subheader("Highest Deficit Years Percentage")
                if not deficit_years.empty:
                    st.dataframe(deficit_years.style.format({'Deficit Years Percentage': '{}%'}))
                
                st.subheader("Significant Donation Increases")
                if not donation_increases.empty:
                    st.dataframe(donation_increases.style.format({
                        'Donation Increase': '{:.0f}%',
                        'Current Donations': '£{:,.0f}',
                        'Previous Donations': '£{:,.0f}',
                        'Donation Percentage': '{:.1f}% of income'
                    }))
            
            with col3:
                st.subheader("Asset Investment by Borrowing")
                if not liability_increases.empty:
                    st.dataframe(liability_increases.style.format({'Liability Increase': '£{:,.0f}'}))
                else:
                    st.write("No instances found")
                
                st.subheader("Asset Investment by Investment Reduction")
                if not investment_decreases.empty:
                    st.dataframe(investment_decreases.style.format({'Investment Decrease': '£{:,.0f}'}))
                else:
                    st.write("No instances found")

        # Display preview of the data
        st.header("Data Preview")
        st.dataframe(df.head())

if __name__ == "__main__":
    main()
