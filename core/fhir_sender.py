import requests
from fhir.resources.resource import Resource
from core.config import FHIR_SERVER_URL

def send_to_fhir_server(fhir_resource: Resource):
    """
    Sends a FHIR resource to the configured FHIR server.
    This uses a standard FHIR RESTful 'create' or 'update' interaction.
    """
    if not FHIR_SERVER_URL:
        print("FHIR_SERVER_URL is not configured. Skipping send.")
        return

    resource_type = fhir_resource.resource_type
    headers = {"Content-Type": "application/fhir+json"}
    
    # We will attempt a PUT (update) if the resource has an ID, otherwise a POST (create).
    try:
        if fhir_resource.id:
            url = f"{FHIR_SERVER_URL}/{resource_type}/{fhir_resource.id}"
            print(f"Attempting to PUT to {url}")
            response = requests.put(url, data=fhir_resource.json(), headers=headers, timeout=5)
        else:
            url = f"{FHIR_SERVER_URL}/{resource_type}"
            print(f"Attempting to POST to {url}")
            response = requests.post(url, data=fhir_resource.json(), headers=headers, timeout=5)
        
        # This will raise an exception for 4xx and 5xx status codes
        response.raise_for_status()
        
        print(f"Successfully sent {resource_type} to FHIR server. Status: {response.status_code}")

    except requests.exceptions.RequestException as e:
        # This will catch connection errors, timeouts, and bad HTTP responses.
        print(f"Error sending {resource_type} to FHIR server: {e}")
        # In a real system, you might add this to a retry queue. 