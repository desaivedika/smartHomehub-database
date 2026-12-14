"""
Run:  python generate_data.py
"""
import random
from datetime import datetime, timedelta

random.seed(631)  # CS 631 :)

def q(v):
    """Format a Python value as an SQL literal."""
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"

def insert(table, rows):
    """Return one INSERT statement per row."""
    return [f"INSERT INTO {table} VALUES ({', '.join(q(v) for v in r)});" for r in rows]

# ---------------- PLAN ----------------
plans = [(1, "Basic", 9.99), (2, "Premium", 19.99), (3, "SecurityPlus", 29.99)]

# ---------------- CUSTOMER ----------------
names = ["Ava Patel", "Liam Chen", "Sofia Garcia", "Noah Kim", "Mia Johnson", "Ethan Shah",
         "Olivia Brown", "Lucas Rossi", "Isha Mehta", "Daniel Lee", "Emma Wilson", "Ryan Desai"]
streets = ["12 Oak St", "45 Maple Ave", "8 River Rd", "230 Market St", "77 Elm St", "19 Park Pl",
           "5 Lake Dr", "310 Broad St", "64 Hill Rd", "101 Main St", "27 Cedar Ln", "88 Summit Ave"]
cities = ["Newark, NJ", "Jersey City, NJ", "Hoboken, NJ", "Montclair, NJ", "Edison, NJ", "Princeton, NJ"]
customers = []
for i, n in enumerate(names, start=1):
    email = n.lower().replace(" ", ".") + "@example.com"
    customers.append((i, n, f"{streets[i-1]}, {random.choice(cities)}", email))

# ---------------- HUB (every customer has at least one hub) ----------------
rooms = ["Living Room", "Hallway", "Kitchen", "Garage", "Basement", "Office"]
hubs = []
hid = 101
for cid, *_ in customers:
    for _ in range(random.choice([1, 1, 2])):
        d = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 520))
        hubs.append((hid, random.choice(rooms), d.strftime("%Y-%m-%d"), cid, random.choice([1, 1, 2, 2, 3])))
        hid += 1

# ---------------- DEVICE + subclasses ----------------
# (DevName, Category, subclass)
templates = [
    ("Smart Bulb", "Lighting", None), ("Light Strip", "Lighting", None),
    ("Front Door Camera", "Security", "camera"), ("Backyard Camera", "Security", "camera"),
    ("Front Door Lock", "Security", "lock"), ("Garage Lock", "Security", "lock"),
    ("Thermostat", "Climate", "thermo"),
    ("Smart Plug", "Energy", None), ("Energy Meter", "Energy", None),
    ("Motion Sensor", "Sensor", None), ("Door Sensor", "Sensor", None), ("Humidity Sensor", "Sensor", None),
]
devices, cameras, locks, thermos = [], [], [], []
hub_devices = {}            # HID -> list of (DID, DevName)
did = 1001
for h in hubs:
    chosen = [templates[0], templates[9]]                      # every hub: a bulb + a motion sensor
    chosen += random.sample(templates[1:9] + templates[10:], random.randint(3, 6))
    hub_devices[h[0]] = []
    for name, cat, sub in chosen:
        status = "Online" if random.random() < 0.85 else "Offline"
        devices.append((did, name, cat, status, h[0]))
        hub_devices[h[0]].append((did, name))
        if sub == "camera":
            cameras.append((did, random.choice(["1080p", "2K", "4K"]), random.choice([110, 130, 140, 160])))
        elif sub == "lock":
            locks.append((did, random.choice(["Deadbolt", "Keypad", "Smart Lever"]), random.randint(15, 100)))
        elif sub == "thermo":
            mn = random.choice([50, 55, 60]); thermos.append((did, mn, mn + random.choice([25, 30, 35])))
        did += 1

# ---------------- READING (weak: DID + ReadID) ----------------
START, END = datetime(2026, 7, 1), datetime(2026, 12, 7, 23, 0)   # never in the future
def rand_ts():
    return (START + timedelta(seconds=random.randint(0, int((END - START).total_seconds())))).strftime("%Y-%m-%d %H:%M:%S")

reading_kinds = {
    "Thermostat": [("Temperature", lambda: round(random.uniform(64, 80), 1)), ("Humidity", lambda: random.randint(30, 60))],
    "Humidity Sensor": [("Humidity", lambda: random.randint(25, 70))],
    "Motion Sensor": [("Motion", lambda: random.choice([0, 1]))],
    "Door Sensor": [("Door", lambda: random.choice([0, 1]))],
    "Energy Meter": [("Power", lambda: round(random.uniform(0.2, 3.5), 2))],
    "Smart Plug": [("Power", lambda: round(random.uniform(0.0, 1.8), 2))],
}
readings = []
for d_id, name, *_ in devices:
    if name in reading_kinds:
        rows = sorted(rand_ts() for _ in range(random.randint(6, 30)))
        for rid, ts in enumerate(rows, start=1):
            rtype, gen = random.choice(reading_kinds[name])
            readings.append((d_id, rid, rtype, gen(), ts))

