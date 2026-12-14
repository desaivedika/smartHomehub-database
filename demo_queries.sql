-- =====================================================================
-- SmartHomeHub - demo_queries.sql   (keep open during the presentation)
-- How to run ONE query:
--   * In the app: main menu 5, paste the query (it must end with ;), Enter
--   * In DB Browser (Execute SQL tab): highlight the query, press Ctrl+Enter
-- All queries were tested on smarthomehub.db.
-- =====================================================================


-- ======================= A. THE 5 REQUIRED REPORTS =====================

-- R1. Total number of events per device category per month
SELECT D.Category, strftime('%Y-%m', E.TimeStamp) AS Month, COUNT(*) AS TotalEvents
FROM EVENT E JOIN DEVICE D ON D.DID = E.DID
GROUP BY D.Category, Month
ORDER BY Month, D.Category;

-- R2. Average number of readings per device (all devices)
SELECT ROUND(AVG(NumReadings), 2) AS AvgReadingsPerDevice
FROM (SELECT D.DID, COUNT(R.ReadID) AS NumReadings
      FROM DEVICE D LEFT JOIN READING R ON R.DID = D.DID
      GROUP BY D.DID);

-- R3. Top 10 devices generating the most events
SELECT D.DID, D.DevName, D.Category, D.HID, COUNT(*) AS TotalEvents
FROM EVENT E JOIN DEVICE D ON D.DID = E.DID
GROUP BY D.DID
ORDER BY TotalEvents DESC
LIMIT 10;

-- R4. Customers with the highest monthly cost
SELECT C.CID, C.Name, COUNT(H.HID) AS Hubs, ROUND(SUM(P.Cost), 2) AS MonthlyCost
FROM CUSTOMER C JOIN HUB H ON H.CID = C.CID JOIN PLAN P ON P.PID = H.PID
GROUP BY C.CID
ORDER BY MonthlyCost DESC;

-- R5. Number of automation rules per customer
SELECT C.CID, C.Name, COUNT(R.RID) AS NumRules
FROM CUSTOMER C
LEFT JOIN HUB H  ON H.CID = C.CID
LEFT JOIN RULE R ON R.HID = H.HID
GROUP BY C.CID
ORDER BY NumRules DESC, C.CID;


-- ======================= B. LOOK AT THE DATA ============================

-- Row count of every table
SELECT 'CUSTOMER' AS TableName, COUNT(*) AS Rows FROM CUSTOMER UNION ALL
SELECT 'PLAN', COUNT(*) FROM PLAN UNION ALL
SELECT 'HUB', COUNT(*) FROM HUB UNION ALL
SELECT 'DEVICE', COUNT(*) FROM DEVICE UNION ALL
SELECT 'S_CAMERA', COUNT(*) FROM S_CAMERA UNION ALL
SELECT 'S_LOCK', COUNT(*) FROM S_LOCK UNION ALL
SELECT 'THERMOSTAT', COUNT(*) FROM THERMOSTAT UNION ALL
SELECT 'READING', COUNT(*) FROM READING UNION ALL
SELECT 'EVENT', COUNT(*) FROM EVENT UNION ALL
SELECT 'RULE', COUNT(*) FROM RULE UNION ALL
SELECT 'ACTION', COUNT(*) FROM ACTION UNION ALL
SELECT 'TRIGGER', COUNT(*) FROM TRIGGER UNION ALL
SELECT 'EXECUTES', COUNT(*) FROM EXECUTES UNION ALL
SELECT 'IS_ACTIVATED_BY', COUNT(*) FROM IS_ACTIVATED_BY;

-- The columns of a table (works for any table name)
PRAGMA table_info(DEVICE);

-- First rows of a table
SELECT * FROM DEVICE LIMIT 5;


-- ======================= C. QUESTIONS THE TA MAY ASK ====================

-- All devices in hub 101
SELECT DID, DevName, Category, Status FROM DEVICE WHERE HID = 101;

-- Offline devices with their hub and owner
SELECT D.DID, D.DevName, D.HID, C.Name
FROM DEVICE D JOIN HUB H ON H.HID = D.HID JOIN CUSTOMER C ON C.CID = H.CID
WHERE D.Status = 'Offline';

-- Number of devices per category
SELECT Category, COUNT(*) AS Devices FROM DEVICE GROUP BY Category ORDER BY Devices DESC;

-- Customers with more than one hub
SELECT C.CID, C.Name, COUNT(*) AS Hubs
FROM CUSTOMER C JOIN HUB H ON H.CID = C.CID
GROUP BY C.CID HAVING COUNT(*) > 1;

