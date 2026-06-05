"""
Crime Management System — Flask API Backend
Run: python app.py
Then open: http://localhost:5000
"""

from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)
CORS(app)

DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "",
    "database": "crime"
}

# ── helpers ──────────────────────────────────────

def get_conn():
    return mysql.connector.connect(**DB_CONFIG)

def query(sql, params=None, fetch=False):
    conn = get_conn()
    cur  = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params or ())
        if fetch:
            return cur.fetchall(), None
        conn.commit()
        return cur.lastrowid, None
    except Error as e:
        return None, str(e)
    finally:
        cur.close(); conn.close()

def ok(data):  return jsonify({"ok": True,  "data": data})
def err(msg):  return jsonify({"ok": False, "error": msg}), 400

# ── config endpoint ───────────────────────────────
@app.route("/api/config", methods=["POST"])
def set_config():
    body = request.json or {}
    DB_CONFIG["host"]     = body.get("host",     "localhost")
    DB_CONFIG["user"]     = body.get("user",     "root")
    DB_CONFIG["password"] = body.get("password", "")
    DB_CONFIG["database"] = "crime"
    try:
        # create db + tables
        tmp = mysql.connector.connect(host=DB_CONFIG["host"],
                                      user=DB_CONFIG["user"],
                                      password=DB_CONFIG["password"])
        cur = tmp.cursor()
        cur.execute("CREATE DATABASE IF NOT EXISTS crime")
        cur.execute("USE crime")
        _create_tables(cur)
        tmp.commit()
        cur.close(); tmp.close()
        _run_setup()
        _seed_data()
        return ok("Connected")
    except Error as e:
        return err(str(e))

