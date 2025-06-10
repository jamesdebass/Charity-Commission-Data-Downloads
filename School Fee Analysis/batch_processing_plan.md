# Batch Processing Plan for search_fees.py

This document outlines the plan for batch processing the search function in `search_fees.py` for approximately 1,000 domain names.

**Detailed Plan:**

1.  **Obtain the list of 1,000 domain names:**
    *   Use the pandas library to read the CSV file located at `./domains.csv`.
    *   Extract the column named `domain` from the DataFrame into a list or pandas Series.

2.  **Iterate through the list, calling the search function for each domain:**
    *   Load the Google API key and CX ID from `config.ini` using the existing `load_config` function.
    *   Verify the credentials using the existing `verify_credentials` function.
    *   Build the custom search service using `googleapiclient.discovery.build`.
    *   Initialize two empty pandas DataFrames: `successful_searches_df` with columns `domain` and `fees_url`, and `failed_searches_df` with column `domain`.
    *   Loop through each domain name obtained from the CSV file.
    *   Inside the loop, for each `current_domain`:
        *   Call `fetch_search_results` with `restrict=True` and `domain=current_domain` to perform a restricted search.
        *   Call `select_domain_match` with the results and `current_domain`.
        *   If a URL is returned from `select_domain_match`:
            *   Append a new row `{'domain': current_domain, 'fees_url': url}` to `successful_searches_df`.
        *   Else (restricted search failed):
            *   Print a message indicating the restricted search failed and an unrestricted search is being performed.
            *   Call `fetch_search_results` with `restrict=False` (and no domain specified) to perform an unrestricted search.
            *   Call `select_domain_match` with the unrestricted results and `current_domain`.
            *   If a URL is returned from `select_domain_match`:
                *   Append a new row `{'domain': current_domain, 'fees_url': url}` to `successful_searches_df`.
            *   Else (unrestricted search also failed):
                *   Print a message indicating the unrestricted search failed.
                *   Append a new row `{'domain': current_domain}` to `failed_searches_df`.
        *   Implement a `time.sleep()` for a specified duration (e.g., 1 second) after each API call (`fetch_search_results`) to manage rate limits.

3.  **Handle the results of each search:**
    *   Successful results are accumulated in `successful_searches_df`.
    *   Failed searches are accumulated in `failed_searches_df`.
    *   After the loop, the `successful_searches_df` will contain all domains for which a fees URL was found, and `failed_searches_df` will contain all domains for which no fees URL was found.

4.  **Consider potential issues like rate limits from the search API and how to manage them:**
    *   The `time.sleep()` after each API call is the primary mechanism for managing rate limits. The duration can be adjusted based on the API's limits and observed behavior.
    *   Wrap the API calls within a `try...except HttpError` block. If an `HttpError` occurs (which could indicate a rate limit error or other API issues), print an error message and potentially implement a retry mechanism with an increasing delay before retrying the search for the current domain.

## Batch Processing Flow

```mermaid
graph TD
    A[Start Batch Processing] --> B{Load Domain Names from ./domains.csv};
    B --> C[Initialize Results DataFrames];
    C --> D[Load API Config and Verify Credentials];
    D --> E[Build Custom Search Service];
    E --> F{Loop through each Domain Name};
    F --> G[Perform Restricted Search];
    G --> H{URL Found in Restricted Search?};
    H -- Yes --> I[Add to Successful Results];
    H -- No --> J[Perform Unrestricted Search];
    J --> K{URL Found in Unrestricted Search?};
    K -- Yes --> I;
    K -- No --> L[Add to Failed Results];
    I --> M[Wait (time.sleep)];
    L --> M;
    M --> F;
    F -- End Loop --> N[Batch Processing Complete];
    N --> O[Output/Save Results];
    O --> P[End];