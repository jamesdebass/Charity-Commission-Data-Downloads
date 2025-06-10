import streamlit as st
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pandas as pd
import numpy as np
import io
import time
import re
import traceback
from datetime import datetime
import openpyxl.styles
import concurrent.futures
import functools
from threading import Lock
from typing import Dict, List, Any, Optional, Tuple, Union, Callable

# Import API keys
from config import PRIMARY_API_KEY, SECONDARY_API_KEY

# Set up Streamlit page configuration
st.set_page_config(page_title="Charity Commission Data Extractor", layout="wide")

# Title and description
st.title("Charity Commission Data Extractor")
st.markdown("""
This application extracts data from the Charity Commission API for a list of charities and exports it to Excel.
""")

# API configuration
API_BASE_URL = "https://api.charitycommission.gov.uk/register/api/"

#######################
# UTILITY CLASSES
#######################

class ValidationUtils:
    """Utility class for validating inputs and data."""
    
    @staticmethod
    def validate_charity_number(reg_number: str) -> bool:
        """Validate charity registration number format."""
        if not reg_number or not isinstance(reg_number, str):
            return False
        # UK charity numbers are typically 6-8 digits
        return bool(re.match(r'^\d{5,8}$', reg_number))
    
    @staticmethod
    def validate_api_parameters(endpoint: str) -> bool:
        """Validate API endpoint format."""
        if not endpoint or not isinstance(endpoint, str):
            return False
            
        # Validate endpoint format
        valid_endpoints = [
            "charitydetails", "charityfinancialhistory", "charityassetsliabilities",
            "charitywhowhathow", "charityothernames", "charityotherregulators",
            "charityaoolocalauthority", "charityaooregion"
        ]
        
        endpoint_prefix = endpoint.split('/')[0] if '/' in endpoint else endpoint
        return endpoint_prefix in valid_endpoints
    
    @staticmethod
    def safe_float_conversion(value, default=None):
        """Safely convert a value to float."""
        try:
            return float(value) if value is not None else default
        except (ValueError, TypeError):
            return default


class SessionStateManager:
    """Centralized manager for Streamlit session state access."""
    
    @staticmethod
    def get_api_config() -> Dict:
        """Get API configuration from session state."""
        return {
            'use_secondary_key': st.session_state.get('use_secondary_key', False),
            'enable_caching': st.session_state.get('enable_caching', True),
            'max_workers': st.session_state.get('max_workers', 10)
        }
    
    @staticmethod
    def get_data_selection() -> Dict:
        """Get data selection options from session state."""
        return {
            'include_basic': st.session_state.get('include_basic', True),
            'include_financial': st.session_state.get('include_financial', True),
            'include_classification': st.session_state.get('include_classification', False),
            'include_risk': st.session_state.get('include_risk', True)
        }
    
    @staticmethod
    def with_api_config(func: Callable) -> Callable:
        """Decorator to inject API config into function."""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            api_config = SessionStateManager.get_api_config()
            # Get the function's parameter names
            import inspect
            param_names = inspect.signature(func).parameters.keys()
            
            # Only add config parameters if they're not already provided AND the function accepts them
            for key, value in api_config.items():
                if key not in kwargs and key in param_names:
                    kwargs[key] = value
            return func(*args, **kwargs)
        return wrapper
class RateLimiter:
    """Rate limiter to prevent exceeding API rate limits."""
    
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


class ErrorHandler:
    """Centralized error handling and logging."""
    
    def __init__(self):
        self.error_lock = Lock()
        self.errors = []
    
    def log_error(self, message: str) -> None:
        """Thread-safe error logging that doesn't call Streamlit directly."""
        with self.error_lock:
            self.errors.append(message)
    
    def get_errors(self) -> List[str]:
        """Get all logged errors."""
        return self.errors
    
    def clear_errors(self) -> None:
        """Clear all logged errors."""
        with self.error_lock:
            self.errors = []
    
    @staticmethod
    def safe_operation(func: Callable) -> Callable:
        """Decorator for safely executing operations with proper error handling."""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                error_handler.log_error(f"Error in {func.__name__}: {str(e)}")
                return None
        return wrapper


