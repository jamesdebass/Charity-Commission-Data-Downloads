from search_fees import select_domain_match
# batch_search.py
# Batch processing script for search_fees.py

import configparser
import sys
import time
import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

def load_config(path='config.ini'):
    """Load Google API credentials from config file."""
    config = configparser.ConfigParser()
    config.read(path)
    try:
        creds = config['google_api']
        return creds['api_key'], creds['cx_id']
    except KeyError as e:
        sys.exit(f"❌ Missing configuration: {e}")

def verify_credentials(api_key, cx_id):
    """Make a lightweight test call to confirm API credentials work."""
    service = build('customsearch', 'v1', developerKey=api_key)
    try:
        # Perform a trivial query that should always succeed
        res = service.cse().list(q='test', cx=cx_id, num=1).execute()
        if res.get('items') is not None:
            print("✅ Credentials OK")
        else:
            sys.exit("❌ Credentials appear valid but returned no items.")
    except HttpError as err:
        sys.exit(f"❌ Credential check failed: {err}")

def fetch_search_results(service, cx_id, school_name, domain=None, restrict=False, query_suffix="fees"):
    """
    Fetch raw search results; optionally restrict to a domain.
    For unrestricted searches, adds exclusion terms to filter out news sites, social media, etc.
    Returns the list of result items.
    Only fetches the top result for improved performance.
    """
    # Base query
    query = f"{school_name} {query_suffix}"
    
    # For unrestricted searches, add exclusion terms to filter out unwanted sources
    if not restrict:
        # Exclude common news sites, social media platforms, and other unwanted sources
        exclusions = [
            # Social media platforms
            "twitter.com", "facebook.com", "instagram.com", "linkedin.com",
            "youtube.com", "tiktok.com", "pinterest.com", "reddit.com",
            
            # News sites
            "bbc.co.uk", "bbc.com", "news", "pressandjournal.co.uk",
            "theguardian.com", "telegraph.co.uk", "independent.co.uk",
            "dailymail.co.uk", "mirror.co.uk", "express.co.uk",
            
            # Other unwanted sources
            "wikipedia.org", "indeed.com", "glassdoor.com", "tes.com",
            
            # URL patterns to exclude
            "-inurl:news -inurl:article -inurl:blog -inurl:press"
        ]
        
        # Add exclusions to the query
        for exclusion in exclusions:
            if exclusion.startswith("-inurl:"):
                query += f" {exclusion}"
            else:
                query += f" -site:{exclusion}"
    
    params = {
        'q': query,
        'cx': cx_id,
        'num': 1  # Always fetch only the top result
    }
    
    if restrict and domain:
        params['siteSearch'] = domain
        params['siteSearchFilter'] = 'i'

    print(f"DEBUG: Search query: {query}")
    res = service.cse().list(**params).execute()
    return res.get('items', [])


def load_domains(csv_path='./domains.csv'):
    """Load domain names and school names from a CSV file."""
    try:
        # Check if file exists
        import os
        if not os.path.exists(csv_path):
            sys.exit(f"❌ File not found: {csv_path}")
            
        print(f"✅ Found file: {csv_path}")
        df = pd.read_csv(csv_path, header=None)
        
        # Ensure the DataFrame has at least two columns
        if df.shape[1] < 2:
             sys.exit(f"❌ CSV file must have at least two columns (domain, school name). Found {df.shape[1]}.")
             
        # Return a list of lists: [[domain, school_name], ...]
        domains_and_names = df[[0, 1]].values.tolist()
        print(f"✅ Successfully read file with {len(domains_and_names)} entries")
        return domains_and_names
    except Exception as e:
        sys.exit(f"❌ Error loading domains and school names from CSV: {e}")

