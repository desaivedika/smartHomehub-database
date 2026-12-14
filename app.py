
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "smarthomehub.db")
CATEGORIES = ["Lighting", "Security", "Climate", "Energy", "Sensor"]


# ============================ database helpers ============================
def connect():
    if not os.path.exists(DB):
        build_database()
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")      # SQLite enforces FKs only when this is ON
    return con


def build_database():
    """(Re)create the database from schema.sql and data.sql."""
    if os.path.exists(DB):
        os.remove(DB)
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    for script in ("schema.sql", "data.sql"):
        with open(os.path.join(HERE, script), encoding="utf-8") as f:
            con.executescript(f.read())
    con.close()


def query(sql, params=()):
    con = connect()
    try:
        cur = con.execute(sql, params)
        headers = [d[0] for d in cur.description] if cur.description else []
        return headers, cur.fetchall()
    finally:
        con.close()


def execute(sql, params=()):
    """Run INSERT/UPDATE/DELETE. Returns (ok, lastrowid). Prints friendly errors."""
    con = connect()
    try:
        cur = con.execute(sql, params)
        con.commit()
        return True, cur.lastrowid
    except sqlite3.IntegrityError as e:
        print(f"  ✗ Not allowed by the database constraints: {e}")
        return False, None
    finally:
        con.close()                               # always release the database


def show(headers, rows, empty="  (no rows)"):
    """Print rows as a simple aligned table."""
    if not rows:
        print(empty)
        return
    cols = list(zip(*([headers] + [[("" if v is None else str(v)) for v in r] for r in rows])))
    widths = [min(max(len(x) for x in c), 40) for c in cols]
    line = "  " + " | ".join(h.ljust(w) for h, w in zip(headers, widths))
    print(line)
    print("  " + "-+-".join("-" * w for w in widths))
    for r in rows:
        vals = ["" if v is None else str(v) for v in r]
        print("  " + " | ".join(v[:40].ljust(w) for v, w in zip(vals, widths)))
    print(f"  ({len(rows)} row{'s' if len(rows) != 1 else ''})")


def run_and_show(sql, params=()):
    h, r = query(sql, params)
    show(h, r)
    return h, r


# ============================== input helpers ==============================
def ask(prompt, default=None, required=True):
    """Ask for text. Empty input keeps the default (used for updates)."""
    while True:
        tip = f" [{default}]" if default is not None else ""
        v = input(f"  {prompt}{tip}: ").strip()
        if v == "" and default is not None:
            return default
        if v or not required:
            return v or None
        print("  Please enter a value.")


def ask_int(prompt, default=None, required=True):
    while True:
        v = ask(prompt, default, required)
        if v is None:
            return None
        try:
            return int(v)
        except ValueError:
            print("  Please enter a whole number.")


def ask_float(prompt, default=None):
    while True:
        v = ask(prompt, default)
        try:
            return float(v)
        except ValueError:
            print("  Please enter a number.")


def choose(prompt, options, default=None):
    for i, o in enumerate(options, 1):
        print(f"    {i}. {o}")
    d = str(options.index(default) + 1) if default in options else None
    while True:
        n = ask_int(prompt, d)
        if 1 <= n <= len(options):
            return options[n - 1]
        print("  Choose a number from the list.")


def exists(table, col, value):
    return bool(query(f"SELECT 1 FROM {table} WHERE {col} = ?", (value,))[1])


def confirm(prompt):
    return input(f"  {prompt} (y/n): ").strip().lower() == "y"


def menu(title, options):
    print("\n" + "=" * 60 + f"\n  {title}\n" + "=" * 60)
    for key, text in options:
        print(f"  {key}. {text}")
    return input("  Select an option: ").strip()


def pause():
    input("\n  Press Enter to continue...")


# ======================= 1. DEVICE & EVENT MANAGEMENT ======================
DEVICE_LIST = """
SELECT D.DID, D.DevName, D.Category, D.Status, D.HID, H.Location, C.Name AS Customer,
       CASE WHEN SC.DID IS NOT NULL THEN 'Camera'
            WHEN SL.DID IS NOT NULL THEN 'Lock'
            WHEN T.DID  IS NOT NULL THEN 'Thermostat' ELSE '-' END AS Subtype
FROM DEVICE D
JOIN HUB H ON H.HID = D.HID
JOIN CUSTOMER C ON C.CID = H.CID
LEFT JOIN S_CAMERA SC ON SC.DID = D.DID
LEFT JOIN S_LOCK SL   ON SL.DID = D.DID
LEFT JOIN THERMOSTAT T ON T.DID = D.DID
"""