def _create_tables(cur):
    stmts = [
        """CREATE TABLE IF NOT EXISTS Users(
            User_Id INT PRIMARY KEY AUTO_INCREMENT,
            Full_Name VARCHAR(100), Email VARCHAR(100) UNIQUE,
            Password VARCHAR(155), Phone_No VARCHAR(15),
            role ENUM('Citizen','Police','Admin'),
            Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
        """CREATE TABLE IF NOT EXISTS Police_Stations(
            Station_Id INT PRIMARY KEY AUTO_INCREMENT,
            Station_Name VARCHAR(100), Address VARCHAR(200),
            City VARCHAR(50), State VARCHAR(50),
            Pincode VARCHAR(50), Contact VARCHAR(15))""",
        """CREATE TABLE IF NOT EXISTS Crimes(
            Crime_Id INT PRIMARY KEY AUTO_INCREMENT,
            Title VARCHAR(200), Description TEXT,
            Crime_Type VARCHAR(100), Location TEXT,
            Status ENUM('Repoted','Investigating','Resolved'),
            Reported_By INT, Assigned_Station INT,
            Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (Reported_By) REFERENCES Users(User_Id),
            FOREIGN KEY (Assigned_Station) REFERENCES Police_Stations(Station_Id))""",
        """CREATE TABLE IF NOT EXISTS Crime_Evidence(
            Evidence_Id INT PRIMARY KEY AUTO_INCREMENT,
            Crime_Id INT, File_Type VARCHAR(50), File_Path VARCHAR(200),
            Uploaded_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (Crime_Id) REFERENCES Crimes(Crime_Id))""",
        """CREATE TABLE IF NOT EXISTS Crime_Categories(
            Category_Id INT PRIMARY KEY AUTO_INCREMENT,
            Category_Name VARCHAR(100))""",
        """CREATE TABLE IF NOT EXISTS Fir_Reports(
            Fir_Id INT PRIMARY KEY AUTO_INCREMENT,
            Crime_Id INT, Fir_Number VARCHAR(50) UNIQUE,
            Filling_Date DATETIME, Officer_Id INT,
            FOREIGN KEY (Crime_Id)   REFERENCES Crimes(Crime_Id),
            FOREIGN KEY (Officer_Id) REFERENCES Users(User_Id))""",
        """CREATE TABLE IF NOT EXISTS Suspects(
            Sustect_Id INT PRIMARY KEY AUTO_INCREMENT,
            Crime_Id INT, Suspect_Name VARCHAR(50), Age INT,
            Gender VARCHAR(10), Address TEXT,
            Status ENUM('Wanted','Arrested','Released'),
            FOREIGN KEY (Crime_Id) REFERENCES Crimes(Crime_Id))""",
        """CREATE TABLE IF NOT EXISTS Investigation_logs(
            Log_Id INT PRIMARY KEY AUTO_INCREMENT,
            Crime_Id INT, Officer_Id INT, Upate_Text TEXT,
            Update_Time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (Crime_Id)   REFERENCES Crimes(Crime_Id),
            FOREIGN KEY (Officer_Id) REFERENCES Users(User_Id))""",
        """CREATE TABLE IF NOT EXISTS Emergency_Alerts(
            Alert_Id INT PRIMARY KEY AUTO_INCREMENT,
            Crime_Id INT, Alert_Message TEXT,
            Alert_Time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (Crime_Id) REFERENCES Crimes(Crime_Id))""",
        """CREATE TABLE IF NOT EXISTS Feedback(
            Feedback_id INT PRIMARY KEY AUTO_INCREMENT,
            User_Id INT, Message TEXT,
            Created_At TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (User_Id) REFERENCES Users(User_Id))""",
    ]
    for s in stmts:
        cur.execute(s)

def _run_setup():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""CREATE OR REPLACE VIEW vw_crime_summary AS
            SELECT c.Crime_Id, c.Title, c.Crime_Type, c.Status, c.Location,
                   u.Full_Name AS Reported_By,
                   ps.Station_Name AS Assigned_Station, c.Created_At
            FROM Crimes c
            JOIN Users u ON c.Reported_By=u.User_Id
            JOIN Police_Stations ps ON c.Assigned_Station=ps.Station_Id""")
        cur.execute("""CREATE OR REPLACE VIEW vw_fir_details AS
            SELECT f.Fir_Id, f.Fir_Number, f.Filling_Date,
                   c.Title AS Crime_Title, c.Crime_Type,
                   c.Status AS Crime_Status, u.Full_Name AS Officer_Name
            FROM Fir_Reports f
            JOIN Crimes c ON f.Crime_Id=c.Crime_Id
            JOIN Users u ON f.Officer_Id=u.User_Id""")
        cur.execute("""CREATE OR REPLACE VIEW vw_suspect_details AS
            SELECT s.Sustect_Id, s.Suspect_Name, s.Age, s.Gender, s.Address,
                   s.Status AS Suspect_Status,
                   c.Title AS Crime_Title, c.Crime_Type
            FROM Suspects s
            JOIN Crimes c ON s.Crime_Id=c.Crime_Id""")
        conn.commit()
        cur.execute("DROP PROCEDURE IF EXISTS sp_file_fir")
        conn.commit()
        cur.execute("""CREATE PROCEDURE sp_file_fir(
                IN p_crime_id INT, IN p_fir_num VARCHAR(50),
                IN p_officer INT, OUT p_fir_id INT)
            BEGIN
                INSERT INTO Fir_Reports(Crime_Id,Fir_Number,Filling_Date,Officer_Id)
                VALUES(p_crime_id,p_fir_num,NOW(),p_officer);
                SET p_fir_id=LAST_INSERT_ID();
                UPDATE Crimes SET Status='Investigating' WHERE Crime_Id=p_crime_id;
            END""")
        conn.commit()
        cur.execute("DROP TRIGGER IF EXISTS trg_after_crime_insert"); conn.commit()
        cur.execute("""CREATE TRIGGER trg_after_crime_insert
            AFTER INSERT ON Crimes FOR EACH ROW
            BEGIN
                INSERT INTO Emergency_Alerts(Crime_Id,Alert_Message)
                VALUES(NEW.Crime_Id,CONCAT('New crime reported: ',NEW.Title,' at ',NEW.Location));
            END""")
        conn.commit()
        cur.execute("DROP TRIGGER IF EXISTS trg_after_suspect_arrested"); conn.commit()
        cur.execute("""CREATE TRIGGER trg_after_suspect_arrested
            AFTER UPDATE ON Suspects FOR EACH ROW
            BEGIN
                IF NEW.Status='Arrested' AND OLD.Status!='Arrested' THEN
                    INSERT INTO Investigation_logs(Crime_Id,Officer_Id,Upate_Text)
                    VALUES(NEW.Crime_Id,3,CONCAT('Suspect ',NEW.Suspect_Name,' has been arrested.'));
                END IF;
            END""")
        conn.commit()
    except Error as e:
        print(f"[Setup] {e}")
    finally:
        cur.close(); conn.close()

