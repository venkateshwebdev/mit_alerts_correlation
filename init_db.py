#!/usr/bin/env python3
"""
Database initialization script
Creates the necessary tables and indexes for the APM Events API
"""

import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
import logging

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not installed, environment variables should be set manually
    pass

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration - read from environment variables
# Use write database for initialization since we're creating tables
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'mit_database')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PWD = os.getenv('DB_PWD', 'password')

# Construct DATABASE_URL from individual components or use full URL if provided
DATABASE_URL = os.getenv('DATABASE_URL')
if not DATABASE_URL:
    DATABASE_URL = f'postgresql://{DB_USER}:{DB_PWD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'

logger.info(f"Connecting to database: {DB_HOST}:{DB_PORT}/{DB_NAME} as {DB_USER}")

def create_schema_and_tables():
    """Create the schema and tables if they don't exist"""
    
    engine = create_engine(DATABASE_URL)
    
    # SQL to create schema and tables
    schema_sql = """
    -- Create schema if it doesn't exist
    CREATE SCHEMA IF NOT EXISTS mit;
    
    -- Create apm_source table
    CREATE TABLE IF NOT EXISTS mit.apm_source (
        id SERIAL PRIMARY KEY,
        source_name VARCHAR(255) NOT NULL,
        source_type VARCHAR(100),
        configuration JSONB,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Create application table
    CREATE TABLE IF NOT EXISTS mit.application (
        id SERIAL PRIMARY KEY,
        apm_event_source_id INTEGER REFERENCES mit.apm_source(id),
        application_name VARCHAR(255) NOT NULL,
        environment VARCHAR(100),
        cluster_name VARCHAR(255),
        namespace VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Create apm_provider_source table
    CREATE TABLE IF NOT EXISTS mit.apm_provider_source (
        id SERIAL PRIMARY KEY,
        apm_source_id INTEGER REFERENCES mit.apm_source(id),
        provider_config JSONB,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Create od_apm_provider_fetch_request table
    CREATE TABLE IF NOT EXISTS mit.od_apm_provider_fetch_request (
        id SERIAL PRIMARY KEY,
        apm_provider_source_id INTEGER REFERENCES mit.apm_provider_source(id),
        request_status VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Create apm_event table
    CREATE TABLE IF NOT EXISTS mit.apm_event (
        id SERIAL PRIMARY KEY,
        apm_provider_fetch_request_id INTEGER REFERENCES mit.od_apm_provider_fetch_request(id),
        event_type VARCHAR(255) NOT NULL,
        event_data JSONB,
        severity VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    
    -- Create indexes for better performance
    CREATE INDEX IF NOT EXISTS idx_apm_event_created_at ON mit.apm_event(created_at);
    CREATE INDEX IF NOT EXISTS idx_apm_event_severity ON mit.apm_event(severity);
    CREATE INDEX IF NOT EXISTS idx_application_cluster ON mit.application(cluster_name);
    CREATE INDEX IF NOT EXISTS idx_application_namespace ON mit.application(namespace);
    
    -- Create updated_at trigger function
    CREATE OR REPLACE FUNCTION update_updated_at_column()
    RETURNS TRIGGER AS $$
    BEGIN
        NEW.updated_at = CURRENT_TIMESTAMP;
        RETURN NEW;
    END;
    $$ language 'plpgsql';
    
    -- Create triggers for updated_at
    DROP TRIGGER IF EXISTS update_apm_source_updated_at ON mit.apm_source;
    CREATE TRIGGER update_apm_source_updated_at
        BEFORE UPDATE ON mit.apm_source
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
        
    DROP TRIGGER IF EXISTS update_application_updated_at ON mit.application;
    CREATE TRIGGER update_application_updated_at
        BEFORE UPDATE ON mit.application
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
        
    DROP TRIGGER IF EXISTS update_apm_provider_source_updated_at ON mit.apm_provider_source;
    CREATE TRIGGER update_apm_provider_source_updated_at
        BEFORE UPDATE ON mit.apm_provider_source
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
        
    DROP TRIGGER IF EXISTS update_od_apm_provider_fetch_request_updated_at ON mit.od_apm_provider_fetch_request;
    CREATE TRIGGER update_od_apm_provider_fetch_request_updated_at
        BEFORE UPDATE ON mit.od_apm_provider_fetch_request
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
        
    DROP TRIGGER IF EXISTS update_apm_event_updated_at ON mit.apm_event;
    CREATE TRIGGER update_apm_event_updated_at
        BEFORE UPDATE ON mit.apm_event
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """
    
    try:
        with engine.connect() as connection:
            # Execute schema creation
            for statement in schema_sql.split(';'):
                if statement.strip():
                    connection.execute(text(statement))
            
            connection.commit()
            logger.info("Database schema and tables created successfully")
            
    except SQLAlchemyError as e:
        logger.error(f"Error creating database schema: {str(e)}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        sys.exit(1)

def insert_sample_data():
    """Insert some sample data for testing"""
    
    engine = create_engine(DATABASE_URL)
    
    sample_data_sql = """
    -- Insert sample apm_source
    INSERT INTO mit.apm_source (source_name, source_type, configuration)
    VALUES 
        ('datadog-prod', 'datadog', '{"api_key": "sample_key", "application_key": "sample_app_key"}'),
        ('victoria-logs-prod', 'victoria_logs', '{"endpoint": "http://victoria-logs:8428"}')
    ON CONFLICT DO NOTHING;
    
    -- Insert sample applications
    INSERT INTO mit.application (apm_event_source_id, application_name, environment, cluster_name, namespace)
    VALUES 
        (1, 'database-main-pod', 'production', 'prod-cluster', 'default'),
        (1, 'message-queue-main-pod', 'production', 'prod-cluster', 'default'),
        (2, 'api-gateway', 'production', 'prod-cluster', 'api')
    ON CONFLICT DO NOTHING;
    
    -- Insert sample provider sources
    INSERT INTO mit.apm_provider_source (apm_source_id, provider_config)
    VALUES 
        (1, '{"fetch_interval": 60, "alert_types": ["error", "warning"]}'),
        (2, '{"fetch_interval": 30, "log_levels": ["error", "critical"]}')
    ON CONFLICT DO NOTHING;
    
    -- Insert sample fetch requests
    INSERT INTO mit.od_apm_provider_fetch_request (apm_provider_source_id, request_status)
    VALUES 
        (1, 'completed'),
        (2, 'completed')
    ON CONFLICT DO NOTHING;
    
    -- Insert sample events
    INSERT INTO mit.apm_event (apm_provider_fetch_request_id, event_type, event_data, severity)
    VALUES 
        (1, 'database_connection_error', '{"error": "Connection timeout", "resource": "prod-cluster/database-main-pod"}', 'critical'),
        (1, 'high_memory_usage', '{"memory_usage": "95%", "resource": "prod-cluster/message-queue-main-pod"}', 'warning'),
        (2, 'api_error_rate_spike', '{"error_rate": "25%", "resource": "prod-cluster/api-gateway"}', 'error')
    ON CONFLICT DO NOTHING;
    """
    
    try:
        with engine.connect() as connection:
            connection.execute(text(sample_data_sql))
            connection.commit()
            logger.info("Sample data inserted successfully")
            
    except SQLAlchemyError as e:
        logger.error(f"Error inserting sample data: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error inserting sample data: {str(e)}")

if __name__ == '__main__':
    logger.info("Initializing database...")
    create_schema_and_tables()
    
    if len(sys.argv) > 1 and sys.argv[1] == '--with-sample-data':
        logger.info("Inserting sample data...")
        insert_sample_data()
    
    logger.info("Database initialization complete!")
