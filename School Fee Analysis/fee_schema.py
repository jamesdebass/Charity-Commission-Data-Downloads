#!/usr/bin/env python3
"""
Fee Schema Module

This module defines the structured schema for school fees, providing a standardized
format for representing different fee types, structures, and metadata extracted from
school websites and PDFs.

The schema is designed to handle various fee presentation patterns including:
- Year-by-year structure
- Year band structure
- Combined day and boarding fees
- Separate sundries sections

Features:
- Flexible schema that accommodates different fee structures
- Support for various fee types (tuition, boarding, extras)
- Tracking of fee attributes (VAT status, frequency, etc.)
- Validation functions to ensure data integrity
"""

from enum import Enum
from typing import Dict, List, Optional, Union, Any
from dataclasses import dataclass, field
import json
import re


class FeeFrequency(Enum):
    """Enumeration of fee payment frequencies."""
    ANNUAL = "annual"
    TERMLY = "termly"
    MONTHLY = "monthly"
    WEEKLY = "weekly"
    PER_NIGHT = "per_night"
    PER_DAY = "per_day"
    PER_HOUR = "per_hour"
    PER_SESSION = "per_session"
    ONE_TIME = "one_time"
    UNKNOWN = "unknown"


class FeeType(Enum):
    """Enumeration of different fee types."""
    TUITION = "tuition"
    BOARDING = "boarding"
    FLEXI_BOARDING = "flexi_boarding"
    DAY = "day"
    REGISTRATION = "registration"
    DEPOSIT = "deposit"
    EXAMINATION = "examination"
    LUNCH = "lunch"
    UNIFORM = "uniform"
    TRANSPORT = "transport"
    EXTRACURRICULAR = "extracurricular"
    SUNDRY = "sundry"
    DISCOUNT = "discount"
    UNSPECIFIED = "unspecified"


class VATStatus(Enum):
    """Enumeration of VAT statuses for fees."""
    INCLUSIVE = "inclusive"
    EXCLUSIVE = "exclusive"
    EXEMPT = "exempt"
    UNKNOWN = "unknown"


class YearGroupType(Enum):
    """Enumeration of year group types."""
    INDIVIDUAL = "individual"  # Single year (e.g., Year 1)
    BAND = "band"              # Year range (e.g., Years 1-3)
    STAGE = "stage"            # Educational stage (e.g., Nursery, Sixth Form)
    UNSPECIFIED = "unspecified"


@dataclass
class YearGroup:
    """
    Representation of a school year group or band.
    
    Attributes:
        type (YearGroupType): Type of year group (individual, band, stage)
        name (str): Display name of the year group (e.g., "Year 7", "Years 7-9")
        start_year (Optional[int]): Starting year number if applicable
        end_year (Optional[int]): Ending year number if applicable
        stage (Optional[str]): Educational stage if applicable (e.g., "Nursery", "Sixth Form")
    """
    type: YearGroupType
    name: str
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    stage: Optional[str] = None
    
    @classmethod
    def from_text(cls, text: str) -> "YearGroup":
        """
        Create a YearGroup instance from text description.
        
        Args:
            text (str): Text description of year group (e.g., "Year 7", "Years 7-9")
            
        Returns:
            YearGroup: Parsed year group object
        """
        text = text.strip().lower()
        
        # Check for educational stages
        stage_patterns = {
            r"nursery|pre.?school|kindergarten": "Nursery",
            r"reception": "Reception",
            r"pre.?prep": "Pre-Prep",
            r"prep": "Prep",
            r"junior": "Junior",
            r"middle": "Middle",
            r"senior": "Senior",
            r"sixth.?form|sixth|6th": "Sixth Form"
        }
        
        for pattern, stage_name in stage_patterns.items():
            if re.search(pattern, text):
                return cls(
                    type=YearGroupType.STAGE,
                    name=stage_name,
                    stage=stage_name
                )
        
        # Check for year bands
        band_match = re.search(r"years?\s*(\d+)\s*(?:-|to|and)\s*(\d+)", text)
        if band_match:
            start_year = int(band_match.group(1))
            end_year = int(band_match.group(2))
            return cls(
                type=YearGroupType.BAND,
                name=f"Years {start_year}-{end_year}",
                start_year=start_year,
                end_year=end_year
            )
        
        # Check for individual years
        year_match = re.search(r"years?\s*(\d+)", text)
        if year_match:
            year = int(year_match.group(1))
            return cls(
                type=YearGroupType.INDIVIDUAL,
                name=f"Year {year}",
                start_year=year,
                end_year=year
            )
        
        # If no specific pattern matches
        return cls(
            type=YearGroupType.UNSPECIFIED,
            name=text
        )


