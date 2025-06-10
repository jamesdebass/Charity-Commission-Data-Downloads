import csv
import requests
from requests.exceptions import RequestException

def check_urls_for_bad_gateway(csv_filepath: str, url_column_name: str = 'URL'):
    """
    Reads URLs from a CSV file, checks each URL for HTTP status codes,
    and prints the results. Handles 'Bad Gateway' (502) errors, 404 errors,
    and other connection issues.

    Args:
        csv_filepath (str): The path to the CSV file containing the URLs.
        url_column_name (str): The name of the column in the CSV file that
                                contains the URLs. Defaults to 'URL'.
    """
    import os
    if not os.path.exists(csv_filepath):
        print(f"Error: The file '{csv_filepath}' was not found.")
        return
    bad_gateway_urls = []
    other_error_urls = []
    successful_urls = []
    not_found_urls = []

    print(f"--- Starting URL check from: {csv_filepath} ---")
    print(f"Looking for URLs in column: '{url_column_name}'")

    try:
        # First pass: count total rows for accurate progress reporting
        total_rows = 0
        with open(csv_filepath, mode='r', newline='', encoding='utf-8-sig') as file:
            reader = csv.DictReader(file)
            fieldnames = reader.fieldnames or []
            for _ in reader:
                total_rows += 1
        
        # Second pass: process URLs
        with open(csv_filepath, mode='r', newline='', encoding='utf-8-sig') as file:
            reader = csv.DictReader(file)
            fieldnames = reader.fieldnames or []
            if not fieldnames:
                print("Error: CSV file has no header row or is empty.")
                return
            
            # Handle BOM character in column names if present
            clean_fieldnames = [f.replace('\ufeff', '') for f in fieldnames]
            
            # Check if URL column exists (with or without BOM)
            if url_column_name not in fieldnames and url_column_name not in clean_fieldnames:
                print(f"Error: Column '{url_column_name}' not found in the CSV file.")
                print(f"Available columns are: {', '.join(clean_fieldnames)}")
                return
                
            # If the column name has a BOM, use the version with BOM for lookup
            actual_column_name = url_column_name
            if url_column_name not in fieldnames and url_column_name in clean_fieldnames:
                for f in fieldnames:
                    if f.replace('\ufeff', '') == url_column_name:
                        actual_column_name = f
                        break

            for i, row in enumerate(reader):
                url = row.get(actual_column_name)
                if not url:
                    print(f"Warning: Row {i+2}: No URL found in '{url_column_name}' column. Skipping.")
                    continue
                
                # Clean and normalize URL
                url = url.strip()
                if url and not (url.startswith('http://') or url.startswith('https://')):
                    url = 'https://' + url

                print(f"Checking URL ({i+1}/{total_rows}): {url}...")
                try:
                    # Set a timeout for the request to prevent hanging indefinitely
                    response = requests.get(url, timeout=10)

                    if response.status_code == 502:
                        print(f"  -> Bad Gateway (502) detected for: {url}")
                        bad_gateway_urls.append(url)
                    elif response.status_code == 404:
                        print(f"  -> Not Found (404) for: {url}")
                        not_found_urls.append(url)
                    elif 200 <= response.status_code < 300:
                        print(f"  -> Success (Status Code: {response.status_code}) for: {url}")
                        successful_urls.append(url)
                    else:
                        print(f"  -> Other Error (Status Code: {response.status_code}) for: {url}")
                        other_error_urls.append((url, response.status_code))

                except RequestException as e:
                    print(f"  -> Request failed for {url}: {e}")
                    other_error_urls.append((url, f"{type(e).__name__}: {str(e)}"))
                except Exception as e:
                    print(f"  -> An unexpected error occurred for {url}: {e}")
                    other_error_urls.append((url, f"{type(e).__name__}: {str(e)}"))

    except FileNotFoundError:
        print(f"Error: The file '{csv_filepath}' was not found.")
        return
    except Exception as e:
        print(f"An error occurred while reading the CSV file: {e}")
        return

    print("\n--- Check Complete ---")
    print("\nSummary:")
    if bad_gateway_urls:
        print(f"\nURLs with Bad Gateway (502) errors ({len(bad_gateway_urls)}):")
        for url in bad_gateway_urls:
            print(f"  - {url}")
    else:
        print("\nNo Bad Gateway (502) errors found.")

    if not_found_urls:
        print(f"\nURLs with Not Found (404) errors ({len(not_found_urls)}):")
        for url in not_found_urls:
            print(f"  - {url}")

    if other_error_urls:
        print(f"\nURLs with other errors ({len(other_error_urls)}):")
        for url, error_info in other_error_urls:
            print(f"  - {url} (Error: {error_info})")

    if successful_urls:
        print(f"\nSuccessfully accessed URLs ({len(successful_urls)}):")
        # Optionally, print only a few if the list is very long
        for url in successful_urls[:5]: # Print first 5 successful URLs
            print(f"  - {url}")
        if len(successful_urls) > 5:
            print(f"  ... and {len(successful_urls) - 5} more.")
    else:
        print("\nNo URLs were successfully accessed.")

# --- How to use the function ---
if __name__ == "__main__":
    # 1. Create a CSV file named 'urls.csv' in the same directory as this script.
    #    It should have a column named 'URL' (or whatever you set url_column_name to).
    #
    #    Example 'urls.csv' content:
    #    URL,Description
    #    https://www.google.com,Google Search
    #    https://httpbin.org/status/502,Simulated Bad Gateway
    #    https://www.example.com/nonexistent,Non-existent page
    #    https://www.bing.com,Bing Search
    #    https://httpbin.org/status/404,Simulated Not Found
    #    http://invalid-url-example.com,Invalid URL
    #    https://www.python.org,Python Website

    # Call the function with your CSV file path and the column name for URLs
    check_urls_for_bad_gateway('urls.csv', url_column_name='URL')

    # Example with a different column name (if your CSV column is named 'WebsiteLink')
    # check_urls_for_bad_gateway('my_websites.csv', url_column_name='WebsiteLink')