-- Customers on the Premium plan
SELECT DISTINCT C.CID, C.Name
FROM CUSTOMER C JOIN HUB H ON H.CID = C.CID JOIN PLAN P ON P.PID = H.PID
WHERE P.PName = 'Premium';

-- Customers who own a thermostat
SELECT DISTINCT C.CID, C.Name
FROM CUSTOMER C JOIN HUB H ON H.CID = C.CID JOIN DEVICE D ON D.HID = H.HID
JOIN THERMOSTAT T ON T.DID = D.DID;

-- Thermostats and their temperature range (subclass join)
SELECT D.DID, D.DevName, T.MinTemp, T.MaxTemp FROM DEVICE D JOIN THERMOSTAT T ON T.DID = D.DID;

-- Smart locks with low battery
SELECT D.DID, D.DevName, L.LockType, L.BatteryLevel
FROM DEVICE D JOIN S_LOCK L ON L.DID = D.DID WHERE L.BatteryLevel < 30;

-- 4K cameras
SELECT D.DID, D.DevName, C.ViewField FROM DEVICE D JOIN S_CAMERA C ON C.DID = D.DID WHERE C.Resolution = '4K';

-- Events of device 1076 in November 2026
SELECT EID, TimeStamp, Description FROM EVENT
WHERE DID = 1076 AND strftime('%Y-%m', TimeStamp) = '2026-11';

-- 5 most recent events
SELECT DID, EID, TimeStamp, Description FROM EVENT ORDER BY TimeStamp DESC LIMIT 5;

-- Average temperature reading per thermostat
SELECT DID, ROUND(AVG(Value), 1) AS AvgTemp FROM READING
WHERE ReadingType = 'Temperature' GROUP BY DID;

-- Devices that have no readings
SELECT D.DID, D.DevName FROM DEVICE D
WHERE NOT EXISTS (SELECT 1 FROM READING R WHERE R.DID = D.DID);

-- Every rule with its triggers and actions (5-table join through the M:N tables)
SELECT R.RID, R.RName, T.Condition, A.ActionType, A.DID AS TargetDevice
FROM RULE R
JOIN IS_ACTIVATED_BY IA ON IA.RID = R.RID JOIN TRIGGER T ON T.TID = IA.TID
JOIN EXECUTES X ON X.RID = R.RID JOIN ACTION A ON A.AID = X.AID
ORDER BY R.RID;

-- Actions used by more than one rule (proof of M:N)
SELECT AID, COUNT(*) AS Rules FROM EXECUTES GROUP BY AID HAVING COUNT(*) > 1;

-- Hubs with no automation rules
SELECT H.HID, H.Location FROM HUB H LEFT JOIN RULE R ON R.HID = H.HID WHERE R.RID IS NULL;

-- Total monthly revenue from all subscriptions
SELECT ROUND(SUM(P.Cost), 2) AS MonthlyRevenue FROM HUB H JOIN PLAN P ON P.PID = H.PID;


-- ======================= D. THE DATABASE PROTECTS ITSELF =================
-- Run ONE at a time. Each one is REJECTED with the error shown.

-- Foreign key: hub 999 does not exist  -> FOREIGN KEY constraint failed
INSERT INTO DEVICE (DevName, Category, Status, HID) VALUES ('Fake Bulb', 'Lighting', 'Online', 999);

-- CHECK: cost cannot be negative  -> CHECK constraint failed: Cost >= 0
INSERT INTO PLAN VALUES (4, 'Free', -5);

-- CHECK: status must be Online/Offline  -> CHECK constraint failed
UPDATE DEVICE SET Status = 'Broken' WHERE DID = 1001;

-- CHECK: MinTemp must be < MaxTemp  -> CHECK constraint failed: MinTemp < MaxTemp
UPDATE THERMOSTAT SET MinTemp = 95 WHERE DID = 1007;

-- Secondary key (UNIQUE email)  -> UNIQUE constraint failed: CUSTOMER.Email
INSERT INTO CUSTOMER (Name, Email) VALUES ('Test', 'ava.patel@example.com');

-- Primary key (CID 1 already exists)  -> UNIQUE constraint failed: CUSTOMER.CID
INSERT INTO CUSTOMER VALUES (1, 'Duplicate', 'x', 'dup@example.com');

-- Deleting a plan that hubs still use  -> FOREIGN KEY constraint failed
DELETE FROM PLAN WHERE PID = 1;


-- ======================= E. CASCADE DEMO (then reset: main menu 6) =======
SELECT COUNT(*) AS EventsBefore FROM EVENT WHERE DID = 1099;   -- 52
DELETE FROM DEVICE WHERE DID = 1099;
SELECT COUNT(*) AS EventsAfter FROM EVENT WHERE DID = 1099;    -- 0 (ON DELETE CASCADE)