def device_details(did):
    h, r = query(DEVICE_LIST + " WHERE D.DID = ?", (did,))
    if not r:
        print("  No device with that ID.")
        return False
    show(h, r)
    for table, label in (("S_CAMERA", "Camera details"), ("S_LOCK", "Lock details"), ("THERMOSTAT", "Thermostat details")):
        hh, rr = query(f"SELECT * FROM {table} WHERE DID = ?", (did,))
        if rr:
            print(f"\n  {label}:")
            show(hh, rr)
    n_e = query("SELECT COUNT(*) FROM EVENT WHERE DID = ?", (did,))[1][0][0]
    n_r = query("SELECT COUNT(*) FROM READING WHERE DID = ?", (did,))[1][0][0]
    print(f"\n  Events: {n_e}   Readings: {n_r}")
    return True


def add_device():
    print("\n  -- Add a device --")
    run_and_show("SELECT H.HID, H.Location, C.Name AS Customer FROM HUB H JOIN CUSTOMER C ON C.CID = H.CID ORDER BY H.HID")
    hid = ask_int("Hub ID (HID)")
    if not exists("HUB", "HID", hid):
        print("  ✗ That hub does not exist (foreign key HID → HUB).")
        return
    name = ask("Device name")
    cat = choose("Category", CATEGORIES)
    status = choose("Status", ["Online", "Offline"])
    sub = choose("Subtype (disjoint: at most one)", ["None", "Camera", "Lock", "Thermostat"])
    ok, did = execute("INSERT INTO DEVICE (DevName, Category, Status, HID) VALUES (?, ?, ?, ?)",
                      (name, cat, status, hid))
    if not ok:
        return
    if sub == "Camera":
        ok, _ = execute("INSERT INTO S_CAMERA VALUES (?, ?, ?)", (did, ask("Resolution (e.g. 1080p)"), ask_int("View field (degrees)")))
    elif sub == "Lock":
        ok, _ = execute("INSERT INTO S_LOCK VALUES (?, ?, ?)", (did, ask("Lock type"), ask_int("Battery level (0-100)")))
    elif sub == "Thermostat":
        ok, _ = execute("INSERT INTO THERMOSTAT VALUES (?, ?, ?)", (did, ask_float("Min temp"), ask_float("Max temp")))
    if not ok:                                    # subtype rejected by a CHECK -> undo the device
        execute("DELETE FROM DEVICE WHERE DID = ?", (did,))
        print("  Device not added.")
        return
    print(f"  ✓ Device {did} added.")


def update_device():
    did = ask_int("Device ID (DID) to update")
    if not device_details(did):
        return
    _, r = query("SELECT DevName, Category, Status, HID FROM DEVICE WHERE DID = ?", (did,))
    name, cat, status, hid = r[0]
    print("  Press Enter to keep the current value.")
    name = ask("Device name", name)
    cat = choose("Category", CATEGORIES, cat)
    status = choose("Status", ["Online", "Offline"], status)
    hid = ask_int("Hub ID", hid)
    ok, _ = execute("UPDATE DEVICE SET DevName = ?, Category = ?, Status = ?, HID = ? WHERE DID = ?",
                    (name, cat, status, hid, did))
    if not ok:
        return
    for table, cols in (("S_CAMERA", ("Resolution", "ViewField")), ("S_LOCK", ("LockType", "BatteryLevel")),
                        ("THERMOSTAT", ("MinTemp", "MaxTemp"))):
        _, rr = query(f"SELECT {cols[0]}, {cols[1]} FROM {table} WHERE DID = ?", (did,))
        if rr and confirm(f"Update {table} details too?"):
            a = ask(cols[0], rr[0][0])
            b = ask(cols[1], rr[0][1])
            execute(f"UPDATE {table} SET {cols[0]} = ?, {cols[1]} = ? WHERE DID = ?", (a, b, did))
    print("  ✓ Device updated.")


