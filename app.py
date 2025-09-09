#!/usr/bin/env python3
"""
Flask API Server for APM Events
Converts the Go API functionality to Python with PostgreSQL integration
"""

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
import os
import logging
from dataclasses import dataclass, asdict
from marshmallow import Schema, fields, ValidationError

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

class FlexibleIntegerList(fields.Field):
    """A field that accepts either a single integer or a list of integers"""
    
    def _deserialize(self, value, attr, data, **kwargs):
        if value is None:
            return []
        
        # If it's already a list, validate each item
        if isinstance(value, list):
            try:
                return [int(item) for item in value]
            except (ValueError, TypeError):
                self.fail('invalid')
        
        # If it's a single value, convert to list
        try:
            return [int(value)]
        except (ValueError, TypeError):
            self.fail('invalid')
    
    default_error_messages = {'invalid': 'Not a valid integer or list of integers.'}

# Constants
INTERNAL_SERVER_ERROR = 'Internal server error'

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Database configuration - read from environment variables
# Write Database (for inserts/updates)
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'mit_database')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PWD = os.getenv('DB_PWD', 'password')

# Read Database (for queries) - fallback to write DB if not specified
DB_READ_HOST = os.getenv('DB_READ_HOST', DB_HOST)
DB_READ_PORT = os.getenv('DB_READ_PORT', DB_PORT)
DB_READ_NAME = os.getenv('DB_READ_NAME', DB_NAME)
DB_READ_USER = os.getenv('DB_READ_USER', DB_USER)
DB_READ_PWD = os.getenv('DB_READ_PWD', DB_PWD)

# Construct DATABASE_URLs from individual components or use full URLs if provided
DATABASE_URL = os.getenv('DATABASE_URL')
if not DATABASE_URL:
    DATABASE_URL = f'postgresql://{DB_USER}:{DB_PWD}@{DB_HOST}:{DB_PORT}/{DB_NAME}'

DATABASE_READ_URL = os.getenv('DATABASE_READ_URL')
if not DATABASE_READ_URL:
    DATABASE_READ_URL = f'postgresql://{DB_READ_USER}:{DB_READ_PWD}@{DB_READ_HOST}:{DB_READ_PORT}/{DB_READ_NAME}'

# Use read database for this API since we're primarily reading data
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_READ_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Store both URLs for potential future use
app.config['DATABASE_WRITE_URL'] = DATABASE_URL
app.config['DATABASE_READ_URL'] = DATABASE_READ_URL

# Initialize SQLAlchemy
db = SQLAlchemy(app)

@dataclass
class PaginationInfo:
    """Pagination information for API responses"""
    page: int = 1
    page_size: int = 10
    total_count: int = 0
    total_pages: int = 0

@dataclass
class ApmEventWithApp:
    """Data transfer object for APM Event with Application info"""
    id: int
    apm_provider_fetch_request_id: int
    first_seen: str
    last_seen: str
    count: int
    current_status: str
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any]
    ignore: bool
    application_id: int
    
class ParamsSchema(Schema):
    """Request parameters validation schema"""
    from_time = fields.DateTime(required=False, allow_none=True, data_key='from')
    to_time = fields.DateTime(required=False, allow_none=True, data_key='to')
    application_id = fields.Integer(required=False, allow_none=True)
    desc = fields.Boolean(required=False, load_default=False)
    page = fields.Integer(required=False, load_default=1)
    page_size = fields.Integer(required=False, allow_none=True)  # None means return all data

