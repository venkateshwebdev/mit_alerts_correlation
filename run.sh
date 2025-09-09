#!/bin/bash

# APM Events API Server Setup and Run Script

echo "Setting up APM Events API Server..."

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "Python 3 is required but not installed. Please install Python 3."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "Please update .env file with your database credentials before running the server."
    exit 1
fi

# Load environment variables
if [ -f ".env" ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Initialize database (optional)
if [ "$1" == "--init-db" ]; then
    echo "Initializing database..."
    python init_db.py
    if [ "$2" == "--with-sample-data" ]; then
        echo "Adding sample data..."
        python init_db.py --with-sample-data
    fi
fi

# Run the Flask application
echo "Starting Flask server..."
python app.py