# Initialize error handler and rate limiter
error_handler = ErrorHandler()
rate_limiter = RateLimiter(max_calls_per_second=20)


class CharityAPIClient:
    """Client for interacting with the Charity Commission API."""
    
    def __init__(self):
        self.session = requests.Session()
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
        self.session.mount("https://", adapter)
        self.cache = {}
    
    @rate_limiter
    def make_api_request(self, endpoint: str, params: Optional[Dict] = None,
                         use_secondary_key: Optional[bool] = None, enable_caching: Optional[bool] = None) -> Optional[Dict]:
        """Make a request to the Charity Commission API with connection pooling, retries, and caching."""
        print(f"Making API request to endpoint: {endpoint}")
        
        # Validate endpoint
        if not ValidationUtils.validate_api_parameters(endpoint):
            error_handler.log_error(f"Invalid API endpoint: {endpoint}")
            print(f"Invalid API endpoint: {endpoint}")
            return None
            
        url = f"{API_BASE_URL}{endpoint}"
        print(f"Full URL: {url}")
        
        # Get session state values if not provided
        if use_secondary_key is None:
            use_secondary_key = st.session_state.get('use_secondary_key', False)
        if enable_caching is None:
            enable_caching = st.session_state.get('enable_caching', True)
        
        # Set up headers
        headers = {
            'Ocp-Apim-Subscription-Key': SECONDARY_API_KEY if use_secondary_key else PRIMARY_API_KEY
        }
        print(f"Using {'secondary' if use_secondary_key else 'primary'} API key")
        
        # Check cache if enabled
        if enable_caching:
            cache_key = f"{endpoint}_{str(params)}"
            if cache_key in self.cache:
                print(f"Cache hit for {endpoint}")
                return self.cache[cache_key]
        
        try:
            print(f"Sending request to {url}")
            response = self.session.get(url, params=params, headers=headers, timeout=10)
            print(f"Response status code: {response.status_code}")
            response.raise_for_status()  # Raise an exception for HTTP errors
            result = response.json()
            print(f"Response parsed successfully")
            
            # Cache the result if caching is enabled
            if enable_caching:
                cache_key = f"{endpoint}_{str(params)}"
                self.cache[cache_key] = result
                print(f"Result cached for {endpoint}")
                
            return result
        except requests.exceptions.RequestException as e:
            error_handler.log_error(f"API request error for {endpoint}: {str(e)}")
            print(f"API request error for {endpoint}: {str(e)}")
            return None
    
    def get_charity_data(self, endpoint_type: str, reg_number: str, suffix: str = "0",
                         use_secondary_key: Optional[bool] = None, enable_caching: Optional[bool] = None) -> Optional[Dict]:
        """Unified method to get charity data of any type."""
        print(f"Getting {endpoint_type} data for charity {reg_number}")
        
        # Validate charity number
        if not ValidationUtils.validate_charity_number(reg_number):
            error_handler.log_error(f"Invalid charity number: {reg_number}")
            print(f"Invalid charity number: {reg_number}")
            return None
            
        # Map endpoint type to actual endpoint
        endpoint_map = {
            'details': f"charitydetails/{reg_number}/{suffix}",
            'other_names': f"charityothernames/{reg_number}/{suffix}",
            'other_regulators': f"charityotherregulators/{reg_number}/{suffix}",
            'financial': f"charityfinancialhistory/{reg_number}/{suffix}",
            'assets': f"charityassetsliabilities/{reg_number}/{suffix}",
            'classification': f"charitywhowhathow/{reg_number}/{suffix}",
            'local_authorities': f"charityaoolocalauthority/{reg_number}/{suffix}",
            'regions': f"charityaooregion/{reg_number}/{suffix}"
        }
        
        # Get the endpoint URL
        if endpoint_type not in endpoint_map:
            error_handler.log_error(f"Invalid endpoint type: {endpoint_type}")
            print(f"Invalid endpoint type: {endpoint_type}")
            return None
            
        endpoint = endpoint_map[endpoint_type]
        print(f"Using endpoint: {endpoint}")
        
        # Make the API request
        result = self.make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
        print(f"API request result: {'Success' if result else 'Failed'}")
        return result