@app.route('/api/apm-events', methods=['GET'])
def list_apm_events_with_app():
    """
    List APM Events with Application information
    Equivalent to Go's ListAPMEventsWithApp function
    """
    try:
        # Validate request parameters
        schema = ParamsSchema()
        try:
            params = schema.load(request.args.to_dict())
        except ValidationError as err:
            return jsonify({'error': 'Invalid parameters', 'details': err.messages}), 400
        
        # Initialize pagination
        pagination = PaginationInfo(
            page=params.get('page', 1),
            page_size=params.get('page_size') or 10  # Default to 10 if None
        )
        
        # Start fresh transaction to avoid any previous transaction issues
        try:
            db.session.rollback()  # Ensure clean state
        except Exception:
            pass  # Ignore if no transaction to rollback
        
        # Build base query parts
        base_query = """
        FROM mit.apm_event ae
        INNER JOIN mit.od_apm_provider_fetch_request ofr ON ae.apm_provider_fetch_request_id = ofr.id
        INNER JOIN mit.apm_provider_source aps ON ofr.apm_provider_source_id = aps.id
        INNER JOIN mit.apm_source asrc ON aps.apm_source_id = asrc.id
        INNER JOIN mit.application app ON asrc.id = app.apm_event_source_id
        WHERE 1=1
        """
        
        query_params = {}
        where_conditions = []
        
        # Apply filters
        if params.get('from_time'):
            where_conditions.append("ae.created_at >= :from_time")
            query_params['from_time'] = params['from_time']
        
        if params.get('to_time'):
            where_conditions.append("ae.created_at <= :to_time")
            query_params['to_time'] = params['to_time']
        
        if params.get('application_id'):
            where_conditions.append("app.id = :app_id")
            query_params['app_id'] = params['application_id']
        
        # Add where conditions
        if where_conditions:
            base_query += " AND " + " AND ".join(where_conditions)
        
        # Get total count - simple and clean
        count_query = "SELECT COUNT(ae.id) " + base_query
        try:
            count_result = db.session.execute(db.text(count_query), query_params)
            pagination.total_count = count_result.scalar()
            logger.info(f"📊 Total count query executed successfully. Found {pagination.total_count} records")
        except Exception as e:
            logger.error(f"Error executing count query: {e}")
            # Rollback and try again with a new session
            db.session.rollback()
            count_result = db.session.execute(db.text(count_query), query_params)
            pagination.total_count = count_result.scalar()
            logger.info(f"📊 Count query retry successful. Found {pagination.total_count} records")
        
        # Build main data query - Use the actual columns that exist
        select_clause = """
        SELECT ae.id,
               ae.apm_provider_fetch_request_id,
               ae.first_seen,
               ae.last_seen,
               ae.count,
               ae.current_status,
               ae.created_at,
               ae.updated_at,
               ae.metadata,
               ae.ignore,
               app.id AS application_id
        """
        
        data_query = select_clause + base_query
        
        # Apply ordering
        if params.get('desc', False):
            data_query += " ORDER BY ae.created_at DESC"
        else:
            data_query += " ORDER BY ae.created_at ASC"
        
        # Apply pagination only if page_size was originally provided
        original_page_size = params.get('page_size')
        if original_page_size is not None:
            # Normal pagination
            pagination.page_size = original_page_size
            pagination.total_pages = (pagination.total_count + pagination.page_size - 1) // pagination.page_size
            offset = (pagination.page - 1) * pagination.page_size
            data_query += f" LIMIT {pagination.page_size} OFFSET {offset}"
        else:
            # Return all data
            pagination.page_size = pagination.total_count
            pagination.total_pages = 1
        
        # Execute main data query
        try:
            logger.info(f"🔍 Executing data query with parameters: {query_params}")
            logger.info(f"📝 SQL Query: {data_query}")
            results = db.session.execute(db.text(data_query), query_params)
            logger.info("✅ Data query executed successfully")
        except Exception as e:
            logger.error(f"Error executing data query: {e}")
            # Rollback and try again
            db.session.rollback()
            results = db.session.execute(db.text(data_query), query_params)
            logger.info("✅ Data query retry successful")
        
        # Convert results to DTOs
        events = []
        row_count = 0
        for row in results:
            row_count += 1
            # Map the row data to our data structure
            event = ApmEventWithApp(
                id=row[0],
                apm_provider_fetch_request_id=row[1],
                first_seen=row[2].isoformat() if row[2] else None,
                last_seen=row[3].isoformat() if row[3] else None,
                count=row[4],
                current_status=row[5] or "",
                created_at=row[6],
                updated_at=row[7],
                metadata=row[8] if row[8] else {},
                ignore=row[9] or False,
                application_id=row[10]
            )
            
            # Log first few events for debugging
            if row_count <= 3:
                logger.info(f"📋 Event {row_count}: ID={event.id}, Status={event.current_status}, App_ID={event.application_id}")
                logger.info(f"   📅 Created: {event.created_at}, First_seen: {event.first_seen}")
                if event.metadata:
                    logger.info(f"   📦 Metadata keys: {list(event.metadata.keys()) if isinstance(event.metadata, dict) else 'Not a dict'}")
            
            events.append(asdict(event))
        
        logger.info(f"📊 Processed {row_count} events from database")
        
        # Return response
        response = {
            'data': events,
            'pagination': asdict(pagination),
            'filters': {
                'from_time': params.get('from_time').isoformat() if params.get('from_time') else None,
                'to_time': params.get('to_time').isoformat() if params.get('to_time') else None,
                'application_id': params.get('application_id'),
                'desc': params.get('desc', False)
            }
        }
        
        logger.info(f"🎯 API Response Summary:")
        logger.info(f"   📊 Total Count: {response['pagination']['total_count']}")
        logger.info(f"   📄 Page: {response['pagination']['page']} of {response['pagination']['total_pages']}")
        logger.info(f"   📋 Events in response: {len(response['data'])}")
        logger.info(f"   🔍 Filters applied: {response['filters']}")
        
        return jsonify(response), 200
        
    except Exception as e:
        logger.error(f"Error in list_apm_events_with_app: {str(e)}")
        # Ensure session is rolled back on any error
        try:
            db.session.rollback()
        except Exception:
            pass
        return jsonify({'error': INTERNAL_SERVER_ERROR}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now(timezone.utc).isoformat()}), 200

