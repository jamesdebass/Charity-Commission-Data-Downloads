@echo off
:: Script to set up and run the fee discovery module

:: Display banner
echo =====================================
echo School Fee Discovery Module
echo =====================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Python is required but not installed.
    exit /b 1
)

:: Create virtual environment if it doesn't exist
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo Error: Failed to create virtual environment.
        exit /b 1
    )
    echo Virtual environment created.
)

:: Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo Error: Failed to activate virtual environment.
    exit /b 1
)

:: Install requirements
echo Installing requirements...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo Error: Failed to install requirements.
    exit /b 1
)
echo Requirements installed.

:: Create output directories
echo Creating output directories...
if not exist fee_discovery_output mkdir fee_discovery_output
if not exist test_output mkdir test_output
if not exist analysis_output mkdir analysis_output

:: Check if CSV file exists
if not exist successful_searches_20250527-163148.csv (
    echo Error: CSV file 'successful_searches_20250527-163148.csv' not found.
    exit /b 1
)

:: Display menu
echo.
echo =====================================
echo Select an option:
echo =====================================
echo 1. Run full fee discovery
echo 2. Run test with subset of schools
echo 3. Analyze existing results
echo 4. Exit
echo.

set /p choice=Enter your choice (1-4): 

if "%choice%"=="1" (
    echo Running full fee discovery...
    python fee_discovery.py
) else if "%choice%"=="2" (
    echo Running test with subset of schools...
    python test_fee_discovery.py
) else if "%choice%"=="3" (
    echo Analyzing existing results...
    python analyze_fee_descriptors.py
) else if "%choice%"=="4" (
    echo Exiting...
    goto :end
) else (
    echo Invalid choice. Exiting...
    exit /b 1
)

:end
:: Deactivate virtual environment
call venv\Scripts\deactivate.bat

echo.
echo =====================================
echo Done!
echo =====================================