from fastapi import FastAPI, Request, HTTPException, status, WebSocket, WebSocketDisconnect
from core.hl7_parser import parse_hl7_message
from core.fhir_sender import send_to_fhir_server
from core.db_writer import write_to_analytics_db, setup_database
from ai.outbreak_detector import check_for_outbreak
from core.websocket_manager import manager

app = FastAPI(
    title="Infection & Care Gap Sentinel",
    description="An AI-Powered system to detect infection outbreaks in senior facilities.",
    version="0.1.0"
)

@app.on_event("startup")
def on_startup():
    """
    This function runs when the application starts.
    We'll use it to set up our database table.
    """
    setup_database()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # We just keep the connection open to send data from the server.
            # We are not expecting to receive data from the client.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.post("/api/v1/hl7")
async def receive_hl7_message(request: Request):
    """
    Receives an HL7 v2.x message, parses it, and triggers the processing pipeline.
    Expects the raw HL7 message in the request body with Content-Type: text/plain.
    """
    content_type = request.headers.get("Content-Type")
    if content_type != "text/plain":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported Media Type. Please use Content-Type: text/plain."
        )

    hl7_data = await request.body()
    hl7_data_str = hl7_data.decode('utf-8')

    try:
        # Step 1: Parse the HL7 message into a structured format (or directly to FHIR)
        fhir_resource = parse_hl7_message(hl7_data_str)
        
        if not fhir_resource:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not parse the provided HL7 message or it's an unsupported message type."
            )

        # --- Step 2: Data Processing & Storage ---
        # Send the full resource to a transactional FHIR server
        send_to_fhir_server(fhir_resource)
        # Write a flattened record to our analytics DB
        write_to_analytics_db(fhir_resource)

        # --- Step 3: AI Detection Engine ---
        # This will query the DB and use the ML model to check for anomalies.
        check_for_outbreak(fhir_resource)

        return {
            "status": "success",
            "message": "HL7 message received and processed.",
            "fhir_resource_type": fhir_resource.resource_type
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while processing the message: {str(e)}"
        ) 