@app.route('/api/analysis', methods=['GET'])
def get_analysis():
    """
    Get analyzed APM events with anomaly detection, correlations, and insights
    This integrates with the existing anomaly detection engine
    """
    try:
        # Validate request parameters using the same schema
        schema = ParamsSchema()
        try:
            params = schema.load(request.args.to_dict())
        except ValidationError as err:
            return jsonify({'error': 'Invalid parameters', 'details': err.messages}), 400
        
        logger.info(f"🔍 Starting analysis for timeframe: {params.get('from_time')} to {params.get('to_time')}")
        
        # Fetch the raw data from database
        raw_data = _fetch_apm_events_data(params)
        
        if not raw_data or not raw_data.get('data'):
            logger.warning("No data available for analysis")
            return jsonify({
                'error': 'No data available for the specified timeframe',
                'timestamp': datetime.now(timezone.utc).isoformat()
            }), 404
        
        logger.info(f"📊 Fetched {len(raw_data['data'])} events for analysis")
        
                # Save raw data to file for inspection
        try:
            import json
            raw_data_file = 'raw_database_data.json'
            with open(raw_data_file, 'w') as f:
                json.dump(raw_data, f, indent=2, default=str)
            logger.info(f"💾 Raw database data saved to {raw_data_file}")
        except Exception as e:
            logger.error(f"Failed to save raw data to file: {e}")
            
        
        # Convert database events to engine format
        normalized_events = _convert_db_to_engine_format(raw_data['data'])
        
        # Run the comprehensive analysis
        analysis_result = _run_comprehensive_analysis(normalized_events)
        
        if not analysis_result:
            logger.error("Analysis failed to complete")
            return jsonify({'error': 'Analysis failed to complete'}), 500
        
        logger.info("✅ Analysis completed successfully")
        return jsonify(analysis_result), 200
        
    except Exception as e:
        logger.error(f"Error in get_analysis: {str(e)}")
        # Ensure session is rolled back on any error
        try:
            db.session.rollback()
        except Exception:
            pass
        return jsonify({'error': INTERNAL_SERVER_ERROR}), 500

