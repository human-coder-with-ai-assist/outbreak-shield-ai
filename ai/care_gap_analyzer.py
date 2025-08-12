import json
from typing import List
from pydantic import BaseModel, Field
from openai import OpenAI
from core.config import OPENAI_API_KEY
from reporting.alerting import send_care_gap_alert

class CareGapResult(BaseModel):
    gaps_found: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)

CARE_GAP_PROMPT_TEMPLATE = """
You are an AI Infection Control Auditor for a senior care facility. Your task is to identify potential gaps in care based on a patient's recent medical data following a positive diagnosis.

Standard Care Protocol for Influenza:
1. Isolation: An order for "Droplet Precautions" must be present within 12 hours.
2. Medication: An order for an antiviral medication (e.g., Oseltamivir/Tamiflu) must be present within 24 hours.
3. Monitoring: A "Vital Signs Monitoring" plan must be active.

Patient's Confirmed Diagnosis:
{diagnosis}

Recent Clinical Data (Simulated):
{context}

Return ONLY a compact JSON with keys "gaps_found" (list of strings) and "recommendations" (list of strings). Do not include any extra commentary.
"""

def _get_simulated_patient_context(patient_id: str) -> str:
    if patient_id == "1234567":
        return (
            "- CarePlan: Active plan for 'Vital Signs Monitoring'.\n"
            "- MedicationRequest: None found in the last 48 hours.\n"
        )
    return (
        "- CarePlan: Active plan for 'Vital Signs Monitoring'.\n"
        "- CarePlan: Active plan for 'Droplet Precautions'.\n"
        "- MedicationRequest: Oseltamivir 75mg, twice daily.\n"
    )

def find_care_gaps(patient_id: str, diagnosis_name: str):
    if not OPENAI_API_KEY:
        print("OPENAI_API_KEY not set. Skipping care gap analysis.")
        return

    client = OpenAI(api_key=OPENAI_API_KEY)

    prompt = CARE_GAP_PROMPT_TEMPLATE.format(
        diagnosis=diagnosis_name,
        context=_get_simulated_patient_context(patient_id)
    )

    try:
        resp = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "system", "content": "You are a helpful clinical auditing assistant."},
                      {"role": "user", "content": prompt}],
            temperature=0,
        )
        content = resp.choices[0].message.content.strip()
        # Ensure JSON-only
        start = content.find("{")
        end = content.rfind("}")
        json_str = content[start:end+1] if start != -1 and end != -1 else "{}"
        data = json.loads(json_str)
        result = CareGapResult(**{
            "gaps_found": data.get("gaps_found", []),
            "recommendations": data.get("recommendations", []),
        })

        if result.gaps_found:
            send_care_gap_alert(
                patient_id=patient_id,
                diagnosis=diagnosis_name,
                gaps=result.gaps_found,
                recommendations=result.recommendations,
            )
    except Exception as e:
        print(f"Error during LLM care gap analysis: {e}") 