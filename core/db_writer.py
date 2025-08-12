from sqlalchemy import create_engine, text, inspect
from fhir.resources.observation import Observation
from core.config import DATABASE_URL, FACILITY_ID

# Create a single, reusable engine for the application
engine = create_engine(DATABASE_URL)

def setup_database():
    """
    Checks if the infection_events table exists and creates it if it doesn't.
    This is a simple way to initialize the database for the hackathon.
    """
    inspector = inspect(engine)
    if not inspector.has_table("infection_events"):
        print("Creating 'infection_events' table...")
        sql = text("""
            CREATE TABLE infection_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facility_id TEXT NOT NULL,
                patient_id TEXT NOT NULL,
                infection_code TEXT NOT NULL,
                infection_name TEXT,
                event_timestamp DATETIME DEFAULT (datetime('now', 'localtime'))
            );
        """)
        try:
            with engine.connect() as connection:
                connection.execute(sql)
                connection.commit()
            print("Table 'infection_events' created successfully.")
        except Exception as e:
            print(f"Error creating table: {e}")


def write_to_analytics_db(fhir_resource):
    """
    Writes key information from a FHIR resource to the analytics database.
    We'll focus on lab results (Observations) for now.
    """
    if fhir_resource.resource_type != "Observation":
        # We only care about infection-related observations for the analytics table
        return

    # Extract relevant data from the FHIR Observation
    try:
        infection_code = fhir_resource.code.coding[0].code
        infection_display = fhir_resource.code.coding[0].display
        result = fhir_resource.valueString
        # In a real system, we'd resolve the patient reference to get an ID
        patient_id = fhir_resource.subject.reference.split('/')[-1] if fhir_resource.subject and fhir_resource.subject.reference else "unknown"
    except (AttributeError, IndexError):
        # The Observation resource didn't have the structure we expected.
        print("Could not extract required fields from Observation resource.")
        return

    # We only want to log positive results for our outbreak detection
    if result.lower() != "positive":
        return

    # Use a raw SQL INSERT statement with parameters to prevent SQL injection
    sql = text("""
        INSERT INTO infection_events (facility_id, patient_id, infection_code, infection_name)
        VALUES (:facility_id, :patient_id, :infection_code, :infection_name)
    """)

    try:
        with engine.connect() as connection:
            connection.execute(sql, {
                "facility_id": FACILITY_ID,
                "patient_id": patient_id,
                "infection_code": infection_code,
                "infection_name": infection_display
            })
            connection.commit()
        print("Successfully wrote infection event to analytics DB.")
    except Exception as e:
        print(f"Error writing to analytics DB: {e}") 