def _convert_db_to_engine_format(db_events: List[Dict]) -> List[Dict]:
    """Convert database events to the format expected by the analysis engine"""
    normalized_events = []
    
    for event in db_events:
        # Extract metadata for analysis
        metadata = event.get('metadata', {})
        
        # Convert timestamp to milliseconds (required by engine)
        created_at = event.get('created_at', '')
        ts_ms = 0
        if created_at:
            try:
                if isinstance(created_at, str):
                    # Parse ISO string and convert to milliseconds
                    dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                else:
                    # Assume it's already a datetime object
                    dt = created_at
                ts_ms = int(dt.timestamp() * 1000)
            except Exception as e:
                logger.warning(f"Failed to parse timestamp {created_at}: {e}")
                ts_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        
        # Create normalized event for engine (matching engine.py expected format)
        normalized_event = {
            'ts_ms': ts_ms,  # Required by engine
            'id': str(event.get('id', '')),
            'severity': _map_status_to_severity(event.get('current_status', '')),
            'message': metadata.get('event', {}).get('message', '') if isinstance(metadata.get('event'), dict) else '',
            'service': _extract_service_from_metadata(metadata),
            'tags_map': _extract_tags_from_metadata(metadata),  # engine expects tags_map
            'tokens': _extract_tokens_from_metadata(metadata),  # engine expects tokens
            'resource_id': _extract_resource_id_from_metadata(metadata),  # engine expects resource_id
            'monitor_key': _extract_monitor_key_from_metadata(metadata),  # engine expects monitor_key
            'monitor': {  # Required by engine for change attribution analysis
                'name': _extract_monitor_name_from_metadata(metadata),
                'id': _extract_monitor_id_from_metadata(metadata)
            },
            'transition': {  # Required by engine for change attribution analysis
                'type': _extract_transition_type_from_metadata(metadata),
                'source': _extract_transition_source_from_metadata(metadata),
                'dest': _extract_transition_dest_from_metadata(metadata)
            },
            'application_id': event.get('application_id'),
            'status': event.get('current_status', ''),
            'count': event.get('count', 1),
            'first_seen': event.get('first_seen'),
            'last_seen': event.get('last_seen'),
            'raw_metadata': metadata,
            'timestamp': created_at  # Keep original for reference
        }
        
        normalized_events.append(normalized_event)
    
    return normalized_events

def _map_status_to_severity(status: str) -> str:
    """Map current_status to severity levels"""
    status_lower = status.lower() if status else ''
    
    if any(word in status_lower for word in ['critical', 'error', 'fail', 'down']):
        return 'CRITICAL'
    elif any(word in status_lower for word in ['warning', 'warn', 'degraded']):
        return 'WARNING'
    elif any(word in status_lower for word in ['ok', 'healthy', 'up', 'normal']):
        return 'INFO'
    else:
        return 'ERROR'  # Default for unknown statuses

def _extract_service_from_metadata(metadata: Dict) -> str:
    """Extract service name from metadata"""
    if not isinstance(metadata, dict):
        return 'unknown'
    
    # Try various metadata fields that might contain service info
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        if 'service' in event_data:
            return str(event_data['service'])
        if 'pod_name' in event_data:
            return str(event_data['pod_name'])
        if 'resource' in event_data:
            return str(event_data['resource'])
    
    # Try direct metadata fields
    for field in ['service', 'pod_name', 'resource', 'monitor_name']:
        if field in metadata:
            return str(metadata[field])
    
    return 'kubernetes'  # Default service name

def _extract_transition_type_from_metadata(metadata: Dict) -> str:
    """Extract transition type from metadata"""
    if not isinstance(metadata, dict):
        return ''
    
    # Try to find transition type from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    transition = monitor.get('transition', {})
                    if isinstance(transition, dict):
                        trans_type = transition.get('transition_type')
                        if trans_type:
                            return str(trans_type)
    
    return ''

def _extract_transition_source_from_metadata(metadata: Dict) -> str:
    """Extract transition source state from metadata"""
    if not isinstance(metadata, dict):
        return ''
    
    # Try to find transition source from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    transition = monitor.get('transition', {})
                    if isinstance(transition, dict):
                        source = transition.get('source_state')
                        if source:
                            return str(source)
    
    return ''

