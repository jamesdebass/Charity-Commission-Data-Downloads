# Refactoring Plan for charity_data_extractor.py

## Overview

This document outlines a comprehensive plan for refactoring the `charity_data_extractor.py` file to address code redundancy and improve validation. The refactoring will maintain the same functionality while making the code more maintainable, readable, and robust.

## 1. Code Redundancy Issues

### 1.1 Duplicate API Functions

**Current Issue:**
- Two parallel sets of nearly identical functions exist:
  - Global functions (get_charity_details, get_charity_financial, etc.)
  - Thread-local functions (thread_safe_get_charity_details, etc.) defined inside process_single_charity

**Refactoring Solution:**
- Create a unified API client class that handles both global and thread-local contexts
- Implement a factory pattern to generate API functions with consistent parameters
- Use function parameters instead of duplicating functions

```mermaid
classDiagram
    class CharityAPIClient {
        +get_charity_data(endpoint, reg_number, suffix, use_secondary_key, enable_caching)
        -make_api_request(endpoint, params, use_secondary_key, enable_caching)
    }
    
    CharityAPIClient --> "1" RateLimiter : uses
```

**Implementation Example:**

```python
class CharityAPIClient:
    def __init__(self, session=None):
        self.session = session or create_api_session()
        self.rate_limiter = RateLimiter(max_calls_per_second=20)
    
    def get_charity_data(self, endpoint_type, reg_number, suffix="0", use_secondary_key=None, enable_caching=None):
        """Unified method to get charity data of any type."""
        # Map endpoint type to actual endpoint
        endpoint_map = {
            'details': f"charitydetails/{reg_number}/{suffix}",
            'financial': f"charityfinancialhistory/{reg_number}/{suffix}",
            'assets': f"charityassetsliabilities/{reg_number}/{suffix}",
            'classification': f"charitywhowhathow/{reg_number}/{suffix}",
            'other_names': f"charityothernames/{reg_number}/{suffix}",
            'other_regulators': f"charityotherregulators/{reg_number}/{suffix}",
            'local_authorities': f"charityaoolocalauthority/{reg_number}/{suffix}",
            'regions': f"charityaooregion/{reg_number}/{suffix}"
        }
        
        endpoint = endpoint_map.get(endpoint_type)
        if not endpoint:
            raise ValueError(f"Unknown endpoint type: {endpoint_type}")
            
        return self.make_api_request(endpoint, use_secondary_key=use_secondary_key, enable_caching=enable_caching)
    
    @rate_limiter
    def make_api_request(self, endpoint, params=None, use_secondary_key=None, enable_caching=None):
        """Make a request to the Charity Commission API with connection pooling, retries, and caching."""
        # Implementation similar to current make_api_request but with validation
```

### 1.2 Repetitive Session State Access

**Current Issue:**
- The same session state values (use_secondary_key, enable_caching) are repeatedly retrieved in multiple functions

**Refactoring Solution:**
- Create a SessionStateManager class to centralize access to session state
- Implement a context manager pattern to retrieve session state values once and pass them to functions

```mermaid
classDiagram
    class SessionStateManager {
        +get_api_config()
        +get_data_selection()
        +get_processing_config()
    }
    
    SessionStateManager --> CharityAPIClient : configures
```

**Implementation Example:**

```python
class SessionStateManager:
    @staticmethod
    def get_api_config():
        """Get API configuration from session state."""
        return {
            'use_secondary_key': st.session_state.get('use_secondary_key', False),
            'enable_caching': st.session_state.get('enable_caching', True),
            'max_workers': st.session_state.get('max_workers', 10)
        }
    
    @staticmethod
    def get_data_selection():
        """Get data selection options from session state."""
        return {
            'include_basic': st.session_state.get('include_basic', True),
            'include_financial': st.session_state.get('include_financial', True),
            'include_classification': st.session_state.get('include_classification', False),
            'include_risk': st.session_state.get('include_risk', True)
        }
    
    @staticmethod
    def with_api_config(func):
        """Decorator to inject API config into function."""
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            api_config = SessionStateManager.get_api_config()
            return func(*args, **{**kwargs, **api_config})
        return wrapper
```

### 1.3 Similar Try-Except Blocks

**Current Issue:**
- Nearly identical error handling patterns throughout the code
- Repetitive try-except blocks for type conversion and validation

**Refactoring Solution:**
- Create utility functions for common error handling patterns
- Implement decorators for common try-except patterns
- Centralize error handling logic

```mermaid
flowchart TD
    A[Function with try-except] --> B{Use decorator?}
    B -->|Yes| C[Apply error handling decorator]
    B -->|No| D[Use utility function]
    C --> E[Simplified function code]
    D --> E
```

**Implementation Example:**

