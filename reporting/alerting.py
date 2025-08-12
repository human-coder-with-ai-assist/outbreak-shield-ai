from core.websocket_manager import manager
import asyncio

def send_outbreak_alert(facility_id: str, infection_name: str, count: int, time_window_hours: int):
    """
    Sends a formatted alert and broadcasts it to the WebSocket manager.
    """
    message = f"!!! OUTBREAK ALERT: {count} cases of {infection_name} at {facility_id} in the last {time_window_hours} hours."
    print(message)

    # Create a structured payload for the dashboard
    payload = {
        "type": "outbreak_alert",
        "data": {
            "facility_id": facility_id,
            "infection_name": infection_name,
            "count": count,
            "time_window_hours": time_window_hours
        }
    }
    # Broadcast to all connected dashboard clients
    # We use asyncio.create_task to send it without blocking the main thread.
    asyncio.create_task(manager.broadcast(payload))


def send_care_gap_alert(patient_id: str, diagnosis: str, gaps: list, recommendations: list):
    """
    Sends a formatted alert about a care gap and broadcasts it.
    """
    message = f"!!! CARE GAP IDENTIFIED for Patient {patient_id} ({diagnosis}). Gaps: {', '.join(gaps)}"
    print(message)
    
    payload = {
        "type": "care_gap_alert",
        "data": {
            "patient_id": patient_id,
            "diagnosis": diagnosis,
            "gaps": gaps,
            "recommendations": recommendations
        }
    }
    asyncio.create_task(manager.broadcast(payload)) 