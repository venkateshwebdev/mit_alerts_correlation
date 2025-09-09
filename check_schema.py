#!/usr/bin/env python3
"""
Quick database schema check to see what columns exist in mit.apm_event
"""

import os
import sys
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)

# Database configuration
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'mit_database')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PWD = os.getenv('DB_PWD', 'password')

DATABASE_URL = f'postgresql://{DB_USER}:{DB_PWD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

with app.app_context():
    try:
        print("🔍 Checking mit.apm_event table schema...")
        
        # Get table columns
        result = db.session.execute(db.text("""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns 
            WHERE table_schema = 'mit' AND table_name = 'apm_event'
            ORDER BY ordinal_position
        """))
        
        columns = []
        print("\n📋 Columns in mit.apm_event:")
        for row in result:
            print(f"  ✓ {row[0]} ({row[1]}) {'NULL' if row[2] == 'YES' else 'NOT NULL'}")
            columns.append(row[0])
        
        if not columns:
            print("❌ No columns found. Table might not exist or schema might be different.")
            sys.exit(1)
        
        print(f"\n📊 Total columns found: {len(columns)}")
        
        # Test a simple query
        print("\n🧪 Testing simple query...")
        test_query = f"SELECT {', '.join(columns[:5])} FROM mit.apm_event LIMIT 1"
        result = db.session.execute(db.text(test_query))
        row = result.fetchone()
        
        if row:
            print("✅ Simple query works!")
            print("Sample data:")
            for i, col in enumerate(columns[:5]):
                print(f"  {col}: {row[i]}")
        else:
            print("⚠️  Query works but no data found")
        
        # Generate proper SELECT clause
        print(f"\n🔧 Suggested SELECT clause for your query:")
        select_columns = [f"ae.{col}" for col in columns]
        select_columns.append("app.id AS application_id")
        print(f"SELECT {', '.join(select_columns)}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

print("\n🎉 Schema check complete!")