def _extract_transition_dest_from_metadata(metadata: Dict) -> str:
    """Extract transition destination state from metadata"""
    if not isinstance(metadata, dict):
        return ''
    
    # Try to find transition destination from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    transition = monitor.get('transition', {})
                    if isinstance(transition, dict):
                        dest = transition.get('destination_state')
                        if dest:
                            return str(dest)
    
    return ''

def _extract_monitor_name_from_metadata(metadata: Dict) -> str:
    """Extract monitor name from metadata"""
    if not isinstance(metadata, dict):
        return 'unknown'
    
    # Try to find monitor name in the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    monitor_name = monitor.get('name')
                    if monitor_name:
                        return str(monitor_name)
    
    return 'unknown'

def _extract_monitor_id_from_metadata(metadata: Dict) -> str:
    """Extract monitor ID from metadata"""
    if not isinstance(metadata, dict):
        return 'unknown'
    
    # Try to find monitor ID in the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    monitor_id = monitor.get('id')
                    if monitor_id:
                        return str(monitor_id)
    
    return 'unknown'

def _extract_service_from_metadata(metadata: Dict) -> str:
    """Extract service name from metadata"""
    if not isinstance(metadata, dict):
        return 'unknown'
    
    # Try to find service identifiers from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            # Check for service in the attributes
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                service = attrs.get('service')
                if service and service != 'undefined':
                    return str(service)
            
            # Check tags for service info
            tags = attributes.get('tags', [])
            if isinstance(tags, list):
                for tag in tags:
                    if isinstance(tag, str):
                        if tag.startswith('service:'):
                            return tag.split(':', 1)[1]
                        elif tag.startswith('app:'):
                            return tag.split(':', 1)[1]
                        elif 'integration:' in tag:
                            return tag.split(':', 1)[1]
    
    return 'unknown'

def _extract_tags_from_metadata(metadata: Dict) -> Dict[str, str]:
    """Extract tags from metadata for analysis"""
    tags = {}
    
    if not isinstance(metadata, dict):
        return tags
    
    # Extract from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            # Extract from the tags array
            tags_list = attributes.get('tags', [])
            if isinstance(tags_list, list):
                for tag in tags_list:
                    if isinstance(tag, str):
                        if ':' in tag:
                            key, value = tag.split(':', 1)
                            tags[key] = value
                        else:
                            tags[tag] = 'true'
            
            # Also extract from nested attributes
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                for key, value in attrs.items():
                    if isinstance(value, (str, int, float)):
                        tags[f"attr_{key}"] = str(value)
    
    return tags

def _extract_tokens_from_metadata(metadata: Dict) -> List[str]:
    """Extract tokens from metadata for PMI analysis"""
    tokens = []
    
    if not isinstance(metadata, dict):
        return tokens
    
    # Extract from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            # Extract from tags array
            tags_list = attributes.get('tags', [])
            if isinstance(tags_list, list):
                tokens.extend([f"tag:{tag}" for tag in tags_list if isinstance(tag, str)])
            
            # Extract from nested attributes
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                # Monitor info
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    if 'name' in monitor:
                        tokens.append(f"monitor_name:{monitor['name']}")
                    if 'id' in monitor:
                        tokens.append(f"monitor_id:{monitor['id']}")
                    if 'groups' in monitor and isinstance(monitor['groups'], list):
                        tokens.extend([f"group:{group}" for group in monitor['groups']])
                
                # Event info
                evt = attrs.get('evt', {})
                if isinstance(evt, dict):
                    if 'name' in evt:
                        tokens.append(f"event_name:{evt['name']}")
                    if 'type' in evt:
                        tokens.append(f"event_type:{evt['type']}")
                
                # Status and priority
                if 'status' in attrs:
                    tokens.append(f"status:{attrs['status']}")
                if 'priority' in attrs:
                    tokens.append(f"priority:{attrs['priority']}")
    
    return tokens

