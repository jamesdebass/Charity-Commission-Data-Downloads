# School Fee Discovery System

A comprehensive system for extracting and analyzing fee information from school websites. This tool uses a combination of pattern-based extraction and Large Language Models (LLMs) to identify, categorize, and analyze fee structures across different educational institutions.

## Features

- **Multi-Provider LLM Integration**: Support for OpenAI and Anthropic APIs with robust configuration
- **Pattern-Based Extraction**: Fallback mechanism using regular expressions and NLP techniques
- **Content Type Handling**: Processes both HTML and PDF content
- **Web Scraping**: Advanced handling of access restrictions and rate limiting
- **Comprehensive Testing**: Evaluation framework with precision, recall, and F1 metrics
- **Analysis Tools**: Visualization and reporting of extracted fee information
- **Secure API Management**: Configuration wizard for setting up API credentials

## Installation

1. Clone the repository:
   ```
   git clone https://github.com/yourusername/school-fee-discovery.git
   cd school-fee-discovery
   ```

2. Install the required packages:
   ```
   pip install -r requirements.txt
   ```

3. Set up API credentials using the configuration wizard:
   ```
   python config_wizard.py
   ```

## Configuration

The system can be configured using the interactive configuration wizard:

```
python config_wizard.py
```

This will guide you through:
- Setting up API keys for LLM providers (OpenAI, Anthropic)
- Configuring default models
- Setting general preferences

Alternatively, you can manually edit the `config.ini` file with the following structure:

```ini
[general]
use_llm = true
default_provider = openai
download_nltk = true

[openai]
api_key = your_encrypted_api_key
model = gpt-4
api_url = https://api.openai.com/v1

[anthropic]
api_key = your_encrypted_api_key
model = claude-3-opus-20240229
api_url = https://api.anthropic.com/v1
```

## Usage

### Basic Usage

```python
from fee_discovery import FeeDiscovery

# Initialize the discovery module
discovery = FeeDiscovery(
    csv_path='path/to/schools.csv',
    output_dir='output',
    use_llm=True,
    llm_provider='openai'
)

# Run the discovery process
discovery.run()
```

### Command Line Usage

Run the fee discovery process:

```
python fee_discovery.py --csv path/to/schools.csv --output output_directory --use-llm --llm-provider openai
```

Run tests and compare extraction methods:

```
python test_fee_discovery.py --csv path/to/schools.csv --output test_output --compare --metrics
```

Create an annotated dataset for evaluation:

```
python test_fee_discovery.py --create-annotated --num-schools 5
```

Analyze extracted fee descriptors:

```
python analyze_fee_descriptors.py --json path/to/results.json --output analysis_output
```

### Input Format

The system expects a CSV file with the following columns:
- `domain`: The domain of the school's website
- `school_name`: The name of the school
- `fees_url`: The URL where the school's fee information can be found

Example:
```
domain,school_name,fees_url
example-school.edu,Example School,https://example-school.edu/fees
```

### Output Format

The system generates a JSON file with the following structure:

```json
[
  {
    "domain": "example-school.edu",
    "school_name": "Example School",
    "fees_url": "https://example-school.edu/fees",
    "timestamp": "2025-06-10T15:30:45.123456",
    "fee_descriptors": [
      {
        "descriptor": "year 7-9 termly fee",
        "context": "Our year 7-9 termly fee is £5,000 per term, covering all tuition and basic materials."
      },
      {
        "descriptor": "boarding fees",
        "context": "Boarding fees are £12,000 per term, which includes accommodation, all meals, and evening activities."
      }
    ],
    "status": "success",
    "error": null
  }
]
```

## Testing and Evaluation

The system includes a comprehensive testing framework:

1. **Basic Testing**:
   ```
   python test_fee_discovery.py --num-schools 5
   ```

2. **Comparison Testing**:
   ```
   python test_fee_discovery.py --compare
   ```

3. **Evaluation with Annotated Data**:
   ```
   python test_fee_discovery.py --compare --metrics --annotated-path annotated_dataset.json
   ```

4. **Creating Annotated Dataset**:
   ```
   python test_fee_discovery.py --create-annotated
   ```

## Analysis

Analyze the extracted fee descriptors:

```
python analyze_fee_descriptors.py --json path/to/results.json
```

This will generate:
- Categorized fee descriptors
- Visualizations of fee distributions
- Statistical analysis of extraction results
- CSV exports for further analysis

## Troubleshooting

### API Connection Issues

If you encounter issues with LLM API connections:

1. Run the configuration wizard to verify your API keys:
   ```
   python config_wizard.py --test
   ```

2. Check your internet connection and firewall settings

3. Verify that your API keys have sufficient quota/credits

### Content Extraction Issues

If the system fails to extract content from certain websites:

1. Check if the website is blocking web scrapers:
   ```
   python fee_discovery.py --csv single_school.csv --output debug_output
   ```

2. Try using a different user agent or adding a delay between requests

3. For PDF extraction issues, try using a different PDF extraction library

## Advanced Usage

### Custom Patterns

You can add custom patterns for fee extraction by modifying the `fee_patterns` list in `fee_discovery.py`:

```python
self.fee_patterns = [
    # Your custom patterns here
    r'custom pattern',
    # ...
]
```

### Custom LLM Prompts

Modify the prompts used for LLM extraction by editing the `_create_extraction_prompt` method in `llm_processor.py`.

### Batch Processing

For processing large datasets, use the batch processing functionality:

```
python fee_discovery.py --csv large_dataset.csv --output batch_output --batch-size 50
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.