def remove_device():
    did = ask_int("Device ID (DID) to remove")
    if not device_details(did):
        return
    if not confirm("Delete this device? Its readings, events and actions are deleted too (ON DELETE CASCADE)"):
        return
    ok, _ = execute("DELETE FROM DEVICE WHERE DID = ?", (did,))
    if ok:
        print("  ✓ Device removed.")
        h, r = query("""SELECT R.RID, R.RName FROM RULE R
                        WHERE NOT EXISTS (SELECT 1 FROM EXECUTES X WHERE X.RID = R.RID)""")
        if r:
            print("  ! These rules now have no action (every rule needs at least one) - add one in Rule Management:")
            show(h, r)


def device_menu():
    while True:
        c = menu("DEVICE & EVENT MANAGEMENT", [
            ("1", "List all devices"), ("2", "Query a device by ID"), ("3", "Add a device"),
            ("4", "Update a device"), ("5", "Remove a device"),
            ("6", "Show status of devices (online/offline, category, hub)"),
            ("7", "Show events generated by a device"), ("0", "Back")])
        if c == "1":
            run_and_show(DEVICE_LIST + " ORDER BY D.DID")
        elif c == "2":
            device_details(ask_int("Device ID (DID)"))
        elif c == "3":
            add_device()
        elif c == "4":
            update_device()
        elif c == "5":
            remove_device()
        elif c == "6":
            f = choose("Show", ["All devices", "Online only", "Offline only", "Devices of one hub"])
            sql = "SELECT D.DID, D.DevName, D.Status, D.Category, D.HID, H.Location FROM DEVICE D JOIN HUB H ON H.HID = D.HID"
            if f == "Online only":
                run_and_show(sql + " WHERE D.Status = 'Online' ORDER BY D.DID")
            elif f == "Offline only":
                run_and_show(sql + " WHERE D.Status = 'Offline' ORDER BY D.DID")
            elif f == "Devices of one hub":
                run_and_show(sql + " WHERE D.HID = ? ORDER BY D.DID", (ask_int("Hub ID"),))
            else:
                run_and_show(sql + " ORDER BY D.DID")
            print("\n  Summary by status:")
            run_and_show("SELECT Status, COUNT(*) AS Devices FROM DEVICE GROUP BY Status")
        elif c == "7":
            did = ask_int("Device ID (DID)")
            run_and_show("""SELECT E.EID, E.TimeStamp, E.Description, D.DevName
                            FROM EVENT E JOIN DEVICE D ON D.DID = E.DID
                            WHERE E.DID = ? ORDER BY E.TimeStamp""", (did,))
        elif c == "0":
            return
        else:
            continue
        pause()


# ===================== 2. RULE & AUTOMATION MANAGEMENT =====================
RULE_LIST = """
SELECT R.RID, R.RName, R.HID, C.CID, C.Name AS Customer,
       (SELECT COUNT(*) FROM IS_ACTIVATED_BY A WHERE A.RID = R.RID) AS Triggers,
       (SELECT COUNT(*) FROM EXECUTES X WHERE X.RID = R.RID)        AS Actions
FROM RULE R JOIN HUB H ON H.HID = R.HID JOIN CUSTOMER C ON C.CID = H.CID
"""


def rule_details(rid):
    h, r = query(RULE_LIST + " WHERE R.RID = ?", (rid,))
    if not r:
        print("  No rule with that ID.")
        return False
    show(h, r)
    print("\n  Triggers (IS_ACTIVATED_BY):")
    run_and_show("""SELECT T.TID, T.Condition, T.DID AS InformingDevice, D.DevName
                    FROM IS_ACTIVATED_BY A JOIN TRIGGER T ON T.TID = A.TID
                    LEFT JOIN DEVICE D ON D.DID = T.DID WHERE A.RID = ?""", (rid,))
    print("\n  Actions (EXECUTES):")
    run_and_show("""SELECT AC.AID, AC.ActionType, AC.DID AS TargetDevice, D.DevName
                    FROM EXECUTES X JOIN ACTION AC ON AC.AID = X.AID
                    JOIN DEVICE D ON D.DID = AC.DID WHERE X.RID = ?""", (rid,))
    return True


def rule_hub(rid):
    return query("SELECT HID FROM RULE WHERE RID = ?", (rid,))[1][0][0]