def _extract_resource_id_from_metadata(metadata: Dict) -> str:
    """Extract resource ID from metadata"""
    if not isinstance(metadata, dict):
        return 'unknown'
    
    # Try to find resource identifiers from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            # Look for pod_name, cluster info in tags
            tags_list = attributes.get('tags', [])
            if isinstance(tags_list, list):
                pod_name = None
                cluster_name = None
                
                for tag in tags_list:
                    if isinstance(tag, str):
                        if tag.startswith('pod_name:'):
                            pod_name = tag.split(':', 1)[1]
                        elif tag.startswith('kube_cluster_name:'):
                            cluster_name = tag.split(':', 1)[1]
                
                if pod_name and cluster_name:
                    return f"resource:{cluster_name}/{pod_name}"
                elif pod_name:
                    return f"resource:{pod_name}"
                elif cluster_name:
                    return f"resource:{cluster_name}"
    
    return 'resource:unknown'

def _extract_monitor_key_from_metadata(metadata: Dict) -> str:
    """Extract monitor key from metadata"""
    if not isinstance(metadata, dict):
        return 'unknown'
    
    # Try to find monitor identifiers from the actual data structure
    event_data = metadata.get('event', {})
    if isinstance(event_data, dict):
        attributes = event_data.get('attributes', {})
        if isinstance(attributes, dict):
            attrs = attributes.get('attributes', {})
            if isinstance(attrs, dict):
                monitor = attrs.get('monitor', {})
                if isinstance(monitor, dict):
                    monitor_id = monitor.get('id')
                    if monitor_id:
                        # Look for groups to create a more specific key
                        groups = monitor.get('groups', [])
                        if isinstance(groups, list) and groups:
                            group_str = ','.join(groups)
                            return f"monitor:{monitor_id}|{group_str}"
                        else:
                            return f"monitor:{monitor_id}"
    
    return 'monitor:unknown'

def _run_comprehensive_analysis(normalized_events: List[Dict]) -> Optional[Dict]:
    """Run the comprehensive analysis using the engine"""
    try:
        from engine import (
            build_series_map, 
            calculate_adaptive_thresholds,
            detect_data_drift,
            classify_severity_context,
            detect_bursts,
            cross_corr_lead_lag,
            pmi_cooccurrence,
            change_attribution,
            deduplicate_pmi_cooccurrences,
            deduplicate_burst_correlations,
            generate_insights
        )
        
        if not normalized_events:
            return None
        
        logger.info("🧮 Building time series from normalized events")
        series_map = build_series_map(normalized_events)
        
        if not series_map:
            logger.warning("No time series could be built")
            return None
        
        logger.info("📐 Calculating adaptive thresholds")
        adaptive_thresholds = calculate_adaptive_thresholds(normalized_events)
        
        logger.info("🔍 Detecting data drift")
        drift_result = detect_data_drift(normalized_events)
        
        logger.info("⚖️ Classifying severity context")
        severity_context = classify_severity_context(normalized_events)
        
        logger.info("💥 Detecting burst correlations")
        burst_pairs = detect_bursts(series_map, adaptive_thresholds['z_score_threshold'])
        
        logger.info("⏱️ Analyzing lead-lag relationships")
        lead_lag_pairs = cross_corr_lead_lag(series_map, adaptive_thresholds=adaptive_thresholds)
        
        logger.info("🔗 Computing PMI co-occurrences")
        pmi_results = pmi_cooccurrence(normalized_events,
                                     min_support=2,
                                     pmi_threshold=adaptive_thresholds['pmi_threshold'])
        
        logger.info("📊 Performing change attribution analysis")
        attribution_results = change_attribution(normalized_events)
        
        # Deduplication
        logger.info("🔄 Applying deduplication")
        original_pmi_count = len(pmi_results)
        original_burst_count = len(burst_pairs)
        
        pmi_results = deduplicate_pmi_cooccurrences(pmi_results)
        burst_pairs = deduplicate_burst_correlations(burst_pairs)
        
        deduplication_stats = {
            'pmi': {
                'original_count': original_pmi_count,
                'deduplicated_count': len(pmi_results),
                'duplicates_removed': original_pmi_count - len(pmi_results)
            },
            'burst_correlations': {
                'original_count': original_burst_count,
                'deduplicated_count': len(burst_pairs),
                'duplicates_removed': original_burst_count - len(burst_pairs)
            },
            'total_duplicates_removed': (original_pmi_count - len(pmi_results)) + (original_burst_count - len(burst_pairs))
        }
        
        logger.info("🎯 Generating comprehensive insights")
        insights = generate_insights(
            normalized_events=normalized_events,
            burst_pairs=burst_pairs,
            lead_lag_pairs=lead_lag_pairs,
            pmi_results=pmi_results,
            attribution_results=attribution_results,
            adaptive_thresholds=adaptive_thresholds,
            drift_result=drift_result,
            severity_context=severity_context,
            deduplication_stats=deduplication_stats
        )
        
        return insights
        
    except Exception as e:
        logger.error(f"Comprehensive analysis failed: {str(e)}")
        return None

