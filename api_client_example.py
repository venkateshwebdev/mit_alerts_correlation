#!/usr/bin/env python3
"""
Example API client for testing the APM Events API
This demonstrates how to call the Python API from another application
"""

import requests
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional

class ApmEventsClient:
    """Client for interacting with the APM Events API"""
    
    def __init__(self, base_url: str = "http://localhost:5000"):
        self.base_url = base_url.rstrip('/')
    
    def get_apm_events(self, 
                      from_time: Optional[datetime] = None,
                      to_time: Optional[datetime] = None,
                      application_ids: Optional[List[int]] = None,
                      desc: bool = False,
                      page: int = 1,
                      page_size: int = 10) -> Dict:
        """
        Get APM events with application information
        
        Args:
            from_time: Start time for filtering events
            to_time: End time for filtering events
            application_ids: List of application IDs to filter by
            desc: Sort in descending order by created_at
            page: Page number for pagination
            page_size: Number of items per page
            
        Returns:
            Dictionary containing events data and pagination info
        """
        
        url = f"{self.base_url}/api/apm-events"
        params = {
            'page': page,
            'page_size': page_size,
            'desc': desc
        }
        
        if from_time:
            params['from_time'] = from_time.isoformat()
        
        if to_time:
            params['to_time'] = to_time.isoformat()
            
        if application_ids:
            # Handle multiple application IDs - convert to comma-separated string
            params['application_ids'] = ','.join(map(str, application_ids))
        
        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json()
        
        except requests.exceptions.RequestException as e:
            print(f"Error calling API: {e}")
            return {"error": str(e)}
    
    def get_correlations(self) -> Dict:
        """
        Get correlation analysis results
        
        Returns:
            Dictionary containing correlation analysis data
        """
        
        url = f"{self.base_url}/api/correlations"
        
        try:
            response = requests.get(url)
            response.raise_for_status()
            return response.json()
        
        except requests.exceptions.RequestException as e:
            print(f"Error calling correlations API: {e}")
            return {"error": str(e)}
    
    def health_check(self) -> Dict:
        """
        Check if the API server is healthy
        
        Returns:
            Dictionary containing health status
        """
        
        url = f"{self.base_url}/api/health"
        
        try:
            response = requests.get(url)
            response.raise_for_status()
            return response.json()
        
        except requests.exceptions.RequestException as e:
            print(f"Error calling health check API: {e}")
            return {"error": str(e)}

def main():
    """Example usage of the API client"""
    
    # Initialize client
    client = ApmEventsClient("http://localhost:5000")
    
    print("Testing APM Events API Client\n")
    
    # 1. Health check
    print("1. Health Check:")
    health = client.health_check()
    print(json.dumps(health, indent=2))
    print()
    
    # 2. Get recent events (last 24 hours)
    print("2. Get Recent Events (last 24 hours):")
    from_time = datetime.now() - timedelta(days=1)
    events = client.get_apm_events(
        from_time=from_time,
        desc=True,
        page=1,
        page_size=5
    )
    print(json.dumps(events, indent=2, default=str))
    print()
    
    # 3. Get events for specific applications
    print("3. Get Events for Specific Applications:")
    app_events = client.get_apm_events(
        application_ids=[1, 2],
        desc=True,
        page=1,
        page_size=10
    )
    print(json.dumps(app_events, indent=2, default=str))
    print()
    
    # 4. Get correlation analysis
    print("4. Get Correlation Analysis:")
    correlations = client.get_correlations()
    print(json.dumps(correlations, indent=2))
    print()

if __name__ == "__main__":
    main()
