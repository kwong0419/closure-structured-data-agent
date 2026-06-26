import pandas as pd
from faker import Faker
import random
from datetime import datetime, timedelta
import os

fake = Faker()
Faker.seed(42)
random.seed(42)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
os.makedirs(DATA_DIR, exist_ok=True)

# ---------------------------------------------------------
# 1. Define Core Entities (Suspect & Associates)
# ---------------------------------------------------------
SUSPECT_NAME = "Elias Thorne"
SUSPECT_PHONE = "555-888-0000"

ASSOCIATES = [
    {"name": "Marcus Williams", "phone": "555-0142"},
    {"name": "Sarah Jenkins", "phone": "(555) 912-3456"},
    {"name": "Jimmy 'Two-Times' Rossi", "phone": "+1-555-444-2222"},
    {"name": "Auto Shop (Front)", "phone": "5550198888"}
]

# Random other people
OTHER_CONTACTS = [{"name": fake.name(), "phone": fake.phone_number()} for _ in range(50)]
ALL_CONTACTS = ASSOCIATES + OTHER_CONTACTS

# ---------------------------------------------------------
# 2. Contacts (contacts.xlsx)
# ---------------------------------------------------------
print("Generating contacts.xlsx...")
contacts_data = []
for c in ALL_CONTACTS:
    contacts_data.append({
        "name": c["name"],
        "phone_number": c["phone"],
        "email": fake.email() if random.random() > 0.3 else None,
        "notes": fake.sentence() if random.random() > 0.5 else None,
        "group_label": random.choice(["Friend", "Family", "Work", "Unknown", None])
    })
df_contacts = pd.DataFrame(contacts_data)
df_contacts.to_excel(os.path.join(DATA_DIR, 'contacts.xlsx'), index=False)

# ---------------------------------------------------------
# 3. Jail Bookings (jail_bookings.csv)
# ---------------------------------------------------------
print("Generating jail_bookings.csv...")
# Arrest dates mentioned in prompt: March 3rd, June 14th
arrest_dates = [
    datetime(2024, 3, 3),
    datetime(2024, 6, 14)
]

bookings_data = []
booking_id = 1000

# Suspect arrests
for adate in arrest_dates:
    bookings_data.append({
        "booking_id": booking_id,
        "name": SUSPECT_NAME,
        "booking_date": adate.strftime("%Y-%m-%d"),
        "release_date": (adate + timedelta(days=random.randint(1, 5))).strftime("%Y-%m-%d"),
        "charge": "Possession with intent to distribute",
        "facility": "County Jail",
        "bail_amount": 50000
    })
    booking_id += 1

# Random associate arrests
for _ in range(10):
    assoc = random.choice(ASSOCIATES)
    bdate = fake.date_time_between(start_date=datetime(2023, 1, 1), end_date=datetime(2024, 12, 31))
    bookings_data.append({
        "booking_id": booking_id,
        "name": assoc["name"],
        "booking_date": bdate.strftime("%m/%d/%Y"), # Messy date format
        "release_date": (bdate + timedelta(days=random.randint(1, 30))).strftime("%m/%d/%Y"),
        "charge": random.choice(["Assault", "Theft", "Loitering", "DUI"]),
        "facility": "City Lockup",
        "bail_amount": random.choice([500, 1000, 5000, 10000])
    })
    booking_id += 1

# Random other people
for _ in range(80):
    bdate = fake.date_time_between(start_date=datetime(2023, 1, 1), end_date=datetime(2024, 12, 31))
    bookings_data.append({
        "booking_id": booking_id,
        "name": fake.name(),
        "booking_date": bdate.strftime("%B %d, %Y"), # Messy date format
        "release_date": (bdate + timedelta(days=random.randint(1, 10))).strftime("%B %d, %Y"),
        "charge": fake.word(),
        "facility": "County Jail",
        "bail_amount": random.randint(100, 10000)
    })
    booking_id += 1

df_bookings = pd.DataFrame(bookings_data)
df_bookings.to_csv(os.path.join(DATA_DIR, 'jail_bookings.csv'), index=False)

