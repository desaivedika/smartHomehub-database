
PRAGMA foreign_keys = ON;

-- Drop in child-to-parent order so the script can be re-run safely
DROP TABLE IF EXISTS IS_ACTIVATED_BY;
DROP TABLE IF EXISTS EXECUTES;
DROP TABLE IF EXISTS TRIGGER;
DROP TABLE IF EXISTS ACTION;
DROP TABLE IF EXISTS RULE;
DROP TABLE IF EXISTS EVENT;
DROP TABLE IF EXISTS READING;
DROP TABLE IF EXISTS THERMOSTAT;
DROP TABLE IF EXISTS S_LOCK;
DROP TABLE IF EXISTS S_CAMERA;
DROP TABLE IF EXISTS DEVICE;
DROP TABLE IF EXISTS HUB;
DROP TABLE IF EXISTS PLAN;
DROP TABLE IF EXISTS CUSTOMER;

-- ---------- Step 1 (regular entities) ----------
CREATE TABLE CUSTOMER (
    CID      INTEGER PRIMARY KEY,
    Name     TEXT    NOT NULL,
    Address  TEXT,
    Email    TEXT    NOT NULL UNIQUE              -- secondary key
);

CREATE TABLE PLAN (
    PID      INTEGER PRIMARY KEY,
    PName    TEXT    NOT NULL UNIQUE,             -- secondary key
    Cost     REAL    NOT NULL CHECK (Cost >= 0)   -- monthly cost
);

-- HAS (Customer 1:N Hub) and SUBSCRIBES (Plan 1:N Hub) -> FKs in HUB
CREATE TABLE HUB (
    HID      INTEGER PRIMARY KEY,
    Location TEXT,
    Date     TEXT,                                -- installation date (YYYY-MM-DD)
    CID      INTEGER NOT NULL REFERENCES CUSTOMER(CID) ON DELETE CASCADE,
    PID      INTEGER NOT NULL REFERENCES PLAN(PID)
);

-- MANAGES (Hub 1:N Device) -> FK in DEVICE; composite Description flattened
CREATE TABLE DEVICE (
    DID      INTEGER PRIMARY KEY,
    DevName  TEXT    NOT NULL,
    Category TEXT    NOT NULL,
    Status   TEXT    NOT NULL CHECK (Status IN ('Online', 'Offline')),
    HID      INTEGER NOT NULL REFERENCES HUB(HID) ON DELETE CASCADE
);

-- ---------- Step 8A (specialization: one table per subclass) ----------
CREATE TABLE S_CAMERA (
    DID        INTEGER PRIMARY KEY REFERENCES DEVICE(DID) ON DELETE CASCADE,
    Resolution TEXT,
    ViewField  INTEGER                            -- field of view in degrees
);

CREATE TABLE S_LOCK (
    DID          INTEGER PRIMARY KEY REFERENCES DEVICE(DID) ON DELETE CASCADE,
    LockType     TEXT,
    BatteryLevel INTEGER CHECK (BatteryLevel BETWEEN 0 AND 100)
);

CREATE TABLE THERMOSTAT (
    DID      INTEGER PRIMARY KEY REFERENCES DEVICE(DID) ON DELETE CASCADE,
    MinTemp  REAL,
    MaxTemp  REAL,
    CHECK (MinTemp < MaxTemp)                     -- D2 example constraint
);

-- ---------- Step 2 (weak entities: owner key + partial key) ----------
CREATE TABLE READING (
    DID         INTEGER NOT NULL REFERENCES DEVICE(DID) ON DELETE CASCADE,
    ReadID      INTEGER NOT NULL,
    ReadingType TEXT    NOT NULL,
    Value       REAL,
    TimeStamp   TEXT    NOT NULL,                 -- YYYY-MM-DD HH:MM:SS
    PRIMARY KEY (DID, ReadID)
);

CREATE TABLE EVENT (
    DID         INTEGER NOT NULL REFERENCES DEVICE(DID) ON DELETE CASCADE,
    EID         INTEGER NOT NULL,
    TimeStamp   TEXT    NOT NULL,
    Description TEXT,
    PRIMARY KEY (DID, EID)
);

-- ---------- Rules, actions, triggers ----------
-- ADMINISTERS (Hub 1:N Rule) -> FK in RULE
CREATE TABLE RULE (
    RID      INTEGER PRIMARY KEY,
    RName    TEXT    NOT NULL,
    HID      INTEGER NOT NULL REFERENCES HUB(HID) ON DELETE CASCADE
);

-- TARGETS (Device 1:N Action) -> FK in ACTION (total participation: NOT NULL)
CREATE TABLE ACTION (
    AID        INTEGER PRIMARY KEY,
    ActionType TEXT    NOT NULL,
    DID        INTEGER NOT NULL REFERENCES DEVICE(DID) ON DELETE CASCADE
);

-- INFORMS (Device 1:N Trigger) -> FK in TRIGGER (optional: may be NULL)
CREATE TABLE TRIGGER (
    TID        INTEGER PRIMARY KEY,
    Condition  TEXT    NOT NULL,
    DID        INTEGER REFERENCES DEVICE(DID) ON DELETE SET NULL
);

-- ---------- Step 5 (M:N relationships -> their own tables) ----------
CREATE TABLE EXECUTES (
    RID  INTEGER NOT NULL REFERENCES RULE(RID)   ON DELETE CASCADE,
    AID  INTEGER NOT NULL REFERENCES ACTION(AID) ON DELETE CASCADE,
    PRIMARY KEY (RID, AID)
);

CREATE TABLE IS_ACTIVATED_BY (
    RID  INTEGER NOT NULL REFERENCES RULE(RID)    ON DELETE CASCADE,
    TID  INTEGER NOT NULL REFERENCES TRIGGER(TID) ON DELETE CASCADE,
    PRIMARY KEY (RID, TID)
);
