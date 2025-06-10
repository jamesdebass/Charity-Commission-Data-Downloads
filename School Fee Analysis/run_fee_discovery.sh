#!/bin/bash
# Script to set up and run the fee discovery module

# Display banner
echo "====================================="
echo "School Fee Discovery Module"
echo "====================================="
echo

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    if [ $? -ne 0 ]; then
        echo "Error: Failed to create virtual environment."
        exit 1
    fi
    echo "Virtual environment created."
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate
if [ $? -ne 0 ]; then
    echo "Error: Failed to activate virtual environment."
    exit 1
fi

# Install requirements
echo "Installing requirements..."
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "Error: Failed to install requirements."
    exit 1
fi
echo "Requirements installed."

# Create output directories
echo "Creating output directories..."
mkdir -p fee_discovery_output
mkdir -p test_output
mkdir -p analysis_output

# Check if CSV file exists
if [ ! -f "successful_searches_20250527-163148.csv" ]; then
    echo "Error: CSV file 'successful_searches_20250527-163148.csv' not found."
    exit 1
fi

# Display menu
echo
echo "====================================="
echo "Select an option:"
echo "====================================="
echo "1. Run full fee discovery"
echo "2. Run test with subset of schools"
echo "3. Analyze existing results"
echo "4. Exit"
echo

read -p "Enter your choice (1-4): " choice

case $choice in
    1)
        echo "Running full fee discovery..."
        python3 fee_discovery.py
        ;;
    2)
        echo "Running test with subset of schools..."
        python3 test_fee_discovery.py
        ;;
    3)
        echo "Analyzing existing results..."
        python3 analyze_fee_descriptors.py
        ;;
    4)
        echo "Exiting..."
        exit 0
        ;;
    *)
        echo "Invalid choice. Exiting..."
        exit 1
        ;;
esac

# Deactivate virtual environment
deactivate

echo
echo "====================================="
echo "Done!"
echo "====================================="