```python
def safe_float_conversion(value, default=None):
    """Safely convert a value to float."""
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default

def safe_operation(func):
    """Decorator for safely executing operations with proper error handling."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            log_error(f"Error in {func.__name__}: {str(e)}")
            return None
    return wrapper

@safe_operation
def calculate_ratio(numerator, denominator):
    """Calculate ratio with safe division."""
    num = safe_float_conversion(numerator)
    denom = safe_float_conversion(denominator)
    
    if num is None or denom is None or denom == 0:
        return None
        
    return num / denom
```

### 1.4 Repetitive Excel Formatting

**Current Issue:**
- Similar formatting code blocks repeated for different column types

**Refactoring Solution:**
- Create a ExcelFormatter class with methods for different formatting types
- Use a configuration-based approach to specify formatting rules
- Implement a strategy pattern for different formatting types

```mermaid
classDiagram
    class ExcelFormatter {
        +format_currency(worksheet, column)
        +format_percentage(worksheet, column)
        +format_date(worksheet, column)
        +format_risk_level(worksheet, column)
        +apply_formatting(worksheet, column_config)
    }
```

**Implementation Example:**

```python
class ExcelFormatter:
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
    
    # Similar methods for other format types...
    
    def apply_column_config(self, column_config):
        """Apply formatting based on configuration dictionary."""
        for idx, (col_name, config) in enumerate(column_config.items(), start=1):
            col_letter = get_column_letter(idx)
            self.format_column(col_letter, **config)
```

## 2. Validation Improvements

### 2.1 Input Parameter Validation

**Current Issue:**
- Minimal validation of input parameters before API calls
- No validation of charity number format
- No validation of optional parameters

**Refactoring Solution:**
- Create a `ValidationUtils` class with methods for validating different types of inputs
- Implement charity number format validation using regex patterns
- Add parameter type checking and boundary validation

```python
class ValidationUtils:
    @staticmethod
    def validate_charity_number(reg_number):
        """Validate charity registration number format."""
        if not reg_number or not isinstance(reg_number, str):
            return False
        # UK charity numbers are typically 6-8 digits
        return bool(re.match(r'^\d{5,8}$', reg_number))
    
    @staticmethod
    def validate_api_parameters(endpoint, params):
        """Validate API endpoint and parameters."""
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
```

### 2.2 API Response Validation

**Current Issue:**
- API responses are used without validating structure or content
- No handling of malformed responses
- Missing fields are not detected early

**Refactoring Solution:**
- Implement response schema validation
- Add response integrity checks
- Create response transformation utilities to handle missing or malformed data

```mermaid
flowchart TD
    A[API Request] --> B[Response Received]
    B --> C{Schema Valid?}
    C -->|Yes| D[Transform Response]
    C -->|No| E[Handle Invalid Response]
    D --> F[Return Validated Data]
    E --> G[Return Default/Error]
```

**Implementation Example:**

```python
class ResponseValidator:
    @staticmethod
    def validate_charity_details(response):
        """Validate charity details response."""
        if not response:
            return False, "Empty response"
            
        required_fields = ['reg_charity_number', 'charity_name']
        for field in required_fields:
            if field not in response:
                return False, f"Missing required field: {field}"
                
        return True, "Valid response"
    
    @staticmethod
    def validate_financial_data(response):
        """Validate financial data response."""
        if not response:
            return False, "Empty response"
            
        # Check if response is a list
        if not isinstance(response, list):
            return False, "Expected list of financial records"
            
        return True, "Valid response"
    
    @staticmethod
    def transform_response(response, response_type, default=None):
        """Transform and validate response based on type."""
        # Get validation method based on response type
        validation_methods = {
            'details': ResponseValidator.validate_charity_details,
            'financial': ResponseValidator.validate_financial_data,
            # Add other validation methods...
        }
        
        validator = validation_methods.get(response_type)
        if not validator:
            return default
            
        is_valid, message = validator(response)
        if not is_valid:
            log_error(f"Invalid response: {message}")
            return default
            
        return response
```

### 2.3 Financial Data Validation

**Current Issue:**
- Financial calculations proceed without validating data types
- Division by zero errors are handled inconsistently
- Missing financial data causes unpredictable behavior

**Refactoring Solution:**
- Create a `FinancialDataValidator` class to centralize validation logic
- Implement comprehensive type checking before calculations
- Add boundary checks for financial ratios

```python
class FinancialDataValidator:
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
    
    @staticmethod
    def calculate_financial_ratio(financial_data, asset_data, ratio_type):
        """Calculate a financial ratio with validation."""
        ratio_calculators = {
            'current_ratio': lambda: FinancialDataValidator._calculate_current_ratio(
                asset_data.get('assets_other_assets'),
                asset_data.get('assets_total_liabilities')
            ),
            'financial_stability': lambda: FinancialDataValidator._calculate_financial_stability(
                asset_data.get('assets_long_term_investment'),
                asset_data.get('assets_total_liabilities')
            ),
            # Add other ratio calculators...
        }
        
        calculator = ratio_calculators.get(ratio_type)
        if not calculator:
            return None
            
        return calculator()
    
    @staticmethod
    def _calculate_current_ratio(other_assets, total_liabilities):
        """Calculate current ratio with validation."""
        is_valid, num, denom = FinancialDataValidator.validate_ratio_inputs(other_assets, total_liabilities)
        if not is_valid:
            return None
        return num / denom
```