@dataclass
class Fee:
    """
    Representation of a specific fee.
    
    Attributes:
        amount (str): The fee amount as a string (e.g., "£5,000")
        numeric_amount (Optional[float]): The numeric value of the fee if it can be parsed
        currency (str): Currency code (e.g., "GBP", "EUR", "USD")
        fee_type (FeeType): Type of fee (tuition, boarding, etc.)
        year_group (Optional[YearGroup]): Year group this fee applies to
        frequency (FeeFrequency): Payment frequency (termly, annual, etc.)
        vat_status (VATStatus): VAT status (inclusive, exclusive, exempt)
        description (Optional[str]): Additional description or context
        notes (Optional[str]): Any notes or conditions
    """
    amount: str
    fee_type: FeeType
    frequency: FeeFrequency = FeeFrequency.UNKNOWN
    currency: str = "GBP"
    numeric_amount: Optional[float] = None
    year_group: Optional[YearGroup] = None
    vat_status: VATStatus = VATStatus.UNKNOWN
    description: Optional[str] = None
    notes: Optional[str] = None
    
    def __post_init__(self):
        """Parse numeric amount if possible."""
        if self.amount and not self.numeric_amount:
            try:
                # Remove currency symbols and commas
                clean_amount = re.sub(r'[£$€,]', '', self.amount)
                self.numeric_amount = float(clean_amount)
            except (ValueError, TypeError):
                pass
        
        # Set currency based on symbol in amount if not explicitly provided
        if self.amount and "£" in self.amount:
            self.currency = "GBP"
        elif self.amount and "$" in self.amount:
            self.currency = "USD"
        elif self.amount and "€" in self.amount:
            self.currency = "EUR"


@dataclass
class FeeStructure:
    """
    Complete fee structure for a school.
    
    Attributes:
        school_name (str): Name of the school
        domain (str): Website domain of the school
        fees_url (str): URL of the fees page
        fees (List[Fee]): List of extracted fees
        raw_tables (List[Any]): List of raw table data extracted from the source
        timestamp (str): Timestamp of extraction
        source_type (str): Source type (HTML, PDF)
    """
    school_name: str
    domain: str
    fees_url: str
    fees: List[Fee] = field(default_factory=list)
    raw_tables: List[Any] = field(default_factory=list)
    timestamp: Optional[str] = None
    source_type: str = "unknown"
    
    def add_fee(self, fee: Fee) -> None:
        """Add a fee to the structure."""
        self.fees.append(fee)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "school_name": self.school_name,
            "domain": self.domain,
            "fees_url": self.fees_url,
            "timestamp": self.timestamp,
            "source_type": self.source_type,
            "fees": [self._fee_to_dict(fee) for fee in self.fees],
            "raw_tables_count": len(self.raw_tables)
        }
    
    def _fee_to_dict(self, fee: Fee) -> Dict[str, Any]:
        """Convert a Fee object to a dictionary."""
        result = {
            "amount": fee.amount,
            "numeric_amount": fee.numeric_amount,
            "currency": fee.currency,
            "fee_type": fee.fee_type.value,
            "frequency": fee.frequency.value,
            "vat_status": fee.vat_status.value
        }
        
        if fee.year_group:
            result["year_group"] = {
                "type": fee.year_group.type.value,
                "name": fee.year_group.name
            }
            
            if fee.year_group.start_year:
                result["year_group"]["start_year"] = str(fee.year_group.start_year)
            
            if fee.year_group.end_year:
                result["year_group"]["end_year"] = str(fee.year_group.end_year)
            
            if fee.year_group.stage:
                result["year_group"]["stage"] = fee.year_group.stage
        
        if fee.description:
            result["description"] = fee.description
        
        if fee.notes:
            result["notes"] = fee.notes
        
        return result
    
    def to_json(self, indent=2) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)


def validate_fee_structure(fee_structure: FeeStructure) -> List[str]:
    """
    Validate a fee structure and return any validation errors.
    
    Args:
        fee_structure (FeeStructure): The fee structure to validate
        
    Returns:
        List[str]: List of validation error messages, empty if valid
    """
    errors = []
    
    # Check required fields
    if not fee_structure.school_name:
        errors.append("Missing school_name")
    
    if not fee_structure.domain:
        errors.append("Missing domain")
    
    if not fee_structure.fees_url:
        errors.append("Missing fees_url")
    
    # Check fees
    if not fee_structure.fees:
        errors.append("No fees found in fee structure")
    
    # Validate individual fees
    for i, fee in enumerate(fee_structure.fees):
        fee_errors = validate_fee(fee)
        if fee_errors:
            errors.append(f"Fee {i+1} has validation errors: {', '.join(fee_errors)}")
    
    return errors


def validate_fee(fee: Fee) -> List[str]:
    """
    Validate a fee and return any validation errors.
    
    Args:
        fee (Fee): The fee to validate
        
    Returns:
        List[str]: List of validation error messages, empty if valid
    """
    errors = []
    
    # Check required fields
    if not fee.amount:
        errors.append("Missing amount")
    
    # Validate numeric amount if present
    if fee.amount and not fee.numeric_amount:
        errors.append(f"Could not parse numeric amount from {fee.amount}")
    
    return errors