def add_trigger_to_rule(rid):
    hid = rule_hub(rid)
    if confirm("Link an EXISTING trigger (shared between rules = M:N)?"):
        run_and_show("""SELECT DISTINCT T.TID, T.Condition, T.DID FROM TRIGGER T
                        JOIN IS_ACTIVATED_BY A ON A.TID = T.TID JOIN RULE R ON R.RID = A.RID
                        WHERE R.HID = ?""", (hid,))
        tid = ask_int("Trigger ID (TID)")
        if not exists("TRIGGER", "TID", tid):
            print("  ✗ No such trigger.")
            return False
    else:
        cond = ask("Condition (e.g. 'Motion detected')")
        run_and_show("SELECT DID, DevName FROM DEVICE WHERE HID = ? ORDER BY DID", (hid,))
        did = ask_int("Informing device ID (Enter for none - INFORMS is optional)", required=False)
        if did is not None and not query("SELECT 1 FROM DEVICE WHERE DID = ? AND HID = ?", (did, hid))[1]:
            print("  ✗ The device must belong to the rule's hub.")
            return False
        ok, tid = execute("INSERT INTO TRIGGER (Condition, DID) VALUES (?, ?)", (cond, did))
        if not ok:
            return False
    ok, _ = execute("INSERT INTO IS_ACTIVATED_BY VALUES (?, ?)", (rid, tid))
    if ok:
        print(f"  ✓ Trigger {tid} linked to rule {rid}.")
    return ok


def add_action_to_rule(rid):
    hid = rule_hub(rid)
    if confirm("Link an EXISTING action (shared between rules = M:N)?"):
        run_and_show("""SELECT AC.AID, AC.ActionType, AC.DID FROM ACTION AC
                        JOIN DEVICE D ON D.DID = AC.DID WHERE D.HID = ?""", (hid,))
        aid = ask_int("Action ID (AID)")
        if not exists("ACTION", "AID", aid):
            print("  ✗ No such action.")
            return False
    else:
        atype = ask("Action type (e.g. 'Turn on')")
        run_and_show("SELECT DID, DevName FROM DEVICE WHERE HID = ? ORDER BY DID", (hid,))
        did = ask_int("Target device ID (required - TARGETS is total)")
        if not query("SELECT 1 FROM DEVICE WHERE DID = ? AND HID = ?", (did, hid))[1]:
            print("  ✗ The target device must belong to the rule's hub.")
            return False
        ok, aid = execute("INSERT INTO ACTION (ActionType, DID) VALUES (?, ?)", (atype, did))
        if not ok:
            return False
    ok, _ = execute("INSERT INTO EXECUTES VALUES (?, ?)", (rid, aid))
    if ok:
        print(f"  ✓ Action {aid} linked to rule {rid}.")
    return ok


def add_rule():
    print("\n  -- Add an automation rule --")
    run_and_show("SELECT H.HID, H.Location, C.Name AS Customer FROM HUB H JOIN CUSTOMER C ON C.CID = H.CID ORDER BY H.HID")
    hid = ask_int("Hub ID (HID) that administers the rule")
    if not exists("HUB", "HID", hid):
        print("  ✗ That hub does not exist.")
        return
    ok, rid = execute("INSERT INTO RULE (RName, HID) VALUES (?, ?)", (ask("Rule name"), hid))
    if not ok:
        return
    print("  Every rule needs at least one trigger and one action.")
    print("\n  -- Trigger --")
    t_ok = add_trigger_to_rule(rid)
    print("\n  -- Action --")
    a_ok = add_action_to_rule(rid) if t_ok else False
    if not (t_ok and a_ok):
        execute("DELETE FROM RULE WHERE RID = ?", (rid,))
        print("  Rule not saved (it needs a trigger and an action).")
        return
    print(f"  ✓ Rule {rid} added.")


