# How to Use the Python APM Events API from Your Next.js App

## 🚀 Current Status
Your Python API server is now running at: `http://localhost:5000`

## 📋 Available Endpoints

### 1. Health Check
```bash
GET http://localhost:5000/api/health
```

### 2. APM Events (Equivalent to your Go API)
```bash
GET http://localhost:5000/api/apm-events
```

### 3. Correlation Analysis
```bash
GET http://localhost:5000/api/correlations
```

## 🧪 Test the API

### Using cURL:
```bash
# Health check
curl http://localhost:5000/api/health

# Get all events (no pagination)
curl http://localhost:5000/api/apm-events

# Get events with pagination
curl "http://localhost:5000/api/apm-events?page=1&page_size=5"

# Get events with time range (all data)
curl "http://localhost:5000/api/apm-events?from=2025-08-05T07%3A23%3A55.828Z&to=2025-09-08T07%3A23%3A55.828Z&desc=true"

# Get events with time range and pagination
curl "http://localhost:5000/api/apm-events?page=1&page_size=50&from=2025-08-05T07%3A23%3A55.828Z&to=2025-09-08T07%3A23%3A55.828Z&desc=true"

# Get events for specific applications
curl "http://localhost:5000/api/apm-events?application_ids=1,2"

# Get correlations
curl http://localhost:5000/api/correlations
```

## 🔧 Integration with Your Next.js App

### Option 1: Using fetch() in your Next.js API routes

Create `pages/api/apm-events.js` or `app/api/apm-events/route.js`:

```javascript
// Next.js API Route (App Router)
export async function GET(request) {
  const { searchParams } = new URL(request.url);
  
  // Forward query parameters
  const params = new URLSearchParams({
    page: searchParams.get('page') || '1',
    page_size: searchParams.get('page_size') || '10',
    desc: searchParams.get('desc') || 'false',
    ...(searchParams.get('application_ids') && { 
      application_ids: searchParams.get('application_ids') 
    })
  });

  try {
    const response = await fetch(`http://localhost:5000/api/apm-events?${params}`);
    const data = await response.json();
    
    return Response.json(data);
  } catch (error) {
    return Response.json({ error: 'Failed to fetch APM events' }, { status: 500 });
  }
}
```

### Option 2: Direct API calls from your React components

```jsx
// React Hook for APM Events
import { useState, useEffect } from 'react';

export function useApmEvents(filters = {}) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function fetchEvents() {
      try {
        setLoading(true);
        
        const params = new URLSearchParams({
          page: filters.page || 1,
          page_size: filters.pageSize || 10,
          desc: filters.desc || false,
          ...(filters.applicationIds && { 
            application_ids: filters.applicationIds.join(',') 
          })
        });

        const response = await fetch(`http://localhost:5000/api/apm-events?${params}`);
        const result = await response.json();
        
        setData(result);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    fetchEvents();
  }, [filters]);

  return { data, loading, error };
}

// Usage in component
export default function ApmEventsPage() {
  const { data, loading, error } = useApmEvents({
    page: 1,
    pageSize: 10,
    desc: true,
    applicationIds: [1, 2]
  });

  if (loading) return <div>Loading...</div>;
  if (error) return <div>Error: {error}</div>;

  return (
    <div>
      <h1>APM Events</h1>
      <div>Total: {data?.pagination?.total_count}</div>
      
      {data?.data?.map(event => (
        <div key={event.id} className="event-card">
          <h3>{event.event_type}</h3>
          <p>Severity: {event.severity}</p>
          <p>App ID: {event.application_id}</p>
          <p>Time: {event.created_at}</p>
          <pre>{JSON.stringify(event.event_data, null, 2)}</pre>
        </div>
      ))}
    </div>
  );
}
```

### Option 3: Using SWR or React Query

```jsx
// Using SWR
import useSWR from 'swr';

const fetcher = (url) => fetch(url).then(res => res.json());

export function ApmEventsList() {
  const { data, error, isLoading } = useSWR(
    'http://localhost:5000/api/apm-events?desc=true&page_size=20',
    fetcher
  );

  if (error) return <div>Failed to load</div>;
  if (isLoading) return <div>Loading...</div>;

  return (
    <div>
      {data.data.map(event => (
        <EventCard key={event.id} event={event} />
      ))}
    </div>
  );
}
```

## 🔄 Example API Responses

### APM Events Response:
```json
{
  "data": [
    {
      "id": 1,
      "apm_provider_fetch_request_id": 1,
      "event_type": "database_connection_error",
      "event_data": {
        "error": "Connection timeout",
        "resource": "prod-cluster/database-main-pod"
      },
      "severity": "critical",
      "created_at": "2025-09-09T10:00:00Z",
      "updated_at": "2025-09-09T10:00:00Z",
      "application_id": 1
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 10,
    "total_count": 5,
    "total_pages": 1
  },
  "message": "Demo data - Configure database credentials in .env to connect to real database"
}
```

### Health Check Response:
```json
{
  "status": "healthy",
  "timestamp": "2025-09-09T14:30:00Z",
  "mode": "demo",
  "message": "API server is running in demo mode"
}
```

## 🗄️ Production Setup

### 1. Configure Real Database
Update your `.env` file:
```bash
DB_NAME=your_real_database
DB_USER=your_username
DB_PWD=your_password
DB_READ_NAME=your_read_database
DB_READ_USER=your_read_username
DB_READ_PWD=your_read_password
```

### 2. Use the Production App
Once database is configured, use `app.py` instead of `simple_demo.py`:
```bash
./venv/bin/python app.py
```

### 3. CORS Configuration
The API already includes CORS headers, so your Next.js app can call it directly.

## 🚦 Query Parameters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `page` | integer | Page number (default: 1) | `?page=2` |
| `page_size` | integer | Items per page (omit to get ALL data) | `?page_size=25` |
| `desc` | boolean | Sort descending by created_at | `?desc=true` |
| `application_ids` | string | Comma-separated app IDs | `?application_ids=1,2,3` |
| `from` | ISO datetime | Start time filter | `?from=2025-08-05T07:23:55.828Z` |
| `to` | ISO datetime | End time filter | `?to=2025-09-08T07:23:55.828Z` |

### **Important Notes:**
- **No `page_size`**: Returns ALL matching data in a single response
- **Time format**: Use ISO format with Z suffix: `2025-09-08T07:23:55.828Z`
- **URL encoding**: Encode special characters (`:` becomes `%3A`)

## 🔍 Next Steps

1. **Test the current demo API** with the examples above
2. **Configure your database credentials** in `.env`
3. **Switch to the production app** (`app.py`)
4. **Integrate with your Next.js app** using the examples
5. **Add authentication** if needed
6. **Deploy to production** using Docker or your preferred method

Your Python API is now ready to replace your Go API! 🎉