def _fetch_apm_events_data(params: Dict) -> Optional[Dict]:
    """Helper to fetch ALL raw APM events data from database (no pagination)"""
    try:
        query_params = {}
        where_clauses = ["1=1"]
        
        # Time range filtering (required for analysis)
        if params.get('from_time'):
            where_clauses.append("ae.created_at >= :from_time")
            query_params['from_time'] = params['from_time']
        
        if params.get('to_time'):
            where_clauses.append("ae.created_at <= :to_time")
            query_params['to_time'] = params['to_time']
        
        # Application filtering (optional)
        if params.get('application_id'):
            where_clauses.append("app.id = :app_id")
            query_params['app_id'] = params['application_id']
        
        where_clause = " AND ".join(where_clauses)
        
        # No pagination - fetch ALL records for analysis
        data_query = f"""
        SELECT ae.id,
               ae.apm_provider_fetch_request_id,
               ae.first_seen,
               ae.last_seen,
               ae.count,
               ae.current_status,
               ae.created_at,
               ae.updated_at,
               ae.metadata,
               ae.ignore,
               app.id AS application_id
        
        FROM mit.apm_event ae
        INNER JOIN mit.od_apm_provider_fetch_request ofr ON ae.apm_provider_fetch_request_id = ofr.id
        INNER JOIN mit.apm_provider_source aps ON ofr.apm_provider_source_id = aps.id
        INNER JOIN mit.apm_source asrc ON aps.apm_source_id = asrc.id
        INNER JOIN mit.application app ON asrc.id = app.apm_event_source_id
        WHERE {where_clause}
        ORDER BY ae.created_at ASC
        """
        
        logger.info(f"📝 Executing query with params: {query_params}")
        results = db.session.execute(db.text(data_query), query_params)
        
        events = []
        for row in results:
            event = {
                'id': row[0],
                'apm_provider_fetch_request_id': row[1],
                'first_seen': row[2].isoformat() if row[2] else None,
                'last_seen': row[3].isoformat() if row[3] else None,
                'count': row[4],
                'current_status': row[5] or "",
                'created_at': row[6].isoformat() if row[6] else None,
                'updated_at': row[7].isoformat() if row[7] else None,
                'metadata': row[8] if row[8] else {},
                'ignore': row[9] or False,
                'application_id': row[10]
            }
            events.append(event)
        
        logger.info(f"📊 Fetched {len(events)} total events for analysis")
        return {'data': events}
        
    except Exception as e:
        logger.error(f"Error fetching APM events data: {str(e)}")
        db.session.rollback()
        return None

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': INTERNAL_SERVER_ERROR}), 500

if __name__ == '__main__':
    # Create tables if they don't exist (in a real app, use migrations)
    with app.app_context():
        try:
            # Test database connection
            db.session.execute(db.text('SELECT 1'))
            logger.info("Database connection successful")
        except Exception as e:
            logger.error(f"Database connection failed: {str(e)}")
    
    # Run the Flask app
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'False').lower() == 'true'
    
    logger.info(f"Starting Flask app on port {port}")
    app.run(host='0.0.0.0', port=port, debug=debug)