def _seed_data():
    rows, _ = query("SELECT COUNT(*) AS c FROM Users", fetch=True)
    if rows and rows[0]["c"] > 0:
        return
    q = query
    q("""INSERT INTO Users(Full_Name,Email,Password,Phone_No,role) VALUES
        ('Rahul Sharma','rahul@gmail.com','rahul123','9876543210','Citizen'),
        ('Ananya Verma','ananya@gmail.com','ananya123','9876543211','Citizen'),
        ('Inspector Raj','raj@police.com','raj123','9876543212','Police'),
        ('Officer Meena','meena@police.com','meena123','9876543213','Police'),
        ('Admin Kumar','admin@crime.com','admin123','9876543214','Admin'),
        ('Priya Nair','priya@gmail.com','priya123','9876543215','Citizen')""")
    q("""INSERT INTO Police_Stations(Station_Name,Address,City,State,Pincode,Contact) VALUES
        ('Central Police Station','MG Road','Bangalore','Karnataka','560001','0801111111'),
        ('Whitefield Police Station','Whitefield Main Road','Bangalore','Karnataka','560066','0802222222'),
        ('Indiranagar Police Station','100 Feet Road','Bangalore','Karnataka','560038','0803333333'),
        ('Electronic City Police Station','Phase 1','Bangalore','Karnataka','560100','0804444444'),
        ('Koramangala Police Station','5th Block','Bangalore','Karnataka','560095','0805555555'),
        ('Mysore Police Station','Devaraj Urs Road','Mysore','Karnataka','570001','0821666666')""")
    q("""INSERT INTO Crimes(Title,Description,Crime_Type,Location,Status,Reported_By,Assigned_Station) VALUES
        ('Mobile Theft','Phone stolen in bus stand','Theft','Majestic Bus Stand','Repoted',1,1),
        ('Chain Snatching','Gold chain snatched by bikers','Robbery','Indiranagar','Investigating',2,3),
        ('Cyber Fraud','Online banking fraud reported','Cyber Crime','Whitefield','Investigating',6,2),
        ('House Burglary','House break-in during night','Burglary','Koramangala','Resolved',1,5),
        ('Assault Case','Fight near shopping mall','Assault','Electronic City','Repoted',2,4),
        ('Car Theft','Car stolen from parking area','Vehicle Theft','Mysore Market','Investigating',6,6)""")
    q("""INSERT INTO Crime_Evidence(Crime_Id,File_Type,File_Path) VALUES
        (1,'Image','evidence/mobile1.jpg'),(2,'Video','evidence/chain_snatch.mp4'),
        (3,'Document','evidence/cyber_fraud.pdf'),(4,'Image','evidence/burglary.jpg'),
        (5,'Audio','evidence/assault_audio.mp3'),(6,'Video','evidence/car_theft.mp4')""")
    q("""INSERT INTO Crime_Categories(Category_Name) VALUES
        ('Theft'),('Robbery'),('Cyber Crime'),('Burglary'),('Assault'),('Vehicle Theft')""")
    q("""INSERT INTO Fir_Reports(Crime_Id,Fir_Number,Filling_Date,Officer_Id) VALUES
        (1,'FIR1001','2026-05-01 10:30:00',3),(2,'FIR1002','2026-05-02 11:00:00',4),
        (3,'FIR1003','2026-05-03 12:15:00',3),(4,'FIR1004','2026-05-04 09:45:00',4),
        (5,'FIR1005','2026-05-05 04:20:00',3),(6,'FIR1006','2026-05-06 03:10:00',4)""")
    q("""INSERT INTO Suspects(Crime_Id,Suspect_Name,Age,Gender,Address,Status) VALUES
        (1,'Ramesh',25,'Male','Bangalore','Wanted'),(2,'Suresh',30,'Male','Mysore','Arrested'),
        (3,'Kiran',28,'Male','Whitefield','Wanted'),(4,'Aman',35,'Male','Koramangala','Released'),
        (5,'Deepak',22,'Male','Electronic City','Arrested'),(6,'Ravi',27,'Male','Mysore','Wanted')""")
    q("""INSERT INTO Investigation_logs(Crime_Id,Officer_Id,Upate_Text) VALUES
        (1,3,'Collected CCTV footage'),(2,4,'Witness statements recorded'),
        (3,3,'Bank transaction details verified'),(4,4,'Suspect arrested successfully'),
        (5,3,'Area patrolling increased'),(6,4,'Vehicle tracking initiated')""")
    q("""INSERT INTO Feedback(User_Id,Message) VALUES
        (1,'Police responded quickly'),(2,'Need faster updates'),
        (3,'System is easy to use'),(4,'Evidence upload works well'),
        (5,'Admin support was helpful'),(6,'Maps feature is useful')""")

