"""
Database models for the APM Events API
Defines SQLAlchemy models matching the PostgreSQL schema
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

# We'll use the db instance from app.py
db = None

def init_db(database):
    """Initialize the db instance from app.py"""
    global db
    db = database

class ApmEvent(db.Model):
    """APM Event model - matches mit.apm_event table"""
    __tablename__ = 'apm_event'
    __table_args__ = {'schema': 'mit'}
    
    id = Column(Integer, primary_key=True)
    apm_provider_fetch_request_id = Column(Integer, ForeignKey('mit.od_apm_provider_fetch_request.id'), nullable=False)
    event_type = Column(String(255), nullable=False)
    event_data = Column(JSON)
    severity = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    fetch_request = relationship("OdApmProviderFetchRequest", back_populates="events")

class OdApmProviderFetchRequest(db.Model):
    """APM Provider Fetch Request model - matches mit.od_apm_provider_fetch_request table"""
    __tablename__ = 'od_apm_provider_fetch_request'
    __table_args__ = {'schema': 'mit'}
    
    id = Column(Integer, primary_key=True)
    apm_provider_source_id = Column(Integer, ForeignKey('mit.apm_provider_source.id'), nullable=False)
    request_status = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    events = relationship("ApmEvent", back_populates="fetch_request")
    provider_source = relationship("ApmProviderSource", back_populates="fetch_requests")

class ApmProviderSource(db.Model):
    """APM Provider Source model - matches mit.apm_provider_source table"""
    __tablename__ = 'apm_provider_source'
    __table_args__ = {'schema': 'mit'}
    
    id = Column(Integer, primary_key=True)
    apm_source_id = Column(Integer, ForeignKey('mit.apm_source.id'), nullable=False)
    provider_config = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    fetch_requests = relationship("OdApmProviderFetchRequest", back_populates="provider_source")
    apm_source = relationship("ApmSource", back_populates="provider_sources")

class ApmSource(db.Model):
    """APM Source model - matches mit.apm_source table"""
    __tablename__ = 'apm_source'
    __table_args__ = {'schema': 'mit'}
    
    id = Column(Integer, primary_key=True)
    source_name = Column(String(255), nullable=False)
    source_type = Column(String(100))
    configuration = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    provider_sources = relationship("ApmProviderSource", back_populates="apm_source")
    applications = relationship("Application", back_populates="apm_event_source")

class Application(db.Model):
    """Application model - matches mit.application table"""
    __tablename__ = 'application'
    __table_args__ = {'schema': 'mit'}
    
    id = Column(Integer, primary_key=True)
    apm_event_source_id = Column(Integer, ForeignKey('mit.apm_source.id'), nullable=False)
    application_name = Column(String(255), nullable=False)
    environment = Column(String(100))
    cluster_name = Column(String(255))
    namespace = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    apm_event_source = relationship("ApmSource", back_populates="applications")
