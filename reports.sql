-- =====================================================================
-- SmartHomeHub - Deliverable 3 - reports.sql
-- The 5 required reports. Each can be pasted into DB Browser
-- (Execute SQL tab) or run from the app's Reporting menu.
-- =====================================================================

-- R1. Total number of events per device category per month
--     EVENT joined to DEVICE to get the category; strftime('%Y-%m') = month.
SELECT D.Category,
       strftime('%Y-%m', E.TimeStamp) AS Month,
       COUNT(*)                       AS TotalEvents
FROM   EVENT E
JOIN   DEVICE D ON D.DID = E.DID
GROUP  BY D.Category, Month
ORDER  BY Month, D.Category;

-- R2. Average number of readings per device
--     Inner query counts readings for every device (LEFT JOIN keeps devices
--     with 0 readings); outer query averages those counts.
SELECT ROUND(AVG(NumReadings), 2) AS AvgReadingsPerDevice
FROM  (SELECT D.DID, COUNT(R.ReadID) AS NumReadings
       FROM   DEVICE D
       LEFT JOIN READING R ON R.DID = D.DID
       GROUP  BY D.DID);

--     Same average, broken down by device category
SELECT Category,
       COUNT(*)                   AS Devices,
       SUM(NumReadings)           AS Readings,
       ROUND(AVG(NumReadings), 2) AS AvgReadingsPerDevice
FROM  (SELECT D.DID, D.Category, COUNT(R.ReadID) AS NumReadings
       FROM   DEVICE D
       LEFT JOIN READING R ON R.DID = D.DID
       GROUP  BY D.DID)
GROUP  BY Category
ORDER  BY AvgReadingsPerDevice DESC;

-- R3. Top 10 devices generating the most events
SELECT D.DID, D.DevName, D.Category, D.HID,
       COUNT(*) AS TotalEvents
FROM   EVENT E
JOIN   DEVICE D ON D.DID = E.DID
GROUP  BY D.DID
ORDER  BY TotalEvents DESC
LIMIT  10;

-- R4. Customers with the highest monthly cost
--     A customer's monthly cost = sum of the plan costs of all their hubs.
SELECT C.CID, C.Name,
       COUNT(H.HID)          AS Hubs,
       ROUND(SUM(P.Cost), 2) AS MonthlyCost
FROM   CUSTOMER C
JOIN   HUB  H ON H.CID = C.CID
JOIN   PLAN P ON P.PID = H.PID
GROUP  BY C.CID
ORDER  BY MonthlyCost DESC;

--     Average monthly cost per customer (from the project description)
SELECT ROUND(AVG(MonthlyCost), 2) AS AvgMonthlyCostPerCustomer
FROM  (SELECT H.CID, SUM(P.Cost) AS MonthlyCost
       FROM   HUB H JOIN PLAN P ON P.PID = H.PID
       GROUP  BY H.CID);

-- R5. Number of automation rules per customer
--     Rules belong to hubs (ADMINISTERS); hubs belong to customers (HAS).
--     LEFT JOINs keep customers that have 0 rules.
SELECT C.CID, C.Name,
       COUNT(R.RID) AS NumRules
FROM   CUSTOMER C
LEFT JOIN HUB  H ON H.CID = C.CID
LEFT JOIN RULE R ON R.HID = H.HID
GROUP  BY C.CID
ORDER  BY NumRules DESC, C.CID;