# Initialize API client
api_client = CharityAPIClient()

#######################
# CHARITY DATA FUNCTIONS
#######################

@SessionStateManager.with_api_config
def get_charity_details(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get basic details for a charity."""
    return api_client.get_charity_data('details', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_other_names(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get other names (including working names) for a charity."""
    return api_client.get_charity_data('other_names', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_other_regulators(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get other regulators information for a charity."""
    return api_client.get_charity_data('other_regulators', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_financial(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get financial information for a charity."""
    return api_client.get_charity_data('financial', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_assets(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get assets and liabilities for a charity."""
    return api_client.get_charity_data('assets', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_classification(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get classification data for a charity."""
    return api_client.get_charity_data('classification', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_local_authorities(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get local authority information for a charity."""
    return api_client.get_charity_data('local_authorities', reg_number, suffix, use_secondary_key, enable_caching)

@SessionStateManager.with_api_config
def get_charity_regions(reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
    """Get region information for a charity."""
    return api_client.get_charity_data('regions', reg_number, suffix, use_secondary_key, enable_caching)

#######################
# FINANCIAL CALCULATIONS
#######################

class FinancialDataValidator:
    """Validator for financial data and calculations."""
    
    @staticmethod
    def validate_ratio_inputs(numerator, denominator):
        """Validate inputs for ratio calculations."""
        if not all(x is not None for x in [numerator, denominator]):
            return False, None, None
            
        try:
            num = float(numerator)
            denom = float(denominator)
            if denom == 0:
                return False, num, denom
            return True, num, denom
        except (ValueError, TypeError):
            return False, None, None
    
    @staticmethod
    def calculate_ratio(numerator, denominator, default=None):
        """Calculate ratio with validation."""
        is_valid, num, denom = FinancialDataValidator.validate_ratio_inputs(numerator, denominator)
        if not is_valid or num is None or denom is None:
            return default
        return num / denom
    
    @staticmethod
    def validate_financial_data_point(value, min_value=None, max_value=None):
        """Validate a financial data point."""
        if value is None:
            return False, None
            
        try:
            value = float(value)
            
            # Apply boundary checks if specified
            if min_value is not None and value < min_value:
                return False, None
            if max_value is not None and value > max_value:
                return False, None
                
            return True, value
        except (ValueError, TypeError):
            return False, None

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
    ratios['current_ratio'] = FinancialDataValidator.calculate_ratio(other_assets, total_liabilities)
    
    # Calculate Long-term Financial Stability
    ratios['financial_stability'] = FinancialDataValidator.calculate_ratio(long_term_investments, total_liabilities)
    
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
    ratios['program_efficiency'] = FinancialDataValidator.calculate_ratio(exp_charitable, exp_total)
    
    # Calculate Fundraising Efficiency
    ratios['fundraising_efficiency'] = FinancialDataValidator.calculate_ratio(exp_fundraising, inc_donations)
    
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

@ErrorHandler.safe_operation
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
#######################
# CHARITY DATA PROCESSING
#######################

def process_single_charity(reg_number, include_basic=True, include_financial=True, 
                          include_classification=False, include_risk=True, 
                          use_secondary_key=None, enable_caching=None):
    """Process data for a single charity registration number."""
    # Initialize charity record
    charity_record = {}
    
    # Get basic details
    details = get_charity_details(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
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
    other_names = get_charity_other_names(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    if other_names:
        # Filter for working names (name_type = "W")
        working_names = [name.get('other_name') for name in other_names if name.get('name_type') == 'W']
        charity_record['Working Names'] = '; '.join(working_names) if working_names else ''
    
    # Get other regulators
    other_regulators = get_charity_other_regulators(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    if other_regulators:
        regulator_descs = [reg.get('regulator_desc') for reg in other_regulators]
        charity_record['Other Regulators'] = '; '.join(regulator_descs) if regulator_descs else ''
    
    # Get local authority data
    if include_basic:
        local_authorities = get_charity_local_authorities(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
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
        classifications = get_charity_classification(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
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
        financials = get_charity_financial(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
        assets = get_charity_assets(reg_number, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
        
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
    # Get UI selections from session state
    api_config = SessionStateManager.get_api_config()
    data_selection = SessionStateManager.get_data_selection()
    
    include_basic = data_selection.get('include_basic', True)
    include_financial = data_selection.get('include_financial', True)
    include_classification = data_selection.get('include_classification', False)
    include_risk = data_selection.get('include_risk', True)
    max_workers = api_config.get('max_workers', 10)
    use_secondary_key = api_config.get('use_secondary_key', False)
    enable_caching = api_config.get('enable_caching', True)
    
    # Clear any previous errors
    error_handler.clear_errors()
    
    # Initialize progress display with more visibility
    st.markdown("#### Processing Progress:")
    progress_container = st.container()
    with progress_container:
        progress_bar = st.progress(0)
        status_text = st.empty()
        status_text.info("Preparing to process charities...")
    
    # Use a dictionary to store progress information to avoid nonlocal issues
    progress_info = {
        'processed_count': 0,
        'total_count': len(reg_numbers),
        'last_update_time': time.time()
    }
    update_interval = 0.2  # Update UI more frequently (5 times per second)
    
    print(f"Starting to process {len(reg_numbers)} charities")
    
    # Process charities in parallel
    charity_data = []
    processing_errors = []
    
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
            
            # Update progress counter (thread-safe with lock)
            with error_handler.error_lock:  # Reuse the error lock for thread safety
                # Update the processed count
                progress_info['processed_count'] += 1
                
                # Calculate progress
                progress = progress_info['processed_count'] / progress_info['total_count']
                
                # Get current time for throttling updates
                current_time = time.time()
                
                # Print debug info for every charity to see if processing continues
                print(f"Processed charity {reg_number} - Count: {progress_info['processed_count']}/{progress_info['total_count']}")
                
                # Update UI more frequently (every 5 records) to show progress
                if (progress_info['processed_count'] % 5 == 0 or
                    progress_info['processed_count'] == progress_info['total_count']) and \
                   (current_time - progress_info['last_update_time']) >= 0.2:  # Reduced throttling to 0.2 seconds
                    # These UI updates will still generate warnings, but the app should continue
                    print(f"Progress update: {progress_info['processed_count']}/{progress_info['total_count']} ({progress:.1%})")
                    
                    # We'll still try to update the UI, accepting that it might generate warnings
                    try:
                        progress_bar.progress(progress)
                        status_text.info(f"Processed {progress_info['processed_count']} of {progress_info['total_count']} charities ({progress:.1%})")
                        progress_info['last_update_time'] = current_time
                    except Exception as e:
                        print(f"Error updating progress: {str(e)}")
    
    # Display any API errors that occurred during processing
    api_errors = error_handler.get_errors()
    if api_errors:
        st.warning(f"There were {len(api_errors)} API errors during processing. Some data may be incomplete.")
        with st.expander("View API Errors"):
            for error in api_errors:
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
    all_cols = basic_cols + class_cols + financial_cols
    existing_cols = [col for col in all_cols if col in df.columns]
    df = df[existing_cols]
    
    return df
#######################
# EXCEL FORMATTING
#######################

class ExcelFormatter:
    """Formatter for Excel worksheets."""
    
    def __init__(self, worksheet):
        self.worksheet = worksheet
        
    def format_column(self, column_letter, format_type, **kwargs):
        """Format a column based on its type."""
        # Get formatting method based on type
        format_methods = {
            'currency': self._format_currency,
            'percentage': self._format_percentage,
            'date': self._format_date,
            'risk_level': self._format_risk_level,
            'text': self._format_text,
            'number': self._format_number
        }
        
        formatter = format_methods.get(format_type)
        if formatter:
            formatter(column_letter, **kwargs)
    
    def _format_currency(self, column_letter, start_row=2, **kwargs):
        """Format column as currency."""
        for cell in self.worksheet[column_letter][start_row-1:]:
            if cell.value:
                try:
                    cell.value = float(cell.value)
                    cell.number_format = kwargs.get('format', '£#,##0;[Red]-£#,##0')
                except (ValueError, TypeError):
                    pass
    
    def _format_percentage(self, column_letter, start_row=2, **kwargs):
        """Format column as percentage."""
        for cell in self.worksheet[column_letter][start_row-1:]:
            if cell.value:
                try:
                    cell.value = float(cell.value)
                    cell.number_format = kwargs.get('format', '0.0%')
                except (ValueError, TypeError):
                    pass
    
    def _format_date(self, column_letter, start_row=2, **kwargs):
        """Format column as date."""
        for cell in self.worksheet[column_letter][start_row-1:]:
            if cell.value:
                try:
                    if isinstance(cell.value, str):
                        cell.value = datetime.strptime(cell.value, '%Y-%m-%d')
                    cell.number_format = kwargs.get('format', 'dd-mmm-yyyy')
                except (ValueError, TypeError):
                    pass
    
    def _format_risk_level(self, column_letter, start_row=2, **kwargs):
        """Format column as risk level with conditional formatting."""
        for cell in self.worksheet[column_letter][start_row-1:]:
            if cell.value:
                if cell.value == 'High':
                    cell.fill = openpyxl.styles.PatternFill(start_color='FFCCCC', end_color='FFCCCC', fill_type='solid')
                elif cell.value == 'Medium':
                    cell.fill = openpyxl.styles.PatternFill(start_color='FFFFCC', end_color='FFFFCC', fill_type='solid')
                elif cell.value == 'Low':
                    cell.fill = openpyxl.styles.PatternFill(start_color='CCFFCC', end_color='CCFFCC', fill_type='solid')
    
    def _format_text(self, column_letter, start_row=2, **kwargs):
        """Format column as text."""
        for cell in self.worksheet[column_letter][start_row-1:]:
            if cell.value:
                cell.number_format = '@'
    
    def _format_number(self, column_letter, start_row=2, **kwargs):
        """Format column as number."""
        for cell in self.worksheet[column_letter][start_row-1:]:
            if cell.value:
                try:
                    cell.value = float(cell.value)
                    cell.number_format = kwargs.get('format', '0.00')
                except (ValueError, TypeError):
                    pass
    
    def apply_column_config(self, column_config):
        """Apply formatting based on configuration dictionary."""
        for idx, (col_name, config) in enumerate(column_config.items(), start=1):
            col_letter = get_column_letter(idx)
            self.format_column(col_letter, **config)


def get_column_letter(n):
    """Convert column number to Excel column letter (A, B, C, ..., Z, AA, AB, etc.)"""
    result = ""
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result


def export_to_excel(df):
    """Export dataframe to an Excel file with proper formatting."""
    output = io.BytesIO()
    
    # Check if dataframe is empty
    if df.empty:
        # Create a simple Excel file with a message
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Create an empty dataframe with a message
            empty_df = pd.DataFrame({"Message": ["No charity data was retrieved. Please check the charity numbers and try again."]})
            empty_df.to_excel(writer, sheet_name='No Data', index=False)
        return output.getvalue()
    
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
        
        # Only create a table if we have data
        if data_rows > 1 and data_cols > 0:
            table_ref = f"A1:{get_column_letter(data_cols)}{data_rows}"
            
            # Create a table
            try:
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
            except ValueError as e:
                # Log the error but continue without table formatting
                print(f"Error creating Excel table: {str(e)}")
        
        # Apply text wrapping to header row
        for cell in worksheet[1]:
            cell.alignment = openpyxl.styles.Alignment(wrap_text=True, vertical='center')
        
        # Create formatter for the worksheet
        formatter = ExcelFormatter(worksheet)
        
        # Define column formatting configuration
        column_config = {}
        
        # Apply formatting to specific columns
        for idx, col in enumerate(df.columns, start=1):
            col_letter = get_column_letter(idx)
            
            # Format Charity Number as text
            if col == 'Charity Number':
                formatter.format_column(col_letter, 'text')
            
            # Format Current Ratio with 2 decimals
            elif col == 'Current Ratio':
                formatter.format_column(col_letter, 'number', format='0.00')
            
            # Format Financial Stability Ratio with 2 decimals
            elif col == 'Financial Stability Ratio':
                formatter.format_column(col_letter, 'number', format='0.00')
            
            # Format Surplus % as percentage with 1 decimal
            elif col == 'Surplus %':
                formatter.format_column(col_letter, 'percentage', format='0.0%')
            
            # Format Fundraising Efficiency with 2 decimals
            elif col == 'Fundraising Efficiency':
                formatter.format_column(col_letter, 'number', format='0.00')
            
            # Format Net Asset Position as currency
            elif col == 'Net Asset Position':
                formatter.format_column(col_letter, 'currency')
            
            # Format Pension Fund Position as currency
            elif col == 'Pension Fund Position':
                formatter.format_column(col_letter, 'currency')
            
            # Format Risk Score as integer
            elif col == 'Risk Score':
                formatter.format_column(col_letter, 'number', format='0')
            
            # Format Risk Level with conditional formatting
            elif col == 'Risk Level':
                formatter.format_column(col_letter, 'risk_level')
            
            # Format financial columns as currency
            elif any(x in col for x in ['Income', 'Expenditure', 'Assets', 'Liabilities']):
                formatter.format_column(col_letter, 'currency')
            
            # Format date columns
            elif col in date_columns:
                formatter.format_column(col_letter, 'date')
            
            # Set column widths
            if col in ['Current Ratio', 'Financial Stability Ratio', 'Net Asset Position', 
                      'Fundraising Efficiency', 'Surplus %', 'Pension Fund Position']:
                worksheet.column_dimensions[col_letter].width = 10
            else:
                # Auto-adjust other column widths
                max_length = max(
                    df[col].astype(str).apply(len).max() if not df.empty else 0,  # max length of values
                    len(str(col))  # length of column name
                )
                # Set column width (min 10, max 50)
                worksheet.column_dimensions[col_letter].width = max(min(max_length + 2, 50), 10)
    
    # Get the Excel file as bytes
    excel_data = output.getvalue()
    return excel_data
#######################
# MAIN APPLICATION
#######################

def main():
    """Main function to run the Charity Commission Data Extractor application."""
    # Initialize session state variables if they don't exist
    if 'use_secondary_key' not in st.session_state:
        st.session_state.use_secondary_key = False
    if 'enable_caching' not in st.session_state:
        st.session_state.enable_caching = True
    if 'include_basic' not in st.session_state:
        st.session_state.include_basic = True
    if 'include_financial' not in st.session_state:
        st.session_state.include_financial = True
    if 'include_classification' not in st.session_state:
        st.session_state.include_classification = False
    if 'include_risk' not in st.session_state:
        st.session_state.include_risk = True
    if 'max_workers' not in st.session_state:
        st.session_state.max_workers = 10
    
    # API configuration section
    st.sidebar.header("API Configuration")
    api_col, perf_col = st.sidebar.columns(2)
    
    with api_col:
        st.session_state.use_secondary_key = st.checkbox(
            "Use Secondary API Key", 
            value=st.session_state.use_secondary_key,
            help="Switch to secondary API key if primary key is rate limited"
        )
    
    with perf_col:
        st.session_state.enable_caching = st.checkbox(
            "Enable API Caching", 
            value=st.session_state.enable_caching,
            help="Cache API responses to reduce API calls"
        )
        
        st.session_state.max_workers = st.slider(
            "Max Parallel Requests",
            min_value=1,
            max_value=50,
            value=st.session_state.max_workers,
            help="Number of parallel API requests. Higher values may improve speed but increase rate limit risk."
        )
    
    # Data selection section
    st.sidebar.header("Data Selection")
    st.session_state.include_basic = st.sidebar.checkbox("Include Basic Details", value=st.session_state.include_basic)
    st.session_state.include_financial = st.sidebar.checkbox("Include Financial Data", value=st.session_state.include_financial)
    st.session_state.include_classification = st.sidebar.checkbox("Include Classification Data", value=st.session_state.include_classification)
    st.session_state.include_risk = st.sidebar.checkbox("Include Risk Analysis", value=st.session_state.include_risk)
    
    # Input section
    st.header("Input Charity Numbers")
    
    input_method = st.radio(
        "Input Method",
        ["Enter Numbers", "Upload File"],
        horizontal=True
    )
    
    charity_numbers = []
    
    if input_method == "Enter Numbers":
        charity_input = st.text_area(
            "Enter charity registration numbers (one per line)",
            height=150,
            help="Enter one charity registration number per line. For example: 1234567"
        )
        
        if charity_input:
            # Process input to extract valid charity numbers
            lines = charity_input.strip().split('\n')
            for line in lines:
                # Extract numbers from the line
                numbers = re.findall(r'\b\d{5,8}\b', line)
                charity_numbers.extend(numbers)
    else:
        uploaded_file = st.file_uploader(
            "Upload a file with charity numbers (TXT or CSV)",
            type=["txt", "csv"],
            help="Upload a file with one charity number per line"
        )
        
        if uploaded_file:
            try:
                # Read the file
                content = uploaded_file.read().decode('utf-8')
                lines = content.strip().split('\n')
                
                # Extract charity numbers
                for line in lines:
                    # Extract numbers from the line
                    numbers = re.findall(r'\b\d{5,8}\b', line)
                    charity_numbers.extend(numbers)
            except Exception as e:
                st.error(f"Error reading file: {str(e)}")
    
    # Remove duplicates and sort
    charity_numbers = sorted(list(set(charity_numbers)))
    
    # Display the count of valid charity numbers
    if charity_numbers:
        st.success(f"Found {len(charity_numbers)} valid charity numbers")
    
    # Process button
    if st.button("Process Charity Data", disabled=len(charity_numbers) == 0):
        st.write(f"Button clicked with {len(charity_numbers)} charity numbers")
        print(f"Button clicked with {len(charity_numbers)} charity numbers")
        
        # Removed check for large numbers as per user request
        
        try:
            # Create a container for the progress bar
            progress_container = st.empty()
            
            # Force a UI refresh before starting processing
            st.empty()
            
            # Add a delay to ensure UI updates
            import time
            time.sleep(1)
            
            # Process the charity data
            print(f"About to process {len(charity_numbers)} charity numbers")
            df = process_charity_data(charity_numbers)
            print(f"Processed data: {len(df)} rows returned")
            
            # Update the progress container to show completion
            progress_container.markdown(f"""
            <div style="padding: 10px; background-color: #d1e7dd; border-radius: 5px;">
                <p>✅ Processing complete! {len(df)} charities processed successfully.</p>
            </div>
            """, unsafe_allow_html=True)
            
            # Store the dataframe in session state
            st.session_state.charity_df = df
            
            # Export to Excel
            excel_data = export_to_excel(df)
            
            # Create a download button for the Excel file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            st.download_button(
                label="Download Excel Report",
                data=excel_data,
                file_name=f"charity_data_{timestamp}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except Exception as e:
            st.error(f"Error processing charity data: {str(e)}")
            st.error(traceback.format_exc())
    
    # Display results if available
    if 'charity_df' in st.session_state and not st.session_state.charity_df.empty:
        df = st.session_state.charity_df
        
        # Create tabs for different views
        tab1, tab2, tab3, tab4 = st.tabs(["Overview", "Financial Data", "Risk Analysis", "Raw Data"])
        
        with tab1:
            # Overview tab
            st.subheader("Charity Overview")
            
            # Display basic info
            overview_cols = ['Charity Number', 'Charity Name', 'Registration Date', 'Website', 'Email', 'Phone']
            if all(col in df.columns for col in overview_cols):
                st.dataframe(df[overview_cols], use_container_width=True)
        
        with tab2:
            # Financial Data tab
            st.subheader("Financial Data")
            
            # Get financial columns for the most recent year
            financial_cols = ['Charity Number', 'Charity Name']
            year_cols = [col for col in df.columns if ' - Year 1' in col]
            if year_cols:
                financial_df = df[financial_cols + year_cols]
                st.dataframe(financial_df, use_container_width=True)
            else:
                st.info("No financial data available")
        
        with tab3:
            # Risk Analysis tab
            st.subheader("Risk Analysis")
            
            risk_cols = ['Charity Number', 'Charity Name', 'Risk Level', 'Risk Score', 'Risk Factors',
                         'Current Ratio', 'Financial Stability Ratio', 'Net Asset Position',
                         'Pension Fund Position', 'Fundraising Efficiency', 'Surplus %']
            
            if all(col in df.columns for col in ['Risk Level', 'Risk Score']):
                # Create a copy with risk level as category for sorting
                risk_df = df[risk_cols].copy()
                risk_df['Risk Level'] = pd.Categorical(risk_df['Risk Level'], 
                                                     categories=['High', 'Medium', 'Low'], 
                                                     ordered=True)
                risk_df = risk_df.sort_values('Risk Level')
                
                # Display with conditional formatting
                st.dataframe(
                    risk_df,
                    use_container_width=True,
                    column_config={
                        "Risk Level": st.column_config.SelectboxColumn(
                            "Risk Level",
                            help="Overall risk assessment",
                            width="medium",
                            options=["High", "Medium", "Low"],
                        ),
                        "Risk Score": st.column_config.NumberColumn(
                            "Risk Score",
                            help="Numerical risk score (higher = more risk factors)",
                            format="%d",
                        ),
                        "Current Ratio": st.column_config.NumberColumn(
                            "Current Ratio",
                            help="Current Assets / Current Liabilities",
                            format="%.2f",
                        ),
                        "Surplus %": st.column_config.NumberColumn(
                            "Surplus %",
                            help="(Income - Expenditure) / Income",
                            format="%.1f%%",
                        ),
                    }
                )
                
                # Risk level distribution
                st.subheader("Risk Level Distribution")
                risk_counts = risk_df['Risk Level'].value_counts().reset_index()
                risk_counts.columns = ['Risk Level', 'Count']
                
                # Create a bar chart
                st.bar_chart(risk_counts.set_index('Risk Level'))
        
        with tab4:
            # Raw Data tab
            st.subheader("Raw Data")
            st.dataframe(df, use_container_width=True)
            
            # Add a download button for CSV
            csv = df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name="charity_data.csv",
                mime="text/csv"
            )


if __name__ == "__main__":
    main()