def process_domains(domains_and_names, api_key, cx_id, rate_limit_delay=1):
    """
    Process a list of domains and school names, searching for fees pages.
    
    Args:
        domains_and_names: List of lists, where each inner list is [domain, school_name]
        api_key: Google API key
        cx_id: Google Custom Search Engine ID
        rate_limit_delay: Delay in seconds between API calls
        
    Returns:
        Two DataFrames: successful_searches and failed_searches
    """
    # Build the custom search service
    service = build('customsearch', 'v1', developerKey=api_key)
    
    # Initialize results DataFrames
    successful_searches = pd.DataFrame(columns=['domain', 'school_name', 'fees_url'])
    failed_searches = pd.DataFrame(columns=['domain', 'school_name'])
    
    total_entries = len(domains_and_names)
    
    print(f"Starting batch processing of {total_entries} entries...")
    
    for i, entry in enumerate(domains_and_names, 1):
        # Ensure entry has two elements
        if len(entry) < 2:
            print(f"Skipping invalid entry (missing school name): {entry}")
            failed_searches = pd.concat([
                failed_searches,
                pd.DataFrame({'domain': [entry[0] if len(entry) > 0 else 'N/A'], 'school_name': ['N/A']})
            ], ignore_index=True)
            continue
            
        domain_str = str(entry[0])
        school_name = str(entry[1])

        print(f"DEBUG: domain_str = '{domain_str}', school_name = '{school_name}'")
        print(f"Processing entry {i}/{total_entries}: Domain='{domain_str}', School Name='{school_name}'")
        
        # Ensure domain and school_name are not empty before processing
        if not domain_str or domain_str.lower() == 'nan' or not school_name or school_name.lower() == 'nan':
            print(f"Skipping invalid domain or school name entry: Domain='{domain_str}', School Name='{school_name}'")
            failed_searches = pd.concat([
                failed_searches,
                pd.DataFrame({'domain': [domain_str], 'school_name': [school_name]})
            ], ignore_index=True)
            continue # Skip to the next entry
            
        try:
            # Define search queries to try
            search_queries = [
                "fees",
                "admission",
                "charges",
               
         
            ]
            
            url = None
            
            # 1) Try different restricted searches
            for query in search_queries:
                if url:  # If we already found a URL, skip remaining queries
                    break
                    
                print(f"🔍 Trying restricted search with query: '{school_name} {query}'")
                print(f"DEBUG: Calling fetch_search_results for restricted search with domain='{domain_str}' and school_name='{school_name}'")
                items = fetch_search_results(service, cx_id, school_name, domain=domain_str, restrict=True, query_suffix=query)
                print(f"DEBUG: Raw restricted search results: {items}")
                url = select_domain_match(items, domain_str, is_unrestricted_search=False, school_name=school_name)
                
                if url:
                    print(f"✅ Fees page found (restricted search with query '{query}'): {url}")
                    break
                    
                # Wait before trying the next query
                time.sleep(rate_limit_delay)
            
            if url:
                successful_searches = pd.concat([
                    successful_searches,
                    pd.DataFrame({'domain': [domain_str], 'school_name': [school_name], 'fees_url': [url]})
                ], ignore_index=True)
            else:
                # 2) Fallback: Try different unrestricted searches
                print(f"🔎 All restricted searches failed for {domain_str}. Performing unrestricted searches...")
                
                for query in search_queries:
                    if url:  # If we already found a URL, skip remaining queries
                        break
                        
                    print(f"🔍 Trying unrestricted search with query: '{school_name} {query}'")
                    print(f"DEBUG: Calling fetch_search_results for unrestricted search with school_name='{school_name}'")
                    items = fetch_search_results(service, cx_id, school_name, query_suffix=query)
                    print(f"DEBUG: Raw unrestricted search results: {items}")
                    url = select_domain_match(items, domain_str, is_unrestricted_search=True, school_name=school_name)
                    
                    if url:
                        print(f"✅ Fees page found (unrestricted search with query '{query}'): {url}")
                        successful_searches = pd.concat([
                            successful_searches,
                            pd.DataFrame({'domain': [domain_str], 'school_name': [school_name], 'fees_url': [url]})
                        ], ignore_index=True)
                        break
                        
                    # Wait before trying the next query
                    time.sleep(rate_limit_delay)
                    
                # If no URL was found after trying all queries
                if not url:
                    print(f"❌ No fees page found for {domain_str} using school name '{school_name}' with any query")
                    failed_searches = pd.concat([
                        failed_searches,
                        pd.DataFrame({'domain': [domain_str], 'school_name': [school_name]})
                    ], ignore_index=True)
                
                # Wait before processing the next entry
                if i < total_entries:  # Don't sleep after the last entry
                    time.sleep(rate_limit_delay)
                
        except HttpError as err:
            print(f"⚠️ API error for Domain='{domain_str}', School Name='{school_name}': {err}")
            # Add to failed searches
            failed_searches = pd.concat([
                failed_searches,
                pd.DataFrame({'domain': [domain_str], 'school_name': [school_name]})
            ], ignore_index=True)
            
            # If we hit a rate limit error, wait longer
            if hasattr(err, 'resp') and err.resp.status in [429, 403]:
                retry_delay = rate_limit_delay * 5
                print(f"Rate limit likely exceeded. Waiting {retry_delay} seconds...")
                time.sleep(retry_delay)
            else:
                time.sleep(rate_limit_delay)
    
    return successful_searches, failed_searches

def save_results(successful_df, failed_df):
    """Save results to CSV files."""
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    
    successful_path = f"successful_searches_{timestamp}.csv"
    failed_path = f"failed_searches_{timestamp}.csv"
    
    successful_df.to_csv(successful_path, index=False)
    failed_df.to_csv(failed_path, index=False)
    
    print(f"\nResults saved to:")
    print(f"- Successful searches: {successful_path}")
    print(f"- Failed searches: {failed_path}")
    
    return successful_path, failed_path

def main():
    # Load and verify API credentials
    api_key, cx_id = load_config()
    verify_credentials(api_key, cx_id)
    
    # Load domains from CSV
    domains = load_domains()
    print(f"Loaded {len(domains)} domains from CSV file.")
    
    # Process domains
    successful_searches, failed_searches = process_domains(domains, api_key, cx_id)
    
    # Print summary
    print("\nBatch processing complete!")
    print(f"Successful searches: {len(successful_searches)}")
    print(f"Failed searches: {len(failed_searches)}")
    
    # Save results
    save_results(successful_searches, failed_searches)

if __name__ == '__main__':
    main()