# ---------------------------------------------------------
# 4. Call Detail Records (call_detail_records.xlsx)
# ---------------------------------------------------------
print("Generating call_detail_records.xlsx...")
outgoing_data = []
incoming_data = []

def generate_calls(num_calls, is_outgoing=True):
    data = []
    for _ in range(num_calls):
        # 10% chance to be an associate, otherwise random
        if random.random() < 0.10:
            target_phone = random.choice(ASSOCIATES)["phone"]
        else:
            target_phone = fake.phone_number()
            
        call_time = fake.date_time_between(start_date=datetime(2023, 1, 1), end_date=datetime(2024, 12, 31))
        
        # Inject the specific scenario: 12 calls to Marcus (555-0142) 48 hrs before March 3rd arrest
        # We will handle this manually after the loop to guarantee it exists
        
        row = {
            "timestamp": call_time.isoformat(),
            "from_number": SUSPECT_PHONE if is_outgoing else target_phone,
            "to_number": target_phone if is_outgoing else SUSPECT_PHONE,
            "duration_seconds": random.randint(5, 3600),
            "cell_tower_id": f"TWR-{random.randint(100, 999)}",
            "call_type": "Voice"
        }
        data.append(row)
    return data

outgoing_data = generate_calls(500, is_outgoing=True)
incoming_data = generate_calls(400, is_outgoing=False)

# INJECT SPECIFIC EVIDENCE for the March 3rd arrest
# The suspect called 555-0142 twelve times in the 48 hours before the March 3rd arrest.
arrest_1 = datetime(2024, 3, 3, 12, 0, 0)
for _ in range(12):
    call_time = arrest_1 - timedelta(hours=random.uniform(1, 47))
    outgoing_data.append({
        "timestamp": call_time.strftime("%Y/%m/%d %H:%M:%S"), # messy format
        "from_number": SUSPECT_PHONE,
        "to_number": "555-0142", # Marcus Williams
        "duration_seconds": random.randint(30, 600),
        "cell_tower_id": "TWR-404",
        "call_type": "Voice"
    })

# Shuffle
random.shuffle(outgoing_data)
random.shuffle(incoming_data)

df_outgoing = pd.DataFrame(outgoing_data)
df_incoming = pd.DataFrame(incoming_data)

with pd.ExcelWriter(os.path.join(DATA_DIR, 'call_detail_records.xlsx')) as writer:
    df_outgoing.to_excel(writer, sheet_name='Outgoing', index=False)
    df_incoming.to_excel(writer, sheet_name='Incoming', index=False)

# ---------------------------------------------------------
# 5. Financial Transactions (financial_transactions.csv)
# ---------------------------------------------------------
print("Generating financial_transactions.csv...")
fin_data = []

for _ in range(800):
    date = fake.date_time_between(start_date=datetime(2023, 1, 1), end_date=datetime(2024, 12, 31))
    
    # 5% chance of being a vehicle related transaction
    if random.random() < 0.05:
        desc = random.choice(["Payment to Honda Dealership", "Used Car Purchase", "Auto Repair and Tires", "Vehicle Registration Fee"])
        amount = round(random.uniform(200, 8000), 2)
        category = "Automotive"
    else:
        desc = fake.sentence(nb_words=4)
        amount = round(random.uniform(5, 3000), 2)
        category = random.choice(["Food", "Rent", "Entertainment", "Utilities", "Transfer"])

    # Force a few large transactions > $5000
    if random.random() < 0.02:
        amount = round(random.uniform(5500, 15000), 2)
        
    is_expense = random.choice([True, False])
    if is_expense:
        amount = -amount
        
    fin_data.append({
        "date": date.strftime("%Y-%m-%d"),
        "description": desc,
        "amount": amount,
        "balance": 0, # Will calculate running balance below
        "category": category,
        "account_id": "ACC-998877",
        "counterparty": fake.company() if is_expense else fake.name()
    })

df_fin = pd.DataFrame(fin_data)
df_fin = df_fin.sort_values(by="date")
df_fin["balance"] = df_fin["amount"].cumsum() + 10000 # Starting balance 10k
df_fin.to_csv(os.path.join(DATA_DIR, 'financial_transactions.csv'), index=False)

print("Data generation complete! Files saved to /data/")