# ---------------- EVENT (weak: DID + EID) ----------------
event_text = {
    "Smart Bulb": ["Light turned on", "Light turned off", "Brightness set to 60%"],
    "Light Strip": ["Light strip turned on", "Light strip turned off", "Color changed"],
    "Front Door Camera": ["Recording started", "Motion clip saved", "Camera went offline"],
    "Backyard Camera": ["Recording started", "Motion clip saved", "Night mode enabled"],
    "Front Door Lock": ["Front door locked", "Front door unlocked", "Low battery warning"],
    "Garage Lock": ["Garage locked", "Garage unlocked", "Low battery warning"],
    "Thermostat": ["Heating started", "Cooling started", "Temperature set to 72F"],
    "Smart Plug": ["Plug turned on", "Plug turned off"],
    "Energy Meter": ["High usage alert", "Daily usage report"],
    "Motion Sensor": ["Motion detected", "No motion for 30 min"],
    "Door Sensor": ["Door opened", "Door closed"],
    "Humidity Sensor": ["Humidity above 60%", "Humidity normal"],
}
events = []
for d_id, name, *_ in devices:
    n = random.randint(3, 15) if random.random() < 0.8 else random.randint(30, 60)   # a few very active devices
    for eid, ts in enumerate(sorted(rand_ts() for _ in range(n)), start=1):
        events.append((d_id, eid, ts, random.choice(event_text[name])))

# ---------------- RULE / ACTION / TRIGGER / EXECUTES / IS_ACTIVATED_BY ----------------
# rule template: (RName, [(trigger condition, informing device or None)], [(action type, target device)])
rule_templates = [
    ("Motion Lights",  [("Motion detected", "Motion Sensor")],       [("Turn on", "Smart Bulb")]),
    ("Night Lock",     [("Time is 22:00", None)],                    [("Lock", "Front Door Lock"), ("Turn off", "Smart Bulb")]),
    ("Away Mode",      [("All residents away", None)],               [("Turn off", "Smart Bulb"), ("Start recording", "Front Door Camera")]),
    ("Eco Climate",    [("Temperature above 78F", "Thermostat")],    [("Set temperature to 72F", "Thermostat")]),
    ("Door Alert",     [("Door opened", "Door Sensor"), ("Time is 22:00", None)], [("Start recording", "Backyard Camera")]),
    ("Energy Saver",   [("Power above 2 kWh", "Energy Meter")],      [("Turn off", "Smart Plug")]),
]
rules, actions, triggers, executes, activated = [], [], [], [], []
rid, aid, tid = 501, 701, 901
for h in hubs:
    devs = hub_devices[h[0]]
    def find(name):
        return next((d for d, n in devs if n == name), None)
    action_ids, trigger_ids = {}, {}            # reuse inside a hub -> real M:N sharing
    for rname, trig, acts in random.sample(rule_templates, random.randint(1, 5)):
        targets = [(a, find(dev)) for a, dev in acts]
        if any(d is None for _, d in targets):  # skip if the hub lacks a needed device
            continue
        rules.append((rid, rname, h[0]))
        for atype, d in targets:
            if (atype, d) not in action_ids:
                action_ids[(atype, d)] = aid; actions.append((aid, atype, d)); aid += 1
            executes.append((rid, action_ids[(atype, d)]))
        for cond, dev in trig:
            d = find(dev) if dev else None          # device may be missing -> NULL (INFORMS is optional)
            if (cond, d) not in trigger_ids:
                trigger_ids[(cond, d)] = tid; triggers.append((tid, cond, d)); tid += 1
            activated.append((rid, trigger_ids[(cond, d)]))
        rid += 1

# ---------------- write data.sql ----------------
sections = [
    ("PLAN", plans), ("CUSTOMER", customers), ("HUB", hubs), ("DEVICE", devices),
    ("S_CAMERA", cameras), ("S_LOCK", locks), ("THERMOSTAT", thermos),
    ("READING", readings), ("EVENT", events),
    ("RULE", rules), ("ACTION", actions), ("TRIGGER", triggers),
    ("EXECUTES", executes), ("IS_ACTIVATED_BY", activated),
]
lines = ["-- SmartHomeHub - Deliverable 3 - data.sql (generated by generate_data.py)",
         "-- Rows are inserted parent-first so all foreign keys are valid.",
         "PRAGMA foreign_keys = ON;", "BEGIN TRANSACTION;", ""]
for table, rows in sections:
    lines.append(f"-- {table}: {len(rows)} rows")
    lines += insert(table, rows)
    lines.append("")
lines.append("COMMIT;")
with open("data.sql", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

print("data.sql written:")
for table, rows in sections:
    print(f"  {table:<16} {len(rows):>4} rows")
