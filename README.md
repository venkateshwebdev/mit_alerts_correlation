# APM Events Python API Server

This is a Python Flask API server that provides APM (Application Performance Monitoring) events data from a PostgreSQL database. It's designed to replace and enhance the functionality of a Go-based API, providing correlation analysis and anomaly detection capabilities.

## Features

- **APM Events API**: Fetch APM events with application information, pagination, and filtering
- **Correlation Analysis**: Integrated anomaly detection and correlation analysis using the existing engine
- **PostgreSQL Integration**: Full database integration with proper schema management
- **RESTful API**: Clean REST endpoints with proper error handling and validation
- **Health Monitoring**: Health check endpoints for monitoring

## API Endpoints

### GET `/api/apm-events`
Fetch APM events with application information (equivalent to Go's `ListAPMEventsWithApp`)

**Query Parameters:**
- `from_time` (optional): Start time for filtering (ISO format)
- `to_time` (optional): End time for filtering (ISO format)
- `application_ids` (optional): Comma-separated list of application IDs
- `desc` (optional): Sort in descending order by created_at (default: false)
- `page` (optional): Page number for pagination (default: 1)
- `page_size` (optional): Items per page (default: 10)

**Response:**
```json
{
  "data": [
    {
      "id": 1,
      "apm_provider_fetch_request_id": 1,
      "event_type": "database_connection_error",
      "event_data": {"error": "Connection timeout"},
      "severity": "critical",
      "created_at": "2025-09-09T10:00:00Z",
      "updated_at": "2025-09-09T10:00:00Z",
      "application_id": 1
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 10,
    "total_count": 25,
    "total_pages": 3
  }
}
```

### GET `/api/correlations`
Get correlation analysis results from the anomaly detection engine

**Response:**
```json
{
  "burst_correlations": [...],
  "lead_lag_correlations": [...],
  "pmi_correlations": [...],
  "change_attribution": [...]
}
```

### GET `/api/health`
Health check endpoint

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-09-09T10:00:00Z"
}
```

## Database Schema

The API uses the following PostgreSQL schema in the `mit` namespace:

- `mit.apm_source` - APM data sources
- `mit.application` - Applications being monitored
- `mit.apm_provider_source` - Provider source configurations
- `mit.od_apm_provider_fetch_request` - Fetch request records
- `mit.apm_event` - APM events (main table)

## Setup and Installation

### Prerequisites

- Python 3.8+
- PostgreSQL 12+
- Virtual environment (recommended)

### Quick Start

1. **Clone and setup:**
   ```bash
   cd /path/to/Alerts-python-server
   ```

2. **Install dependencies:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your database credentials
   ```

4. **Initialize database:**
   ```bash
   python init_db.py --with-sample-data
   ```

5. **Run the server:**
   ```bash
   python app.py
   # OR use the convenience script:
   ./run.sh --init-db --with-sample-data
   ```

### Environment Configuration

Copy `.env.example` to `.env` and configure:

```bash
# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/mit_database

# Flask Configuration
FLASK_ENV=development
DEBUG=True
PORT=5000

# Engine Configuration
BUCKET_SEC=60
MAX_LAG_BUCKETS=10
PMI_MIN_SUPPORT=2
# ... other engine parameters
```

## Usage Examples

### Python Client

```python
from api_client_example import ApmEventsClient
from datetime import datetime, timedelta

# Initialize client
client = ApmEventsClient("http://localhost:5000")

# Get recent events
events = client.get_apm_events(
    from_time=datetime.now() - timedelta(hours=24),
    desc=True,
    page=1,
    page_size=10
)

# Get correlation analysis
correlations = client.get_correlations()
```

### cURL Examples

```bash
# Get recent events
curl "http://localhost:5000/api/apm-events?desc=true&page=1&page_size=5"

# Get events for specific applications
curl "http://localhost:5000/api/apm-events?application_ids=1,2&desc=true"

# Get events in time range
curl "http://localhost:5000/api/apm-events?from_time=2025-09-08T00:00:00Z&to_time=2025-09-09T23:59:59Z"

# Health check
curl "http://localhost:5000/api/health"

# Get correlations
curl "http://localhost:5000/api/correlations"
```

## Integration with Existing Engine

The API integrates with the existing `engine.py` anomaly detection system:

- The `/api/correlations` endpoint runs the correlation analysis
- Engine configuration is controlled via environment variables
- Results are formatted for dashboard consumption

## Development

### Project Structure

```
Alerts-python-server/
├── app.py                    # Main Flask application
├── models.py                 # SQLAlchemy database models
├── init_db.py               # Database initialization script
├── engine.py                # Existing anomaly detection engine
├── api_client_example.py    # Example API client
├── requirements.txt         # Python dependencies
├── run.sh                   # Convenience startup script
├── .env.example            # Environment template
└── README.md               # This file
```

### Running Tests

```bash
# Install test dependencies (if needed)
pip install pytest requests

# Run the example client as a test
python api_client_example.py
```

### Database Management

```bash
# Initialize fresh database
python init_db.py

# Initialize with sample data
python init_db.py --with-sample-data

# Or use the run script
./run.sh --init-db --with-sample-data
```

## Deployment

### Docker (Optional)

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 5000
CMD ["python", "app.py"]
```

### Production Considerations

- Use a production WSGI server like Gunicorn
- Set `FLASK_ENV=production` in production
- Use connection pooling for PostgreSQL
- Configure proper logging and monitoring
- Set up database migrations for schema changes

## Comparison with Go API

This Python API provides equivalent functionality to the Go `ListAPMEventsWithApp` function:

**Go Version:**
```go
func (a *apmRepo) ListAPMEventsWithApp(ctx context.Context, pagination *utils.PaginationInfo, params utils.Params) ([]dto.ApmEventWithApp, error)
```

**Python Equivalent:**
```python
@app.route('/api/apm-events', methods=['GET'])
def list_apm_events_with_app():
```

**Key Improvements:**
- RESTful API design
- Built-in validation with Marshmallow
- Integrated correlation analysis
- Better error handling and logging
- Environment-based configuration

## Troubleshooting

### Common Issues

1. **Database Connection Error:**
   - Check `DATABASE_URL` in `.env`
   - Ensure PostgreSQL is running
   - Verify database exists and user has permissions

2. **Import Errors:**
   - Ensure virtual environment is activated
   - Run `pip install -r requirements.txt`

3. **Port Already in Use:**
   - Change `PORT` in `.env`
   - Or kill existing process: `lsof -ti:5000 | xargs kill`

### Logs and Debugging

- Set `DEBUG=True` in `.env` for detailed error messages
- Check application logs for database and API errors
- Use the health check endpoint to verify server status

## Contributing

1. Follow PEP 8 style guidelines
2. Add tests for new functionality
3. Update documentation for API changes
4. Use type hints where possible