def manage_triggers_actions():
    rid = ask_int("Rule ID (RID)")
    if not rule_details(rid):
        return
    while True:
        c = menu(f"TRIGGERS & ACTIONS OF RULE {rid}", [
            ("1", "Add / link a trigger"), ("2", "Remove a trigger from the rule"),
            ("3", "Add / link an action"), ("4", "Remove an action from the rule"),
            ("5", "Show rule details"), ("0", "Back")])
        if c == "1":
            add_trigger_to_rule(rid)
        elif c in ("2", "4"):
            table, col, label = ("IS_ACTIVATED_BY", "TID", "trigger") if c == "2" else ("EXECUTES", "AID", "action")
            n = query(f"SELECT COUNT(*) FROM {table} WHERE RID = ?", (rid,))[1][0][0]
            if n <= 1:
                print(f"  ✗ A rule must keep at least one {label}. Add another first.")
            else:
                key = ask_int(f"{col} to remove")
                execute(f"DELETE FROM {table} WHERE RID = ? AND {col} = ?", (rid, key))
                # an action/trigger used by no rule any more is deleted (each belongs to >= 1 rule)
                base = "TRIGGER" if c == "2" else "ACTION"
                execute(f"DELETE FROM {base} WHERE {col} = ? AND NOT EXISTS (SELECT 1 FROM {table} WHERE {col} = ?)", (key, key))
                print(f"  ✓ {label.capitalize()} removed from rule.")
        elif c == "3":
            add_action_to_rule(rid)
        elif c == "5":
            rule_details(rid)
        elif c == "0":
            return
        else:
            continue
        pause()


def rule_menu():
    while True:
        c = menu("RULE & AUTOMATION MANAGEMENT", [
            ("1", "List all automation rules"), ("2", "Query a rule (with triggers and actions)"),
            ("3", "Add a rule"), ("4", "Update a rule"), ("5", "Remove a rule"),
            ("6", "Manage triggers and actions of a rule"),
            ("7", "Show rules associated with a customer"), ("0", "Back")])
        if c == "1":
            run_and_show(RULE_LIST + " ORDER BY R.RID")
        elif c == "2":
            rule_details(ask_int("Rule ID (RID)"))
        elif c == "3":
            add_rule()
        elif c == "4":
            rid = ask_int("Rule ID (RID) to update")
            if rule_details(rid):
                _, r = query("SELECT RName, HID FROM RULE WHERE RID = ?", (rid,))
                name = ask("Rule name", r[0][0])
                if execute("UPDATE RULE SET RName = ? WHERE RID = ?", (name, rid))[0]:
                    print("  ✓ Rule updated.")
        elif c == "5":
            rid = ask_int("Rule ID (RID) to remove")
            if rule_details(rid) and confirm("Delete this rule?"):
                execute("DELETE FROM RULE WHERE RID = ?", (rid,))
                # remove actions/triggers that no longer belong to any rule
                execute("DELETE FROM ACTION WHERE AID NOT IN (SELECT AID FROM EXECUTES)")
                execute("DELETE FROM TRIGGER WHERE TID NOT IN (SELECT TID FROM IS_ACTIVATED_BY)")
                print("  ✓ Rule removed.")
        elif c == "6":
            manage_triggers_actions()
            continue
        elif c == "7":
            run_and_show("SELECT CID, Name FROM CUSTOMER ORDER BY CID")
            cid = ask_int("Customer ID (CID)")
            run_and_show(RULE_LIST + " WHERE C.CID = ? ORDER BY R.RID", (cid,))
        elif c == "0":
            return
        else:
            continue
        pause()


# =================== 3. CUSTOMER & SUBSCRIPTION MANAGEMENT ==================
CUSTOMER_STATUS = """
SELECT C.CID, C.Name,
       COUNT(DISTINCT H.HID)                                   AS Hubs,
       COUNT(D.DID)                                            AS Devices,
       SUM(CASE WHEN D.Status = 'Online'  THEN 1 ELSE 0 END)   AS Online,
       SUM(CASE WHEN D.Status = 'Offline' THEN 1 ELSE 0 END)   AS Offline,
       (SELECT ROUND(SUM(P.Cost), 2) FROM HUB H2 JOIN PLAN P ON P.PID = H2.PID
        WHERE H2.CID = C.CID)                                  AS MonthlyCost
FROM CUSTOMER C
LEFT JOIN HUB H    ON H.CID = C.CID
LEFT JOIN DEVICE D ON D.HID = H.HID
"""


def show_plans():
    run_and_show("SELECT PID, PName, Cost FROM PLAN ORDER BY PID")


