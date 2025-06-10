#!/usr/bin/env python3
"""
Configuration Wizard for Fee Discovery Module

This module provides a configuration wizard to help users set up the fee discovery module,
particularly focusing on API key management for LLM providers.

Features:
- Interactive configuration setup
- Secure API key storage
- Support for multiple LLM providers
- Configuration validation
- Detailed error messages and troubleshooting guidance
"""

import os
import json
import getpass
import logging
import configparser
import base64
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('config_wizard.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('config_wizard')

class ConfigWizard:
    """Configuration wizard for the fee discovery module."""
    
    def __init__(self, config_file='config.ini', key_file='.keyfile'):
        """
        Initialize the configuration wizard.
        
        Args:
            config_file (str): Path to the configuration file
            key_file (str): Path to the key file for encryption
        """
        self.config_file = config_file
        self.key_file = key_file
        self.config = configparser.ConfigParser()
        self.encryption_key = None
        
        # Supported LLM providers and their default models
        self.supported_providers = {
            'openai': {
                'default_model': 'gpt-4',
                'env_var': 'OPENAI_API_KEY',
                'api_url': 'https://api.openai.com/v1'
            },
            'anthropic': {
                'default_model': 'claude-3-opus-20240229',
                'env_var': 'ANTHROPIC_API_KEY',
                'api_url': 'https://api.anthropic.com/v1'
            }
        }
        
        # Load existing configuration if available
        if os.path.exists(config_file):
            try:
                self.config.read(config_file)
                logger.info(f"Loaded existing configuration from {config_file}")
            except Exception as e:
                logger.error(f"Error loading configuration: {e}")
                self.config = configparser.ConfigParser()
        
        # Initialize encryption key
        self._initialize_encryption()
    
    def _initialize_encryption(self):
        """Initialize encryption for secure API key storage."""
        try:
            if os.path.exists(self.key_file):
                # Load existing key
                with open(self.key_file, 'rb') as f:
                    self.encryption_key = f.read()
                logger.info("Loaded existing encryption key")
            else:
                # Generate new key
                salt = os.urandom(16)
                password = base64.b64encode(os.urandom(32))  # Random password for encryption
                
                kdf = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=32,
                    salt=salt,
                    iterations=100000,
                )
                
                self.encryption_key = base64.urlsafe_b64encode(kdf.derive(password))
                
                # Save key to file
                with open(self.key_file, 'wb') as f:
                    f.write(self.encryption_key)
                
                logger.info("Generated and saved new encryption key")
        except Exception as e:
            logger.error(f"Error initializing encryption: {e}")
            self.encryption_key = None
    
    def _encrypt_api_key(self, api_key):
        """
        Encrypt an API key.
        
        Args:
            api_key (str): The API key to encrypt
            
        Returns:
            str: Base64-encoded encrypted API key
        """
        if not self.encryption_key:
            logger.warning("Encryption key not available, storing API key in plaintext")
            return api_key
        
        try:
            f = Fernet(self.encryption_key)
            encrypted_key = f.encrypt(api_key.encode())
            return base64.b64encode(encrypted_key).decode()
        except Exception as e:
            logger.error(f"Error encrypting API key: {e}")
            return api_key
    
    def _decrypt_api_key(self, encrypted_key):
        """
        Decrypt an API key.
        
        Args:
            encrypted_key (str): Base64-encoded encrypted API key
            
        Returns:
            str: Decrypted API key
        """
        if not self.encryption_key:
            logger.warning("Encryption key not available, returning API key as is")
            return encrypted_key
        
        try:
            f = Fernet(self.encryption_key)
            decrypted_key = f.decrypt(base64.b64decode(encrypted_key))
            return decrypted_key.decode()
        except Exception as e:
            logger.error(f"Error decrypting API key: {e}")
            return None
    
    def get_api_key(self, provider):
        """
        Get the API key for a provider.
        
        Args:
            provider (str): The LLM provider
            
        Returns:
            str: The API key, or None if not found
        """
        if provider not in self.supported_providers:
            logger.error(f"Unsupported provider: {provider}")
            return None
        
        # Check if API key is in configuration
        if provider in self.config and 'api_key' in self.config[provider]:
            encrypted_key = self.config[provider]['api_key']
            return self._decrypt_api_key(encrypted_key)
        
        # Check if API key is in environment variable
        env_var = self.supported_providers[provider]['env_var']
        api_key = os.environ.get(env_var)
        
        if api_key:
            logger.info(f"Using API key from environment variable {env_var}")
            return api_key
        
        return None
    
    def set_api_key(self, provider, api_key):
        """
        Set the API key for a provider.
        
        Args:
            provider (str): The LLM provider
            api_key (str): The API key
            
        Returns:
            bool: True if successful, False otherwise
        """
        if provider not in self.supported_providers:
            logger.error(f"Unsupported provider: {provider}")
            return False
        
        try:
            # Ensure provider section exists
            if provider not in self.config:
                self.config[provider] = {}
            
            # Encrypt and store API key
            encrypted_key = self._encrypt_api_key(api_key)
            self.config[provider]['api_key'] = encrypted_key
            
            # Save configuration
            with open(self.config_file, 'w') as f:
                self.config.write(f)
            
            logger.info(f"API key for {provider} saved to configuration")
            return True
        except Exception as e:
            logger.error(f"Error setting API key: {e}")
            return False
    
    def get_model(self, provider):
        """
        Get the model for a provider.
        
        Args:
            provider (str): The LLM provider
            
        Returns:
            str: The model name, or the default model if not found
        """
        if provider not in self.supported_providers:
            logger.error(f"Unsupported provider: {provider}")
            return None
        
        # Check if model is in configuration
        if provider in self.config and 'model' in self.config[provider]:
            return self.config[provider]['model']
        
        # Return default model
        return self.supported_providers[provider]['default_model']
    
    def set_model(self, provider, model):
        """
        Set the model for a provider.
        
        Args:
            provider (str): The LLM provider
            model (str): The model name
            
        Returns:
            bool: True if successful, False otherwise
        """
        if provider not in self.supported_providers:
            logger.error(f"Unsupported provider: {provider}")
            return False
        
        try:
            # Ensure provider section exists
            if provider not in self.config:
                self.config[provider] = {}
            
            # Store model
            self.config[provider]['model'] = model
            
            # Save configuration
            with open(self.config_file, 'w') as f:
                self.config.write(f)
            
            logger.info(f"Model for {provider} saved to configuration")
            return True
        except Exception as e:
            logger.error(f"Error setting model: {e}")
            return False
    
    def get_api_url(self, provider):
        """
        Get the API URL for a provider.
        
        Args:
            provider (str): The LLM provider
            
        Returns:
            str: The API URL, or the default URL if not found
        """
        if provider not in self.supported_providers:
            logger.error(f"Unsupported provider: {provider}")
            return None
        
        # Check if API URL is in configuration
        if provider in self.config and 'api_url' in self.config[provider]:
            return self.config[provider]['api_url']
        
        # Return default API URL
        return self.supported_providers[provider]['api_url']
    
    def set_api_url(self, provider, api_url):
        """
        Set the API URL for a provider.
        
        Args:
            provider (str): The LLM provider
            api_url (str): The API URL
            
        Returns:
            bool: True if successful, False otherwise
        """
        if provider not in self.supported_providers:
            logger.error(f"Unsupported provider: {provider}")
            return False
        
        try:
            # Ensure provider section exists
            if provider not in self.config:
                self.config[provider] = {}
            
            # Store API URL
            self.config[provider]['api_url'] = api_url
            
            # Save configuration
            with open(self.config_file, 'w') as f:
                self.config.write(f)
            
            logger.info(f"API URL for {provider} saved to configuration")
            return True
        except Exception as e:
            logger.error(f"Error setting API URL: {e}")
            return False
    
    def get_general_config(self, key, default=None):
        """
        Get a general configuration value.
        
        Args:
            key (str): The configuration key
            default: The default value if not found
            
        Returns:
            The configuration value, or the default if not found
        """
        if 'general' in self.config and key in self.config['general']:
            return self.config['general'][key]
        return default
    
    def set_general_config(self, key, value):
        """
        Set a general configuration value.
        
        Args:
            key (str): The configuration key
            value: The configuration value
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Ensure general section exists
            if 'general' not in self.config:
                self.config['general'] = {}
            
            # Store value
            self.config['general'][key] = str(value)
            
            # Save configuration
            with open(self.config_file, 'w') as f:
                self.config.write(f)
            
            logger.info(f"General configuration {key} saved")
            return True
        except Exception as e:
            logger.error(f"Error setting general configuration: {e}")
            return False
    
    def validate_api_key(self, provider, api_key):
        """
        Validate an API key for a provider.
        
        Args:
            provider (str): The LLM provider
            api_key (str): The API key to validate
            
        Returns:
            tuple: (is_valid, error_message)
        """
        if provider not in self.supported_providers:
            return False, f"Unsupported provider: {provider}"
        
        if not api_key or len(api_key.strip()) == 0:
            return False, "API key cannot be empty"
        
        # Basic validation based on provider
        if provider == 'openai' and not api_key.startswith('sk-'):
            return False, "OpenAI API keys should start with 'sk-'"
        
        if provider == 'anthropic' and not api_key.startswith('sk-ant-'):
            return False, "Anthropic API keys should start with 'sk-ant-'"
        
        # For more thorough validation, we would need to make a test API call
        # This is just a basic check for now
        
        return True, None
    
    def test_api_connection(self, provider, api_key=None):
        """
        Test the API connection for a provider.
        
        Args:
            provider (str): The LLM provider
            api_key (str): The API key to test (if None, use stored key)
            
        Returns:
            tuple: (is_successful, error_message)
        """
        if provider not in self.supported_providers:
            return False, f"Unsupported provider: {provider}"
        
        # Use provided API key or get from configuration
        if api_key is None:
            api_key = self.get_api_key(provider)
            if not api_key:
                return False, f"No API key found for {provider}"
        
        try:
            # Test connection based on provider
            if provider == 'openai':
                import openai
                openai.api_key = api_key
                
                # Make a simple API call
                response = openai.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[{"role": "user", "content": "Hello"}],
                    max_tokens=5
                )
                
                return True, None
                
            elif provider == 'anthropic':
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                
                # Make a simple API call
                response = client.messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=5,
                    messages=[{"role": "user", "content": "Hello"}]
                )
                
                return True, None
            
            return False, f"No test implementation for {provider}"
            
        except Exception as e:
            logger.error(f"Error testing API connection: {e}")
            return False, str(e)
    
    def run_interactive_setup(self):
        """
        Run the interactive setup wizard.
        
        Returns:
            bool: True if setup was completed, False otherwise
        """
        print("\n===== Fee Discovery Configuration Wizard =====\n")
        print("This wizard will help you set up the fee discovery module.")
        print("You can configure API keys for LLM providers and other settings.")
        
        try:
            # General configuration
            print("\n--- General Configuration ---\n")
            
            use_llm = input("Do you want to use LLM for fee extraction? (y/n) [y]: ").strip().lower() or 'y'
            self.set_general_config('use_llm', use_llm == 'y')
            
            if use_llm == 'y':
                # LLM provider configuration
                print("\n--- LLM Provider Configuration ---\n")
                print("Supported providers:")
                for i, provider in enumerate(self.supported_providers.keys(), 1):
                    print(f"{i}. {provider}")
                
                provider_choice = input("\nSelect default provider (1-2) [1]: ").strip() or '1'
                provider_idx = int(provider_choice) - 1
                providers = list(self.supported_providers.keys())
                
                if 0 <= provider_idx < len(providers):
                    default_provider = providers[provider_idx]
                    self.set_general_config('default_provider', default_provider)
                    
                    print(f"\n--- {default_provider.title()} Configuration ---\n")
                    
                    # API key
                    current_key = self.get_api_key(default_provider)
                    if current_key:
                        print(f"Current API key: {'*' * 8}{current_key[-4:]}")
                        change_key = input("Do you want to change the API key? (y/n) [n]: ").strip().lower() or 'n'
                        
                        if change_key == 'y':
                            api_key = getpass.getpass(f"Enter {default_provider} API key: ")
                            valid, error = self.validate_api_key(default_provider, api_key)
                            
                            if valid:
                                self.set_api_key(default_provider, api_key)
                                print("API key saved successfully.")
                            else:
                                print(f"Invalid API key: {error}")
                                print("API key not saved.")
                    else:
                        api_key = getpass.getpass(f"Enter {default_provider} API key: ")
                        valid, error = self.validate_api_key(default_provider, api_key)
                        
                        if valid:
                            self.set_api_key(default_provider, api_key)
                            print("API key saved successfully.")
                        else:
                            print(f"Invalid API key: {error}")
                            print("API key not saved.")
                    
                    # Model
                    current_model = self.get_model(default_provider)
                    print(f"Current model: {current_model}")
                    change_model = input("Do you want to change the model? (y/n) [n]: ").strip().lower() or 'n'
                    
                    if change_model == 'y':
                        model = input(f"Enter {default_provider} model: ")
                        self.set_model(default_provider, model)
                        print("Model saved successfully.")
                    
                    # Test connection
                    test_connection = input("Do you want to test the API connection? (y/n) [y]: ").strip().lower() or 'y'
                    
                    if test_connection == 'y':
                        print("Testing API connection...")
                        success, error = self.test_api_connection(default_provider)
                        
                        if success:
                            print("API connection successful!")
                        else:
                            print(f"API connection failed: {error}")
                            print("\nTroubleshooting tips:")
                            print("1. Check that your API key is correct")
                            print("2. Ensure you have an active subscription")
                            print("3. Check your internet connection")
                            print(f"4. Visit the {default_provider} documentation for more help")
                
                # Configure additional providers
                configure_more = input("\nDo you want to configure additional providers? (y/n) [n]: ").strip().lower() or 'n'
                
                if configure_more == 'y':
                    for provider in self.supported_providers.keys():
                        if provider == default_provider:
                            continue
                        
                        print(f"\n--- {provider.title()} Configuration ---\n")
                        configure_provider = input(f"Configure {provider}? (y/n) [n]: ").strip().lower() or 'n'
                        
                        if configure_provider == 'y':
                            # API key
                            api_key = getpass.getpass(f"Enter {provider} API key: ")
                            valid, error = self.validate_api_key(provider, api_key)
                            
                            if valid:
                                self.set_api_key(provider, api_key)
                                print("API key saved successfully.")
                            else:
                                print(f"Invalid API key: {error}")
                                print("API key not saved.")
                            
                            # Model
                            default_model = self.supported_providers[provider]['default_model']
                            model = input(f"Enter {provider} model [{default_model}]: ").strip() or default_model
                            self.set_model(provider, model)
                            print("Model saved successfully.")
            
            # Content preprocessing configuration
            print("\n--- Content Preprocessing Configuration ---\n")
            
            download_nltk = input("Download NLTK resources automatically? (y/n) [y]: ").strip().lower() or 'y'
            self.set_general_config('download_nltk', download_nltk == 'y')
            
            # Save configuration
            print("\nConfiguration saved successfully!")
            print(f"Configuration file: {self.config_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error in interactive setup: {e}")
            print(f"\nError: {e}")
            print("Configuration not saved.")
            return False

def main():
    """Main function to run the configuration wizard."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Fee Discovery Configuration Wizard')
    parser.add_argument('--config', default='config.ini', help='Path to configuration file')
    parser.add_argument('--key-file', default='.keyfile', help='Path to key file for encryption')
    parser.add_argument('--test', action='store_true', help='Test the configuration')
    args = parser.parse_args()
    
    wizard = ConfigWizard(config_file=args.config, key_file=args.key_file)
    
    if args.test:
        # Test the configuration
        print("\n===== Testing Configuration =====\n")
        
        use_llm = wizard.get_general_config('use_llm', 'False').lower() == 'true'
        print(f"Use LLM: {use_llm}")
        
        if use_llm:
            default_provider = wizard.get_general_config('default_provider', 'openai')
            print(f"Default provider: {default_provider}")
            
            api_key = wizard.get_api_key(default_provider)
            if api_key:
                print(f"API key: {'*' * 8}{api_key[-4:]}")
                
                # Test connection
                print("Testing API connection...")
                success, error = wizard.test_api_connection(default_provider)
                
                if success:
                    print("API connection successful!")
                else:
                    print(f"API connection failed: {error}")
            else:
                print("No API key found.")
    else:
        # Run the interactive setup
        wizard.run_interactive_setup()

if __name__ == "__main__":
    main()