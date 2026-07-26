import json
import os
from datetime import datetime

APPOINTMENTS_FILE = os.path.join(os.path.dirname(__file__), 'appointments.json')

def load_appointments():
    if not os.path.exists(APPOINTMENTS_FILE):
        return []
    with open(APPOINTMENTS_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_appointments(data):
    with open(APPOINTMENTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def add_appointment(user_id, name, date_str, time_str):
    appointments = load_appointments()
    appointment = {
        "id": len(appointments) + 1,
        "user_id": user_id,
        "name": name,
        "date": date_str,
        "time": time_str,
        "created_at": datetime.utcnow().isoformat() + 'Z'
    }
    appointments.append(appointment)
    save_appointments(appointments)
    return appointment

def get_user_appointments(user_id):
    return [a for a in load_appointments() if a["user_id"] == user_id]