def add_hub(cid):
    show_plans()
    pid = ask_int("Plan ID (PID) to subscribe to")
    if not exists("PLAN", "PID", pid):
        print("  ✗ No such plan.")
        return False
    ok, hid = execute("INSERT INTO HUB (Location, Date, CID, PID) VALUES (?, ?, ?, ?)",
                      (ask("Hub location (room)"), ask("Installation date (YYYY-MM-DD)"), cid, pid))
    if ok:
        print(f"  ✓ Hub {hid} added and subscribed to plan {pid}.")
    return ok


def add_customer():
    print("\n  -- Add a customer --")
    ok, cid = execute("INSERT INTO CUSTOMER (Name, Address, Email) VALUES (?, ?, ?)",
                      (ask("Name"), ask("Address"), ask("Email (must be unique)")))
    if not ok:
        return
    print("  Every customer has at least one hub (HAS is (1,N)). Add the first hub:")
    if not add_hub(cid):
        execute("DELETE FROM CUSTOMER WHERE CID = ?", (cid,))
        print("  Customer not saved (needs a hub).")
        return
    print(f"  ✓ Customer {cid} added.")


def customer_details(cid):
    h, r = query("SELECT * FROM CUSTOMER WHERE CID = ?", (cid,))
    if not r:
        print("  No customer with that ID.")
        return False
    show(h, r)
    print("\n  Hubs and subscriptions:")
    run_and_show("""SELECT H.HID, H.Location, H.Date, P.PID, P.PName, P.Cost
                    FROM HUB H JOIN PLAN P ON P.PID = H.PID WHERE H.CID = ? ORDER BY H.HID""", (cid,))
    return True


def subscription_menu():
    cid = ask_int("Customer ID (CID)")
    if not customer_details(cid):
        return
    while True:
        c = menu(f"SUBSCRIPTIONS OF CUSTOMER {cid}", [
            ("1", "Show hubs and their plans"), ("2", "Change a hub's plan"),
            ("3", "Add a new hub with a plan"), ("4", "Remove a hub"),
            ("5", "List all service plans"), ("0", "Back")])
        if c == "1":
            customer_details(cid)
        elif c == "2":
            hid = ask_int("Hub ID (HID)")
            if not query("SELECT 1 FROM HUB WHERE HID = ? AND CID = ?", (hid, cid))[1]:
                print("  ✗ That hub does not belong to this customer.")
            else:
                show_plans()
                if execute("UPDATE HUB SET PID = ? WHERE HID = ?", (ask_int("New plan ID (PID)"), hid))[0]:
                    print("  ✓ Subscription changed.")
        elif c == "3":
            add_hub(cid)
        elif c == "4":
            n = query("SELECT COUNT(*) FROM HUB WHERE CID = ?", (cid,))[1][0][0]
            hid = ask_int("Hub ID (HID) to remove")
            if n <= 1:
                print("  ✗ A customer must keep at least one hub.")
            elif confirm("Delete this hub with its devices and rules (cascade)?"):
                execute("DELETE FROM HUB WHERE HID = ? AND CID = ?", (hid, cid))
                print("  ✓ Hub removed.")
        elif c == "5":
            show_plans()
        elif c == "0":
            return
        else:
            continue
        pause()


def customer_menu():
    while True:
        c = menu("CUSTOMER & SUBSCRIPTION MANAGEMENT", [
            ("1", "List all customers"), ("2", "Query a customer"), ("3", "Add a customer"),
            ("4", "Update a customer"), ("5", "Remove a customer"), ("6", "Show customer status"),
            ("7", "Manage subscriptions to service plans"), ("0", "Back")])
        if c == "1":
            run_and_show("SELECT * FROM CUSTOMER ORDER BY CID")
        elif c == "2":
            customer_details(ask_int("Customer ID (CID)"))
        elif c == "3":
            add_customer()
        elif c == "4":
            cid = ask_int("Customer ID (CID) to update")
            if customer_details(cid):
                _, r = query("SELECT Name, Address, Email FROM CUSTOMER WHERE CID = ?", (cid,))
                print("  Press Enter to keep the current value.")
                if execute("UPDATE CUSTOMER SET Name = ?, Address = ?, Email = ? WHERE CID = ?",
                           (ask("Name", r[0][0]), ask("Address", r[0][1]), ask("Email", r[0][2]), cid))[0]:
                    print("  ✓ Customer updated.")
        elif c == "5":
            cid = ask_int("Customer ID (CID) to remove")
            if customer_details(cid) and confirm("Delete this customer and ALL their hubs, devices and rules (cascade)?"):
                execute("DELETE FROM CUSTOMER WHERE CID = ?", (cid,))
                execute("DELETE FROM ACTION WHERE AID NOT IN (SELECT AID FROM EXECUTES)")
                execute("DELETE FROM TRIGGER WHERE TID NOT IN (SELECT TID FROM IS_ACTIVATED_BY)")
                print("  ✓ Customer removed.")
        elif c == "6":
            cid = ask_int("Customer ID (Enter for all customers)", required=False)
            if cid is None:
                run_and_show(CUSTOMER_STATUS + " GROUP BY C.CID ORDER BY C.CID")
            else:
                run_and_show(CUSTOMER_STATUS + " WHERE C.CID = ? GROUP BY C.CID", (cid,))
        elif c == "7":
            subscription_menu()
            continue
        elif c == "0":
            return
        else:
            continue
        pause()


