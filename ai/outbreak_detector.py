import joblib
import pandas as pd
from sqlalchemy import create_engine, text
from fhir.resources.observation import Observation
from core.config import DATABASE_URL, FACILITY_ID
from reporting.alerting import send_outbreak_alert
from ai.care_gap_analyzer import find_care_gaps

TIME_WINDOW_HOURS = 24
MODEL_PATH = "ai/outbreak_model.joblib"

# Load the trained Isolation Forest model once when the module is imported
try:
    model = joblib.load(MODEL_PATH)
except FileNotFoundError:
    print(f"ERROR: Model file not found at {MODEL_PATH}. Please run 'python ai/train_outbreak_model.py' first.")
    model = None

# Create a single, reusable engine
engine = create_engine(DATABASE_URL)

def check_for_outbreak(fhir_resource: Observation):
    """
    Checks for an infection outbreak using a pre-trained Isolation Forest model.
    This function is triggered every time a positive lab result is received.
    """
    if not model:
        print("Outbreak detection model not loaded. Skipping check.")
        return

    if fhir_resource.resource_type != "Observation" or fhir_resource.valueString.lower() != "positive":
        return

    try:
        infection_code = fhir_resource.code.coding[0].code
        infection_name = fhir_resource.code.coding[0].display
        patient_id = fhir_resource.subject.reference.split('/')[-1] if fhir_resource.subject and fhir_resource.subject.reference else "unknown"
    except (AttributeError, IndexError):
        return # Not a valid infection observation

    # Query the database for recent cases of this specific infection
    sql = text(f"""
        SELECT COUNT(*)
        FROM infection_events
        WHERE facility_id = :facility_id
          AND infection_code = :infection_code
          AND event_timestamp >= datetime('now', '-{TIME_WINDOW_HOURS} hours');
    """)

    try:
        with engine.connect() as connection:
            result = connection.execute(sql, {
                "facility_id": FACILITY_ID,
                "infection_code": infection_code
            }).scalar_one()
        
        current_case_count = result
        
        # --- DIAGNOSTIC PRINT ---
        print(f"--- Outbreak Detector ---")
        print(f"  Current case count for infection {infection_code} is: {current_case_count}")

        # Use the model to predict if this count is an anomaly
        # We create a DataFrame with the correct feature name to avoid a UserWarning.
        prediction_data = pd.DataFrame([[current_case_count]], columns=['infection_count'])
        prediction = model.predict(prediction_data)
        
        print(f"  Model prediction: {prediction[0]} (Anomaly is -1, Normal is 1)")
        print(f"-------------------------")

        # A prediction of -1 indicates an anomaly (an outbreak)
        if prediction == -1:
            send_outbreak_alert(
                facility_id=FACILITY_ID,
                infection_name=infection_name,
                count=current_case_count,
                time_window_hours=TIME_WINDOW_HOURS
            )
            # If there's an outbreak, check this specific patient for care gaps.
            find_care_gaps(patient_id=patient_id, diagnosis_name=infection_name)

    except Exception as e:
        print(f"Error during outbreak detection: {e}") 