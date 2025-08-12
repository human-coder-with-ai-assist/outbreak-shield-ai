import os

# Use a local SQLite database file. It will be created automatically.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///infection_analytics.db")

# --- FHIR Server Configuration ---
# The base endpoint for your FHIR server (e.g., HAPI FHIR, GCP FHIR Store)
FHIR_SERVER_URL = os.getenv("FHIR_SERVER_URL", "http://localhost:8080/fhir")

# --- Facility Configuration ---
# A unique identifier for the facility sending the data.
FACILITY_ID = "nursing_home_01"

# --- LLM Configuration ---
# You will need to set this environment variable for the care gap analysis to work.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") 