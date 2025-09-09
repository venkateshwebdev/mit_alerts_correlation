"""
Database utilities for handling read/write database connections
"""

import os
from sqlalchemy import create_engine
from typing import Optional

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def get_database_urls():
    """Get both read and write database URLs from environment variables"""
    
    # Write Database configuration
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = os.getenv('DB_PORT', '5432')
    DB_NAME = os.getenv('DB_NAME', 'mit_database')
    DB_USER = os.getenv('DB_USER', 'postgres')
    DB_PWD = os.getenv('DB_PWD', 'password')

    # Read Database configuration (fallback to write DB if not specified)
    DB_READ_HOST = os.getenv('DB_READ_HOST', DB_HOST)
    DB_READ_PORT = os.getenv('DB_READ_PORT', DB_PORT)
    DB_READ_NAME = os.getenv('DB_READ_NAME', DB_NAME)
    DB_READ_USER = os.getenv('DB_READ_USER', DB_USER)
    DB_READ_PWD = os.getenv('DB_READ_PWD', DB_PWD)

    # Construct URLs
    write_url = os.getenv('DATABASE_URL')
    if not write_url:
        write_url = f'postgresql://{DB_USER}:{DB_PWD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'

    read_url = os.getenv('DATABASE_READ_URL')
    if not read_url:
        read_url = f'postgresql://{DB_READ_USER}:{DB_READ_PWD}@{DB_READ_HOST}:{DB_READ_PORT}/{DB_READ_NAME}'

    return {
        'write': write_url,
        'read': read_url
    }

def get_read_engine():
    """Get SQLAlchemy engine for read operations"""
    urls = get_database_urls()
    return create_engine(urls['read'])

def get_write_engine():
    """Get SQLAlchemy engine for write operations"""
    urls = get_database_urls()
    return create_engine(urls['write'])

def test_connections():
    """Test both read and write database connections"""
    urls = get_database_urls()
    
    print("Database Configuration:")
    print(f"Write DB: {urls['write']}")
    print(f"Read DB:  {urls['read']}")
    
    try:
        # Test write connection
        write_engine = get_write_engine()
        with write_engine.connect() as conn:
            result = conn.execute("SELECT 1 as test")
            print("✅ Write database connection successful")
        
        # Test read connection
        read_engine = get_read_engine()
        with read_engine.connect() as conn:
            result = conn.execute("SELECT 1 as test")
            print("✅ Read database connection successful")
            
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False
    
    return True

if __name__ == "__main__":
    test_connections()