# ═══════════════════════════════════════════════
# VIEW ENDPOINTS
# ═══════════════════════════════════════════════

@app.route("/api/users",             methods=["GET"])
def get_users():
    rows, e = query("SELECT User_Id,Full_Name,Email,Phone_No,role,Created_At FROM Users", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/stations",          methods=["GET"])
def get_stations():
    rows, e = query("SELECT * FROM Police_Stations", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/crimes",            methods=["GET"])
def get_crimes():
    rows, e = query("SELECT * FROM vw_crime_summary", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/fir",               methods=["GET"])
def get_fir():
    rows, e = query("SELECT * FROM vw_fir_details", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/suspects",          methods=["GET"])
def get_suspects():
    rows, e = query("SELECT * FROM vw_suspect_details", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/evidence",          methods=["GET"])
def get_evidence():
    rows, e = query("SELECT e.*, c.Title FROM Crime_Evidence e JOIN Crimes c ON e.Crime_Id=c.Crime_Id", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/alerts",            methods=["GET"])
def get_alerts():
    rows, e = query("SELECT * FROM Emergency_Alerts ORDER BY Alert_Time DESC", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/logs",              methods=["GET"])
def get_logs():
    rows, e = query("""SELECT l.*, c.Title AS Crime_Title, u.Full_Name AS Officer
                       FROM Investigation_logs l
                       JOIN Crimes c ON l.Crime_Id=c.Crime_Id
                       JOIN Users u ON l.Officer_Id=u.User_Id
                       ORDER BY l.Update_Time DESC""", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/feedback",          methods=["GET"])
def get_feedback():
    rows, e = query("""SELECT f.*, u.Full_Name FROM Feedback f
                       JOIN Users u ON f.User_Id=u.User_Id""", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/categories",        methods=["GET"])
def get_categories():
    rows, e = query("SELECT * FROM Crime_Categories", fetch=True)
    return err(e) if e else ok(rows)

# ═══════════════════════════════════════════════
# INSERT ENDPOINTS
# ═══════════════════════════════════════════════

@app.route("/api/users",             methods=["POST"])
def add_user():
    b = request.json
    lid, e = query("INSERT INTO Users(Full_Name,Email,Password,Phone_No,role) VALUES(%s,%s,%s,%s,%s)",
                   (b["full_name"], b["email"], b["password"], b["phone"], b["role"]))
    return err(e) if e else ok({"User_Id": lid})

@app.route("/api/stations",          methods=["POST"])
def add_station():
    b = request.json
    lid, e = query("INSERT INTO Police_Stations(Station_Name,Address,City,State,Pincode,Contact) VALUES(%s,%s,%s,%s,%s,%s)",
                   (b["station_name"], b["address"], b["city"], b["state"], b["pincode"], b["contact"]))
    return err(e) if e else ok({"Station_Id": lid})

@app.route("/api/crimes",            methods=["POST"])
def add_crime():
    b = request.json
    lid, e = query("INSERT INTO Crimes(Title,Description,Crime_Type,Location,Status,Reported_By,Assigned_Station) VALUES(%s,%s,%s,%s,'Repoted',%s,%s)",
                   (b["title"], b["description"], b["crime_type"], b["location"], b["reported_by"], b["assigned_station"]))
    return err(e) if e else ok({"Crime_Id": lid, "note": "Emergency Alert auto-created via trigger"})

@app.route("/api/evidence",          methods=["POST"])
def add_evidence():
    b = request.json
    lid, e = query("INSERT INTO Crime_Evidence(Crime_Id,File_Type,File_Path) VALUES(%s,%s,%s)",
                   (b["crime_id"], b["file_type"], b["file_path"]))
    return err(e) if e else ok({"Evidence_Id": lid})

@app.route("/api/suspects",          methods=["POST"])
def add_suspect():
    b = request.json
    lid, e = query("INSERT INTO Suspects(Crime_Id,Suspect_Name,Age,Gender,Address,Status) VALUES(%s,%s,%s,%s,%s,%s)",
                   (b["crime_id"], b["suspect_name"], b["age"], b["gender"], b["address"], b["status"]))
    return err(e) if e else ok({"Suspect_Id": lid})

@app.route("/api/logs",              methods=["POST"])
def add_log():
    b = request.json
    lid, e = query("INSERT INTO Investigation_logs(Crime_Id,Officer_Id,Upate_Text) VALUES(%s,%s,%s)",
                   (b["crime_id"], b["officer_id"], b["update_text"]))
    return err(e) if e else ok({"Log_Id": lid})

@app.route("/api/feedback",          methods=["POST"])
def add_feedback():
    b = request.json
    lid, e = query("INSERT INTO Feedback(User_Id,Message) VALUES(%s,%s)",
                   (b["user_id"], b["message"]))
    return err(e) if e else ok({"Feedback_Id": lid})

# ═══════════════════════════════════════════════
# UPDATE ENDPOINTS
# ═══════════════════════════════════════════════

@app.route("/api/crimes/<int:cid>/status",   methods=["PUT"])
def update_crime_status(cid):
    b = request.json
    _, e = query("UPDATE Crimes SET Status=%s WHERE Crime_Id=%s", (b["status"], cid))
    return err(e) if e else ok("Updated")

@app.route("/api/suspects/<int:sid>/status", methods=["PUT"])
def update_suspect_status(sid):
    b = request.json
    _, e = query("UPDATE Suspects SET Status=%s WHERE Sustect_Id=%s", (b["status"], sid))
    note = "Trigger fired — investigation log auto-created" if b["status"] == "Arrested" else ""
    return err(e) if e else ok({"msg": "Updated", "note": note})

@app.route("/api/users/<int:uid>",           methods=["PUT"])
def update_user(uid):
    b = request.json
    if b.get("phone"):
        query("UPDATE Users SET Phone_No=%s WHERE User_Id=%s", (b["phone"], uid))
    if b.get("password"):
        query("UPDATE Users SET Password=%s WHERE User_Id=%s", (b["password"], uid))
    return ok("Updated")

@app.route("/api/stations/<int:sid>",        methods=["PUT"])
def update_station(sid):
    b = request.json
    _, e = query("UPDATE Police_Stations SET Contact=%s WHERE Station_Id=%s", (b["contact"], sid))
    return err(e) if e else ok("Updated")

# ═══════════════════════════════════════════════
# DELETE ENDPOINTS
# ═══════════════════════════════════════════════

@app.route("/api/feedback/<int:fid>",        methods=["DELETE"])
def del_feedback(fid):
    _, e = query("DELETE FROM Feedback WHERE Feedback_id=%s", (fid,))
    return err(e) if e else ok("Deleted")

@app.route("/api/evidence/<int:eid>",        methods=["DELETE"])
def del_evidence(eid):
    _, e = query("DELETE FROM Crime_Evidence WHERE Evidence_Id=%s", (eid,))
    return err(e) if e else ok("Deleted")

@app.route("/api/alerts/<int:aid>",          methods=["DELETE"])
def del_alert(aid):
    _, e = query("DELETE FROM Emergency_Alerts WHERE Alert_Id=%s", (aid,))
    return err(e) if e else ok("Deleted")

@app.route("/api/logs/<int:lid>",            methods=["DELETE"])
def del_log(lid):
    _, e = query("DELETE FROM Investigation_logs WHERE Log_Id=%s", (lid,))
    return err(e) if e else ok("Deleted")

# ═══════════════════════════════════════════════
# JOIN / AGGREGATE / SUBQUERY ENDPOINTS
# ═══════════════════════════════════════════════

@app.route("/api/joins/<int:n>",             methods=["GET"])
def get_join(n):
    qs = {
        1: """SELECT c.Crime_Id,c.Title,c.Crime_Type,c.Status,u.Full_Name AS Reporter,
                     ps.Station_Name,ps.City FROM Crimes c
              INNER JOIN Users u ON c.Reported_By=u.User_Id
              INNER JOIN Police_Stations ps ON c.Assigned_Station=ps.Station_Id""",
        2: """SELECT f.Fir_Number,f.Filling_Date,c.Title AS Crime,c.Crime_Type,
                     c.Status,u.Full_Name AS Officer FROM Fir_Reports f
              INNER JOIN Crimes c ON f.Crime_Id=c.Crime_Id
              INNER JOIN Users u ON f.Officer_Id=u.User_Id""",
        3: """SELECT s.Suspect_Name,s.Age,s.Gender,s.Status AS Suspect_Status,
                     c.Title AS Crime,c.Crime_Type FROM Suspects s
              INNER JOIN Crimes c ON s.Crime_Id=c.Crime_Id""",
        4: """SELECT u.User_Id,u.Full_Name,u.role,COALESCE(f.Message,'(no feedback)') AS Feedback
              FROM Users u LEFT JOIN Feedback f ON u.User_Id=f.User_Id""",
        5: """SELECT e.Evidence_Id,e.File_Type,e.File_Path,c.Title AS Crime,c.Crime_Type
              FROM Crime_Evidence e INNER JOIN Crimes c ON e.Crime_Id=c.Crime_Id""",
        6: """SELECT c.Crime_Id,c.Title,COALESCE(l.Upate_Text,'(no logs yet)') AS Latest_Log,
                     l.Update_Time FROM Crimes c
              LEFT JOIN Investigation_logs l ON c.Crime_Id=l.Crime_Id""",
    }
    if n not in qs: return err("Invalid join number")
    rows, e = query(qs[n], fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/aggregates/<int:n>",        methods=["GET"])
def get_agg(n):
    qs = {
        1: "SELECT Crime_Type, COUNT(*) AS Total_Crimes FROM Crimes GROUP BY Crime_Type ORDER BY Total_Crimes DESC",
        2: """SELECT ps.Station_Name,COUNT(c.Crime_Id) AS Crime_Count FROM Police_Stations ps
              LEFT JOIN Crimes c ON ps.Station_Id=c.Assigned_Station GROUP BY ps.Station_Name ORDER BY Crime_Count DESC""",
        3: "SELECT ROUND(AVG(Age),2) AS Avg_Suspect_Age FROM Suspects",
        4: "SELECT MAX(Age) AS Oldest_Suspect,MIN(Age) AS Youngest_Suspect FROM Suspects",
        5: "SELECT Status,COUNT(*) AS Count FROM Crimes GROUP BY Status",
        6: """SELECT ps.Station_Name,COUNT(c.Crime_Id) AS Crime_Count FROM Police_Stations ps
              JOIN Crimes c ON ps.Station_Id=c.Assigned_Station
              GROUP BY ps.Station_Name HAVING Crime_Count>1""",
        7: "SELECT Crime_Id,COUNT(*) AS Evidence_Count FROM Crime_Evidence GROUP BY Crime_Id ORDER BY Evidence_Count DESC",
    }
    if n not in qs: return err("Invalid")
    rows, e = query(qs[n], fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/subqueries/<int:n>",        methods=["GET"])
def get_subquery(n):
    qs = {
        1: "SELECT Crime_Id,Title,Crime_Type,Status FROM Crimes WHERE Crime_Id NOT IN (SELECT Crime_Id FROM Fir_Reports)",
        2: """SELECT s.Suspect_Name,s.Status AS Suspect_Status,c.Title,c.Status AS Crime_Status
              FROM Suspects s JOIN Crimes c ON s.Crime_Id=c.Crime_Id
              WHERE c.Crime_Id IN (SELECT Crime_Id FROM Crimes WHERE Status='Investigating')""",
        3: """SELECT u.Full_Name AS Officer,COUNT(f.Fir_Id) AS FIRs_Filed FROM Fir_Reports f
              JOIN Users u ON f.Officer_Id=u.User_Id GROUP BY u.Full_Name ORDER BY FIRs_Filed DESC""",
    }
    if n not in qs: return err("Invalid")
    rows, e = query(qs[n], fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/search",                    methods=["GET"])
def search():
    kw = request.args.get("q", "")
    rows, e = query("SELECT Crime_Id,Title,Crime_Type,Location,Status FROM Crimes WHERE Title LIKE %s OR Location LIKE %s",
                    (f"%{kw}%", f"%{kw}%"), fetch=True)
    return err(e) if e else ok(rows)

# ═══════════════════════════════════════════════
# STORED PROCEDURE
# ═══════════════════════════════════════════════

@app.route("/api/fir/file",                  methods=["POST"])
def file_fir():
    b = request.json
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.callproc("sp_file_fir", [int(b["crime_id"]), b["fir_number"], int(b["officer_id"]), 0])
        conn.commit()
        cur.execute("SELECT @_sp_file_fir_3 AS new_fir_id")
        res = cur.fetchone()
        return ok({"fir_id": res[0] if res else None, "note": "Crime status set to Investigating"})
    except Error as e:
        return err(str(e))
    finally:
        cur.close(); conn.close()

# ═══════════════════════════════════════════════
# SCHEMA / TRIGGERS INFO
# ═══════════════════════════════════════════════

@app.route("/api/schema/pk",  methods=["GET"])
def schema_pk():
    rows, e = query("""SELECT TABLE_NAME,COLUMN_NAME AS Primary_Key FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
        WHERE CONSTRAINT_NAME='PRIMARY' AND TABLE_SCHEMA='crime' ORDER BY TABLE_NAME""", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/schema/fk",  methods=["GET"])
def schema_fk():
    rows, e = query("""SELECT TABLE_NAME AS Child_Table,COLUMN_NAME AS FK_Column,
        REFERENCED_TABLE_NAME AS Parent_Table,REFERENCED_COLUMN_NAME AS PK_Column
        FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
        WHERE TABLE_SCHEMA='crime' AND REFERENCED_TABLE_NAME IS NOT NULL ORDER BY Child_Table""", fetch=True)
    return err(e) if e else ok(rows)

@app.route("/api/schema/triggers", methods=["GET"])
def schema_triggers():
    rows, e = query("""SELECT TRIGGER_NAME,EVENT_MANIPULATION,EVENT_OBJECT_TABLE,ACTION_TIMING
        FROM INFORMATION_SCHEMA.TRIGGERS WHERE TRIGGER_SCHEMA='crime'""", fetch=True)
    return err(e) if e else ok(rows)

# ═══════════════════════════════════════════════
# DASHBOARD STATS
# ═══════════════════════════════════════════════

@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    def q1(sql): r, _ = query(sql, fetch=True); return r[0] if r else {}
    crimes,   _ = query("SELECT COUNT(*) AS n FROM Crimes", fetch=True)
    users,    _ = query("SELECT COUNT(*) AS n FROM Users", fetch=True)
    suspects, _ = query("SELECT COUNT(*) AS n FROM Suspects", fetch=True)
    firs,     _ = query("SELECT COUNT(*) AS n FROM Fir_Reports", fetch=True)
    by_status, _ = query("SELECT Status, COUNT(*) AS cnt FROM Crimes GROUP BY Status", fetch=True)
    by_type,   _ = query("SELECT Crime_Type, COUNT(*) AS cnt FROM Crimes GROUP BY Crime_Type ORDER BY cnt DESC LIMIT 5", fetch=True)
    wanted,    _ = query("SELECT COUNT(*) AS n FROM Suspects WHERE Status='Wanted'", fetch=True)
    alerts,    _ = query("SELECT COUNT(*) AS n FROM Emergency_Alerts", fetch=True)
    return ok({
        "total_crimes":   crimes[0]["n"]   if crimes   else 0,
        "total_users":    users[0]["n"]    if users    else 0,
        "total_suspects": suspects[0]["n"] if suspects else 0,
        "total_firs":     firs[0]["n"]     if firs     else 0,
        "wanted_suspects":wanted[0]["n"]   if wanted   else 0,
        "total_alerts":   alerts[0]["n"]   if alerts   else 0,
        "by_status": by_status or [],
        "by_type":   by_type   or [],
    })

@app.route("/")
def index():
    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True, port=5000)