# =============================== 4. REPORTING ==============================
R1 = """SELECT D.Category, strftime('%Y-%m', E.TimeStamp) AS Month, COUNT(*) AS TotalEvents
FROM EVENT E JOIN DEVICE D ON D.DID = E.DID
GROUP BY D.Category, Month ORDER BY Month, D.Category"""
R2_AVG = """SELECT ROUND(AVG(NumReadings), 2) AS AvgReadingsPerDevice
FROM (SELECT D.DID, COUNT(R.ReadID) AS NumReadings
      FROM DEVICE D LEFT JOIN READING R ON R.DID = D.DID GROUP BY D.DID)"""
R2_CAT = """SELECT Category, COUNT(*) AS Devices, SUM(NumReadings) AS Readings,
       ROUND(AVG(NumReadings), 2) AS AvgReadingsPerDevice
FROM (SELECT D.DID, D.Category, COUNT(R.ReadID) AS NumReadings
      FROM DEVICE D LEFT JOIN READING R ON R.DID = D.DID GROUP BY D.DID)
GROUP BY Category ORDER BY AvgReadingsPerDevice DESC"""
R3 = """SELECT D.DID, D.DevName, D.Category, D.HID, COUNT(*) AS TotalEvents
FROM EVENT E JOIN DEVICE D ON D.DID = E.DID
GROUP BY D.DID ORDER BY TotalEvents DESC LIMIT 10"""
R4 = """SELECT C.CID, C.Name, COUNT(H.HID) AS Hubs, ROUND(SUM(P.Cost), 2) AS MonthlyCost
FROM CUSTOMER C JOIN HUB H ON H.CID = C.CID JOIN PLAN P ON P.PID = H.PID
GROUP BY C.CID ORDER BY MonthlyCost DESC"""
R4_AVG = """SELECT ROUND(AVG(MonthlyCost), 2) AS AvgMonthlyCostPerCustomer
FROM (SELECT H.CID, SUM(P.Cost) AS MonthlyCost FROM HUB H JOIN PLAN P ON P.PID = H.PID GROUP BY H.CID)"""
R5 = """SELECT C.CID, C.Name, COUNT(R.RID) AS NumRules
FROM CUSTOMER C LEFT JOIN HUB H ON H.CID = C.CID LEFT JOIN RULE R ON R.HID = H.HID
GROUP BY C.CID ORDER BY NumRules DESC, C.CID"""


def chart(kind, title, rows):
    """EXTRA: draw a bar chart of a report (saved to charts/ and shown on screen)."""
    try:
        import matplotlib
        if os.environ.get("SHH_NO_SHOW"):
            matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  Charts need matplotlib:  pip install matplotlib")
        return
    fig, ax = plt.subplots(figsize=(10, 5.5))
    if kind == "r1":                                   # grouped bars: category x month
        months = sorted({r[1] for r in rows})
        cats = sorted({r[0] for r in rows})
        data = {(r[0], r[1]): r[2] for r in rows}
        w = 0.8 / len(cats)
        for i, cat in enumerate(cats):
            xs = [m + (i - (len(cats) - 1) / 2) * w for m in range(len(months))]
            ax.bar(xs, [data.get((cat, mo), 0) for mo in months], w, label=cat)
        ax.set_xticks(range(len(months)), months)
        ax.set_ylabel("Events")
        ax.legend()
    else:
        labels, values = [str(r[0]) for r in rows], [r[-1] for r in rows]
        bars = ax.bar(labels, values, color="#4C72B0")
        ax.bar_label(bars, padding=2, fontsize=8)
        ax.set_ylabel({"r2": "Avg readings / device", "r3": "Events", "r4": "Monthly cost ($)", "r5": "Rules"}[kind])
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    ax.set_title(title)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    os.makedirs(os.path.join(HERE, "charts"), exist_ok=True)
    path = os.path.join(HERE, "charts", f"{kind}.png")
    fig.savefig(path, dpi=120)
    print(f"  Chart saved to {path}")
    if not os.environ.get("SHH_NO_SHOW"):
        plt.show()
    plt.close(fig)


