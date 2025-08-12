import hl7
from fhir.resources.patient import Patient
from fhir.resources.observation import Observation
from fhir.resources.humanname import HumanName
from fhir.resources.identifier import Identifier

def _safe_get(data_list, index, default=""):
    """Safely gets an element from a list, returning a default if the index is out of bounds."""
    try:
        return data_list[index]
    except IndexError:
        return default

def parse_hl7_message(hl7_string: str):
    """
    Parses an HL7 v2.x string using the 'hl7' library and converts it to a FHIR R4 resource.
    """
    try:
        hl7_string_fixed = hl7_string.replace('\n', '\r')
        h = hl7.parse(hl7_string_fixed)
    except Exception as e:
        print(f"Error parsing HL7 message with 'hl7' library: {e}")
        return None

    msg_type_field = _safe_get(h['MSH'][0], 9)
    msg_type = str(msg_type_field)

    if "ADT" in msg_type and "A01" in msg_type:
        return _parse_adt_a01(h)
    elif "ORU" in msg_type and "R01" in msg_type:
        return _parse_oru_r01(h)
    else:
        print(f"Unsupported message type: {msg_type}")
        return None

def _parse_adt_a01(h):
    """Parses an ADT message into a FHIR Patient resource."""
    try:
        pid = h['PID'][0]
        
        patient_id_field = _safe_get(pid, 3)
        patient_name_field = _safe_get(pid, 5)

        patient_id = str(_safe_get(patient_id_field, 0))
        family_name = str(_safe_get(patient_name_field, 0))
        given_name = str(_safe_get(patient_name_field, 1))

        patient_data = {
            "identifier": [{"system": "http://example.org/mrn", "value": patient_id}],
            "name": [{"family": family_name, "given": [given_name]}]
        }
        return Patient(**patient_data)
    except (KeyError, IndexError) as e:
        print(f"Error parsing ADT message. Required segment/field missing. Details: {e}")
        return None

def _parse_oru_r01(h):
    """Parses an ORU_R01 message into a FHIR Observation resource."""
    try:
        pid = h['PID'][0]
        obx = h['OBX'][0]

        patient_id_field = _safe_get(pid, 3)
        obs_id_field = _safe_get(obx, 3)
        obs_value_field = _safe_get(obx, 5)
        obs_status_field = _safe_get(obx, 11)

        patient_id = str(_safe_get(patient_id_field, 0))
        obs_code = str(_safe_get(_safe_get(obs_id_field, 0), 0))
        obs_display = str(_safe_get(_safe_get(obs_id_field, 0), 1))
        obs_value = str(_safe_get(obs_value_field, 0))
        hl7_status = str(_safe_get(obs_status_field, 0))

        status_map = {'F': 'final', 'C': 'corrected', 'P': 'preliminary', '': 'unknown'}
        fhir_status = status_map.get(hl7_status, 'unknown')
        
        observation_data = {
            "status": fhir_status,
            "code": {
                "coding": [{"system": "http://loinc.org", "code": obs_code, "display": obs_display}]
            },
            "subject": { "reference": f"Patient/{patient_id}" },
            "valueString": obs_value
        }
        return Observation(**observation_data)
    except (KeyError, IndexError) as e:
        print(f"Error parsing ORU message. Required segment/field missing. Details: {e}")
        return None 