### 2.4 Excel Data Validation

**Current Issue:**
- Excel formatting proceeds without validating cell values
- Type conversion errors are handled inconsistently
- No validation of date formats

**Refactoring Solution:**
- Add data validation before Excel formatting
- Implement consistent type conversion with proper error handling
- Create a validation pipeline for Excel data

```mermaid
flowchart TD
    A[Raw Data] --> B[Type Validation]
    B --> C[Format Validation]
    C --> D[Boundary Validation]
    D --> E[Apply Excel Formatting]
```

**Implementation Example:**

```python
class ExcelDataValidator:
    @staticmethod
    def validate_excel_data(df):
        """Validate dataframe before Excel export."""
        # Create a copy to avoid modifying the original
        validated_df = df.copy()
        
        # Validate date columns
        date_columns = ['Registration Date'] + [col for col in df.columns if 'Period End Date' in col]
        for col in date_columns:
            if col in validated_df.columns:
                validated_df[col] = ExcelDataValidator._validate_dates(validated_df[col])
        
        # Validate numeric columns
        numeric_columns = [col for col in df.columns if any(x in col for x in ['Income', 'Expenditure', 'Assets', 'Liabilities'])]
        for col in numeric_columns:
            if col in validated_df.columns:
                validated_df[col] = ExcelDataValidator._validate_numeric(validated_df[col])
        
        # Validate ratio columns
        ratio_columns = ['Current Ratio', 'Financial Stability Ratio', 'Fundraising Efficiency']
        for col in ratio_columns:
            if col in validated_df.columns:
                validated_df[col] = ExcelDataValidator._validate_ratio(validated_df[col])
        
        return validated_df
    
    @staticmethod
    def _validate_dates(series):
        """Validate and format date series."""
        return pd.to_datetime(series, errors='coerce').dt.strftime('%d-%b-%Y')
    
    @staticmethod
    def _validate_numeric(series):
        """Validate numeric series."""
        return pd.to_numeric(series, errors='coerce')
    
    @staticmethod
    def _validate_ratio(series):
        """Validate ratio series."""
        numeric_series = pd.to_numeric(series, errors='coerce')
        # Apply reasonable bounds for ratios
        return numeric_series.where((numeric_series >= 0) & (numeric_series <= 100))
```

## 3. Implementation Plan

### Phase 1: Create Core Utility Classes

1. Create `CharityAPIClient` class
2. Implement `SessionStateManager` class
3. Create error handling utilities and decorators
4. Develop `ExcelFormatter` class
5. Implement `ValidationUtils` class

### Phase 2: Refactor API Functions

1. Replace duplicate API functions with unified approach
2. Update all references to use the new API client
3. Remove redundant code
4. Add input validation for API parameters

### Phase 3: Refactor Session State Access

1. Implement centralized session state access
2. Update functions to use the SessionStateManager
3. Remove redundant session state retrievals
4. Add validation for session state values

### Phase 4: Refactor Error Handling

1. Apply error handling decorators to functions with similar patterns
2. Replace repetitive try-except blocks with utility functions
3. Centralize error logging
4. Implement response validation

### Phase 5: Refactor Excel Formatting

1. Implement configuration-based formatting approach
2. Replace repetitive formatting code with ExcelFormatter methods
3. Simplify the export_to_excel function
4. Add Excel data validation

### Phase 6: Refactor Financial Calculations

1. Implement FinancialDataValidator
2. Replace repetitive calculation code with validated methods
3. Add comprehensive validation for financial data
4. Improve error handling for financial calculations

## 4. Benefits of Refactoring

1. **Reduced Code Size**: Eliminating redundancy will significantly reduce the codebase size
2. **Improved Maintainability**: Centralized logic makes future changes easier
3. **Better Testability**: Modular components are easier to test
4. **Enhanced Readability**: Cleaner code structure improves understanding
5. **Easier Extension**: Adding new features will require less code
6. **Improved Reliability**: Proper validation reduces unexpected errors
7. **Better Error Messages**: Specific validation failures provide clearer feedback
8. **Data Integrity**: Ensures calculations are performed on valid data

## 5. Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| Breaking existing functionality | Implement changes incrementally with testing after each phase |
| Performance impact | Monitor performance metrics before and after changes |
| Increased complexity | Ensure clear documentation and intuitive class/method names |
| Streamlit session state issues | Carefully test session state behavior with the new approach |
| Validation too strict | Implement progressive validation with appropriate fallbacks |

## 6. Next Steps

1. Review and approve the refactoring plan
2. Implement Phase 1 (Core Utility Classes)
3. Test the new utility classes
4. Proceed with subsequent phases
5. Conduct comprehensive testing after each phase
6. Document the refactored code