def report_menu():
    while True:
        c = menu("REPORTING", [
            ("1", "Total number of events per device category per month"),
            ("2", "Average number of readings per device"),
            ("3", "Top 10 devices generating the most events"),
            ("4", "Customers with the highest monthly cost"),
            ("5", "Number of automation rules per customer"),
            ("6", "Show the SQL behind a report"), ("0", "Back")])
        if c == "1":
            _, r = run_and_show(R1)
            if confirm("Show chart?"):
                chart("r1", "Events per device category per month", r)
        elif c == "2":
            run_and_show(R2_AVG)
            print("\n  By category:")
            _, r = run_and_show(R2_CAT)
            if confirm("Show chart?"):
                chart("r2", "Average readings per device, by category", [(x[0], x[3]) for x in r])
        elif c == "3":
            _, r = run_and_show(R3)
            if confirm("Show chart?"):
                chart("r3", "Top 10 devices by number of events", [(f"{x[0]} {x[1]}", x[4]) for x in r])
        elif c == "4":
            _, r = run_and_show(R4)
            top = r[0][3] if r else None
            print("\n  Highest monthly cost: " + ", ".join(f"{x[1]} (${x[3]})" for x in r if x[3] == top))
            run_and_show(R4_AVG)
            if confirm("Show chart?"):
                chart("r4", "Monthly cost per customer", [(x[1], x[3]) for x in r])
        elif c == "5":
            _, r = run_and_show(R5)
            if confirm("Show chart?"):
                chart("r5", "Automation rules per customer", [(x[1], x[2]) for x in r])
        elif c == "6":
            n = ask_int("Report number (1-5)")
            print("\n" + {1: R1, 2: R2_AVG + "\n\n" + R2_CAT, 3: R3, 4: R4 + "\n\n" + R4_AVG, 5: R5}.get(n, "No such report."))
        elif c == "0":
            return
        else:
            continue
        pause()


# ========================= 5. CUSTOM SQL (for the demo) =====================
def custom_sql():
    print("\n  Type an SQL statement and end it with ';' (it can span several lines). Type 'back' to return.")
    while True:
        lines = []
        while True:
            line = input("  SQL> " if not lines else "   ...> ")
            if line.strip().lower() == "back" and not lines:
                return
            lines.append(line)
            if line.rstrip().endswith(";"):
                break
        sql = "\n".join(lines)
        con = connect()
        try:
            cur = con.execute(sql)
            if cur.description:
                show([d[0] for d in cur.description], cur.fetchall())
            else:
                con.commit()
                print(f"  ✓ Done. Rows affected: {cur.rowcount}")
        except sqlite3.Error as e:
            print(f"  ✗ SQL error: {e}")
        finally:
            con.close()


# ================================= main ====================================
def main():
    connect().close()
    while True:
        c = menu("SMARTHOMEHUB - MAIN MENU", [
            ("1", "Device & Event Management"), ("2", "Rule & Automation Management"),
            ("3", "Customer & Subscription Management"), ("4", "Reporting"),
            ("5", "Run a custom SQL query"), ("6", "Reset database to the sample data"),
            ("0", "Exit")])
        if c == "1":
            device_menu()
        elif c == "2":
            rule_menu()
        elif c == "3":
            customer_menu()
        elif c == "4":
            report_menu()
        elif c == "5":
            custom_sql()
        elif c == "6":
            if confirm("Rebuild the database from schema.sql and data.sql? All changes will be lost"):
                build_database()
                print("  ✓ Database reset.")
        elif c == "0":
            print("  Goodbye!")
            return


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n  Goodbye!")
