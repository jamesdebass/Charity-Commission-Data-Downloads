#!/usr/bin/env python3
"""
LLM Processor Module

This module provides functionality to process web content using Large Language Models (LLMs)
to extract fee information from school websites. It handles communication with LLM APIs,
prompt engineering, and response parsing.

Features:
- Integration with multiple LLM providers (OpenAI, Anthropic)
- Secure API key management
- Prompt engineering for fee extraction
- Response parsing and structuring
- Error handling and retry mechanisms
- Fallback options when LLM processing fails
- Detailed error messages and troubleshooting guidance
"""

import os
import json
import logging
import time
import re
import requests
import importlib.util
from typing import Dict, List, Tuple, Optional, Union, Any
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('llm_processor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('llm_processor')

class LLMProcessor:
    """Class for processing content using Large Language Models."""
    
    def __init__(self, provider="openai", model=None, api_key=None, max_retries=3, config_file='config.ini'):
        """
        Initialize the LLM processor.
        
        Args:
            provider (str): LLM provider ("openai" or "anthropic")
            model (str): Model name to use (defaults to appropriate model for provider)
            api_key (str): API key for the LLM provider (defaults to config or environment variable)
            max_retries (int): Maximum number of retries for API calls
            config_file (str): Path to the configuration file
        """
        self.provider = provider.lower()
        self.max_retries = max_retries
        self.config_file = config_file
        self.api_url = None
        
        # Try to load configuration from config_wizard if available
        self.config_wizard = None
        try:
            if importlib.util.find_spec("config_wizard") is not None:
                from config_wizard import ConfigWizard
                self.config_wizard = ConfigWizard(config_file=config_file)
                logger.info("Loaded configuration from config_wizard")
        except ImportError:
            logger.warning("config_wizard module not found, using default configuration")
        
        # Set model based on provider
        self.model = self._get_model(model)
        
        # Get API key from provided value, config_wizard, or environment variable
        self.api_key = self._get_api_key(api_key)
        
        # Get API URL from config_wizard or use default
        self.api_url = self._get_api_url()
        
        logger.info(f"Initialized LLM processor with provider: {self.provider}, model: {self.model}")
    
    def _get_model(self, model):
        """
        Get the model to use based on provider.
        
        Args:
            model (str): Model name provided to constructor
            
        Returns:
            str: Model name to use
        """
        # If model is explicitly provided, use it
        if model is not None:
            return model
        
        # Try to get model from config_wizard
        if self.config_wizard is not None:
            config_model = self.config_wizard.get_model(self.provider)
            if config_model:
                return config_model
        
        # Use default models based on provider
        if self.provider == "openai":
            return "gpt-4"
        elif self.provider == "anthropic":
            return "claude-3-opus-20240229"
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")
    
    def _get_api_key(self, api_key):
        """
        Get the API key to use.
        
        Args:
            api_key (str): API key provided to constructor
            
        Returns:
            str: API key to use
            
        Raises:
            ValueError: If no API key is found
        """
        # If API key is explicitly provided, use it
        if api_key is not None:
            return api_key
        
        # Try to get API key from config_wizard
        if self.config_wizard is not None:
            config_api_key = self.config_wizard.get_api_key(self.provider)
            if config_api_key:
                return config_api_key
        
        # Try to get API key from environment variable
        env_var = f"{self.provider.upper()}_API_KEY"
        env_api_key = os.environ.get(env_var)
        if env_api_key:
            return env_api_key
        
        # No API key found
        raise ValueError(
            f"No API key found for {self.provider}. Please provide an API key using one of the following methods:\n"
            f"1. Pass the API key directly to the LLMProcessor constructor\n"
            f"2. Set up the API key using the config_wizard module\n"
            f"3. Set the {env_var} environment variable"
        )
    
    def _get_api_url(self):
        """
        Get the API URL to use.
        
        Returns:
            str: API URL to use
        """
        # Try to get API URL from config_wizard
        if self.config_wizard is not None:
            config_api_url = self.config_wizard.get_api_url(self.provider)
            if config_api_url:
                return config_api_url
        
        # Use default API URLs based on provider
        if self.provider == "openai":
            return "https://api.openai.com/v1"
        elif self.provider == "anthropic":
            return "https://api.anthropic.com/v1"
        
        return None
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.exceptions.RequestException, ConnectionError))
    )
    def _call_openai_api(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Call the OpenAI API with retry logic.
        
        Args:
            prompt (str): The user prompt to send to the API
            system_prompt (str): Optional system prompt for context
            
        Returns:
            str: The API response text
        """
        try:
            import openai
            
            # Configure the client
            if self.api_url:
                openai.base_url = self.api_url
            openai.api_key = self.api_key
            
            # Prepare messages
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            # Make API call
            response = openai.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.1,  # Low temperature for more deterministic outputs
                max_tokens=2000
            )
            
            # Extract and return response text
            content = response.choices[0].message.content
            if content is None:
                logger.warning("OpenAI API returned None content")
                return ""
            return content
            
        except ImportError as e:
            error_msg = (
                f"Error importing OpenAI module: {e}\n"
                f"Please install the OpenAI package with: pip install openai>=1.0.0"
            )
            logger.error(error_msg)
            raise ImportError(error_msg)
            
        except Exception as e:
            error_msg = f"Error calling OpenAI API: {e}"
            logger.error(error_msg)
            
            # Provide more detailed error messages based on exception type
            if "authentication" in str(e).lower() or "api key" in str(e).lower():
                error_msg += (
                    "\nAuthentication error. Please check your API key and ensure it is valid. "
                    "You can set up your API key using the config_wizard module."
                )
            elif "rate limit" in str(e).lower():
                error_msg += (
                    "\nRate limit exceeded. Please wait a moment before trying again, "
                    "or consider upgrading your API plan if this happens frequently."
                )
            elif "model" in str(e).lower():
                error_msg += (
                    f"\nModel error. The model '{self.model}' may not be available or supported. "
                    f"Please check the available models for OpenAI and update your configuration."
                )
            
            raise Exception(error_msg)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((requests.exceptions.RequestException, ConnectionError))
    )
    def _call_anthropic_api(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        Call the Anthropic API with retry logic.
        
        Args:
            prompt (str): The user prompt to send to the API
            system_prompt (str): Optional system prompt for context
            
        Returns:
            str: The API response text
        """
        try:
            import anthropic
            
            # Set default system prompt if not provided
            if not system_prompt:
                system_prompt = "You are a helpful assistant that extracts fee information from school websites."
            
            # Initialize client
            client = anthropic.Anthropic(api_key=self.api_key)
            if self.api_url:
                client.base_url = self.api_url
            
            # Make API call
            response = client.messages.create(
                model=self.model,
                system=system_prompt,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,  # Low temperature for more deterministic outputs
                max_tokens=2000
            )
            
            # Extract and return response text
            try:
                # Try to access the content in the expected format
                return response.content[0].text
            except (AttributeError, IndexError, TypeError) as e:
                logger.warning(f"Unexpected Anthropic API response format: {e}")
                # Fall back to string representation
                return str(response)
            
        except ImportError as e:
            error_msg = (
                f"Error importing Anthropic module: {e}\n"
                f"Please install the Anthropic package with: pip install anthropic>=0.5.0"
            )
            logger.error(error_msg)
            raise ImportError(error_msg)
            
        except Exception as e:
            error_msg = f"Error calling Anthropic API: {e}"
            logger.error(error_msg)
            
            # Provide more detailed error messages based on exception type
            if "authentication" in str(e).lower() or "api key" in str(e).lower():
                error_msg += (
                    "\nAuthentication error. Please check your API key and ensure it is valid. "
                    "You can set up your API key using the config_wizard module."
                )
            elif "rate limit" in str(e).lower():
                error_msg += (
                    "\nRate limit exceeded. Please wait a moment before trying again, "
                    "or consider upgrading your API plan if this happens frequently."
                )
            elif "model" in str(e).lower():
                error_msg += (
                    f"\nModel error. The model '{self.model}' may not be available or supported. "
                    f"Please check the available models for Anthropic and update your configuration."
                )
            
            raise Exception(error_msg)
    
    def _create_extraction_prompt(self, content: str, school_name: str) -> Tuple[str, str]:
        """
        Create a prompt for fee extraction.
        
        Args:
            content (str): The content to extract fees from
            school_name (str): The name of the school
            
        Returns:
            tuple: (user_prompt, system_prompt)
        """
        system_prompt = """You are an expert at extracting and categorizing school fee information from websites.
Your task is to identify all fee descriptors and their context from the provided content.

Focus on the following types of fees:
1. Tuition fees (by year group, term, or academic level)
2. Boarding fees (full boarding, weekly boarding)
3. Day student fees
4. Registration fees and deposits
5. Additional costs (meals, uniforms, transportation, extracurricular activities)
6. International student fees
7. Sibling discounts or other fee reductions
8. Examination fees

For each fee descriptor, provide:
1. The exact descriptor text that clearly identifies the fee type
2. The surrounding context that includes the fee amount and any relevant details

Format your response as a JSON array of objects with 'descriptor' and 'context' fields.
If you can't find any fee information, return an empty array.

Be thorough and extract ALL fee information, even if it appears in tables, lists, or unusual formats.
Look for currency symbols (£, $, €) and numerical values that might indicate costs."""
        
        user_prompt = f"""Extract all fee descriptors and their context from the following content from {school_name}'s website.

For each fee descriptor:
1. Identify the specific fee type (e.g., "Year 7-9 termly fee", "boarding fees", "registration fee")
2. Include the surrounding context that provides more information about the fee, including the amount if mentioned
3. Be precise with the descriptor name - it should clearly indicate what the fee is for
4. Extract fees from tables, lists, and paragraphs

Pay special attention to:
- Year group specific fees (e.g., "Reception", "Years 7-9", "Sixth Form")
- Different payment periods (termly, annual, monthly)
- Boarding vs. day student fees
- Registration fees and deposits
- Additional costs and optional extras

Content:
{content[:10000]}  # Limit content length to avoid token limits

Return your response in the following JSON format:
[
  {{
    "descriptor": "year 7-9 termly fee",
    "context": "Our year 7-9 termly fee is £5,000 per term, covering all tuition and basic materials."
  }},
  {{
    "descriptor": "boarding fees",
    "context": "Boarding fees are £12,000 per term, which includes accommodation, all meals, and evening activities."
  }},
  {{
    "descriptor": "registration fee",
    "context": "A non-refundable registration fee of £100 is payable on application."
  }}
]

If you can't find any fee information, return an empty array: []"""
        
        return user_prompt, system_prompt
    
    def _create_categorization_prompt(self, descriptors: List[Dict[str, str]]) -> Tuple[str, str]:
        """
        Create a prompt for categorizing fee descriptors.
        
        Args:
            descriptors (list): List of descriptor objects
            
        Returns:
            tuple: (user_prompt, system_prompt)
        """
        system_prompt = """You are an expert at categorizing school fee information.
Your task is to categorize fee descriptors into predefined categories.
Analyze each descriptor and its context to determine the most appropriate category.
Format your response as a JSON array of objects with the original descriptor data plus a 'category' field."""
        
        categories = [
            "year_group", "boarding", "day", "termly", "annual", "monthly",
            "nursery", "junior", "senior", "sixth_form", "international",
            "registration", "deposit", "discount", "sibling", "lunch",
            "transport", "uniform", "extracurricular", "examination", "other"
        ]
        
        user_prompt = f"""Categorize the following fee descriptors into the most appropriate categories.

Categories:
{', '.join(categories)}

Fee descriptors:
{json.dumps(descriptors, indent=2)}

For each descriptor, add a 'category' field with the most appropriate category from the list.
Return your response in the following JSON format:
[
  {{
    "descriptor": "year 7-9 termly fee",
    "context": "Our year 7-9 termly fee is £5,000 per term, covering all tuition and basic materials.",
    "category": "year_group"
  }},
  {{
    "descriptor": "boarding fees",
    "context": "Boarding fees are £12,000 per term, which includes accommodation, all meals, and evening activities.",
    "category": "boarding"
  }}
]"""
        
        return user_prompt, system_prompt
    
    def extract_fee_descriptors(self, content: str, school_name: str) -> List[Dict[str, str]]:
        """
        Extract fee descriptors from content using LLM.
        
        Args:
            content (str): The content to extract fees from
            school_name (str): The name of the school
            
        Returns:
            list: List of extracted fee descriptors
        """
        user_prompt, system_prompt = self._create_extraction_prompt(content, school_name)
        
        try:
            # Call the appropriate API based on provider
            if self.provider == "openai":
                response_text = self._call_openai_api(user_prompt, system_prompt)
            elif self.provider == "anthropic":
                response_text = self._call_anthropic_api(user_prompt, system_prompt)
            else:
                raise ValueError(f"Unsupported provider: {self.provider}")
            
            # Extract JSON from response
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                try:
                    descriptors = json.loads(json_str)
                    logger.info(f"Extracted {len(descriptors)} fee descriptors using LLM")
                    return descriptors
                except json.JSONDecodeError as e:
                    logger.error(f"Error parsing JSON from LLM response: {e}")
                    logger.debug(f"JSON string: {json_str}")
                    return []
            else:
                logger.warning("No JSON found in LLM response")
                logger.debug(f"Response text: {response_text[:500]}...")
                return []
                
        except Exception as e:
            logger.error(f"Error extracting fee descriptors with LLM: {e}")
            # Provide more detailed error message
            if "API key" in str(e):
                logger.error("API key error. Please check your API key configuration.")
                logger.error("You can use the config_wizard.py script to set up your API keys.")
            elif "model" in str(e).lower():
                logger.error(f"Model error. The model '{self.model}' may not be available.")
                logger.error("Please check your model configuration.")
            return []
    
    def categorize_fee_descriptors(self, descriptors: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """
        Categorize fee descriptors using LLM.
        
        Args:
            descriptors (list): List of descriptor objects
            
        Returns:
            list: List of categorized descriptor objects
        """
        if not descriptors:
            return []
            
        user_prompt, system_prompt = self._create_categorization_prompt(descriptors)
        
        try:
            # Call the appropriate API based on provider
            if self.provider == "openai":
                response_text = self._call_openai_api(user_prompt, system_prompt)
            elif self.provider == "anthropic":
                response_text = self._call_anthropic_api(user_prompt, system_prompt)
            else:
                raise ValueError(f"Unsupported provider: {self.provider}")
            
            # Extract JSON from response
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                try:
                    categorized_descriptors = json.loads(json_str)
                    logger.info(f"Categorized {len(categorized_descriptors)} fee descriptors using LLM")
                    return categorized_descriptors
                except json.JSONDecodeError as e:
                    logger.error(f"Error parsing JSON from LLM response: {e}")
                    logger.debug(f"JSON string: {json_str}")
                    return descriptors
            else:
                logger.warning("No JSON found in LLM response")
                logger.debug(f"Response text: {response_text[:500]}...")
                return descriptors
                
        except Exception as e:
            logger.error(f"Error categorizing fee descriptors with LLM: {e}")
            # Provide more detailed error message
            if "API key" in str(e):
                logger.error("API key error. Please check your API key configuration.")
                logger.error("You can use the config_wizard.py script to set up your API keys.")
            elif "model" in str(e).lower():
                logger.error(f"Model error. The model '{self.model}' may not be available.")
                logger.error("Please check your model configuration.")
            return descriptors
    
    def extract_currency_amounts(self, descriptors: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """
        Extract currency amounts from descriptor contexts using LLM.
        
        Args:
            descriptors (list): List of descriptor objects
            
        Returns:
            list: List of descriptor objects with currency amounts
        """
        if not descriptors:
            return []
            
        system_prompt = """You are an expert at extracting currency amounts from text.
Your task is to identify all currency amounts mentioned in the context of fee descriptors.
Format your response as a JSON array of objects with the original descriptor data plus an 'amount' field."""
        
        user_prompt = f"""Extract currency amounts from the following fee descriptor contexts.

Fee descriptors:
{json.dumps(descriptors, indent=2)}

For each descriptor, add an 'amount' field with the currency amount mentioned in the context.
If multiple amounts are mentioned, use the most relevant one for the descriptor.
If no amount is mentioned, set the 'amount' field to null.

Return your response in the following JSON format:
[
  {{
    "descriptor": "year 7-9 termly fee",
    "context": "Our year 7-9 termly fee is £5,000 per term, covering all tuition and basic materials.",
    "amount": "£5,000"
  }},
  {{
    "descriptor": "boarding fees",
    "context": "Boarding fees are £12,000 per term, which includes accommodation, all meals, and evening activities.",
    "amount": "£12,000"
  }}
]"""
        
        try:
            # Call the appropriate API based on provider
            if self.provider == "openai":
                response_text = self._call_openai_api(user_prompt, system_prompt)
            elif self.provider == "anthropic":
                response_text = self._call_anthropic_api(user_prompt, system_prompt)
            else:
                raise ValueError(f"Unsupported provider: {self.provider}")
            
            # Extract JSON from response
            json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                try:
                    descriptors_with_amounts = json.loads(json_str)
                    logger.info(f"Extracted currency amounts for {len(descriptors_with_amounts)} fee descriptors using LLM")
                    return descriptors_with_amounts
                except json.JSONDecodeError as e:
                    logger.error(f"Error parsing JSON from LLM response: {e}")
                    logger.debug(f"JSON string: {json_str}")
                    return descriptors
            else:
                logger.warning("No JSON found in LLM response")
                logger.debug(f"Response text: {response_text[:500]}...")
                return descriptors
                
        except Exception as e:
            logger.error(f"Error extracting currency amounts with LLM: {e}")
            # Provide more detailed error message
            if "API key" in str(e):
                logger.error("API key error. Please check your API key configuration.")
                logger.error("You can use the config_wizard.py script to set up your API keys.")
            elif "model" in str(e).lower():
                logger.error(f"Model error. The model '{self.model}' may not be available.")
                logger.error("Please check your model configuration.")
            return descriptors