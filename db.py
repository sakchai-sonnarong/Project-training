import pyodbc
import hashlib
import pandas as pd
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

# ==========================================
# ตั้งค่าการเชื่อมต่อ SQL Server
# ==========================================
DB_CONFIG = {
    "driver": "{ODBC Driver 17 for SQL Server}",
    "server": "localhost\\SQLEXPRESS",  # แก้เป็นชื่อ Server หรือ IP ของ SQL Server
    "database": "TrainingDB",
    "uid": "sa",                        # ชื่อผู้ใช้ SQL Server
    "pwd": "YourPassword123"            # รหัสผ่าน SQL Server
}

def get_connection():
    """สร้างการเชื่อมต่อกับ SQL Server"""
    conn_str = (
        f"DRIVER={DB_CONFIG['driver']};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"UID={DB_CONFIG['uid']};"
        f"PWD={DB_CONFIG['pwd']};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

# ==========================================
# ฟังก์ชันจัดการผู้ใช้งาน (Users)
# ==========================================
def init_admin():
    """สร้างบัญชี admin เริ่มต้น (admin / 1234) หากยังไม่มีผู้ใช้"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM Users")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO Users (username, password_hash) VALUES (?, ?)",
            ("admin", hash_password("1234"))
        )
        conn.commit()
    conn.close()

def verify_user(username: str, password: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT username FROM Users WHERE username = ? AND password_hash = ?",
        (username, hash_password(password))
    )
    user = cursor.fetchone()
    conn.close()
    return user is not None

def register_user(username: str, password: str) -> bool:
    conn = get_connection()
    try:
        conn.cursor().execute(
            "INSERT INTO Users (username, password_hash) VALUES (?, ?)",
            (username.strip(), hash_password(password))
        )
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        return False
    finally:
        conn.close()

# ==========================================
# ฟังก์ชันจัดการผู้เข้าอบรม (Trainees)
# ==========================================
def get_all_trainees() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM Trainees ORDER BY emp_id", conn)
    conn.close()
    return df

def add_trainee(emp_id: str, full_name: str, department: str, emp_type: str, vehicle_type: str) -> bool:
    conn = get_connection()
    try:
        conn.cursor().execute(
            """
            INSERT INTO Trainees (emp_id, full_name, department, emp_type, vehicle_type)
            VALUES (?, ?, ?, ?, ?)
            """,
            (emp_id.strip(), full_name.strip(), department.strip(), emp_type, vehicle_type)
        )
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        return False
    finally:
        conn.close()

def update_trainee(emp_id: str, full_name: str, department: str, emp_type: str, vehicle_type: str):
    conn = get_connection()
    conn.cursor().execute(
        """
        UPDATE Trainees
        SET full_name = ?, department = ?, emp_type = ?, vehicle_type = ?
        WHERE emp_id = ?
        """,
        (full_name.strip(), department.strip(), emp_type, vehicle_type, emp_id)
    )
    conn.commit()
    conn.close()

def delete_trainee(emp_id: str):
    conn = get_connection()
    conn.cursor().execute("DELETE FROM Trainees WHERE emp_id = ?", (emp_id,))
    conn.commit()
    conn.close()

# ==========================================
# ฟังก์ชันจัดการเกณฑ์การประเมินและผลการประเมิน
# ==========================================
def get_vehicle_types() -> list:
    conn = get_connection()
    df = pd.read_sql_query("SELECT DISTINCT vehicle_type FROM EvaluationCriteria ORDER BY vehicle_type", conn)
    conn.close()
    return df["vehicle_type"].tolist()

def get_criteria_by_vehicle(vehicle_type: str) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM EvaluationCriteria WHERE vehicle_type = ? ORDER BY main_topic, criteria_id",
        conn, params=[vehicle_type]
    )
    conn.close()
    return df

def save_evaluation(emp_id: str, vehicle_type: str, total_score: int, topic_results: dict):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO Evaluations (emp_id, vehicle_type, total_score)
            OUTPUT INSERTED.eval_id
            VALUES (?, ?, ?)
            """,
            (emp_id, vehicle_type, total_score)
        )
        eval_id = cursor.fetchone()[0]

        for topic, res in topic_results.items():
            cursor.execute(
                """
                INSERT INTO EvaluationDetails (eval_id, main_topic, topic_score, deducted_items)
                VALUES (?, ?, ?, ?)
                """,
                (eval_id, topic, res["score"], res["deducted_items"])
            )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_evaluation_summary(vehicle_type: str) -> pd.DataFrame:
    conn = get_connection()
    query = """
        SELECT 
            e.eval_id,
            t.emp_id AS 'รหัสพนักงาน',
            t.full_name AS 'ชื่อ-นามสกุล',
            t.department AS 'แผนก',
            d.main_topic,
            d.topic_score,
            e.total_score,
            FORMAT(e.eval_date, 'yyyy-MM-dd HH:mm') AS 'วันที่ประเมิน'
        FROM Evaluations e
        INNER JOIN Trainees t ON e.emp_id = t.emp_id
        INNER JOIN EvaluationDetails d ON e.eval_id = d.eval_id
        WHERE e.vehicle_type = ?
        ORDER BY e.eval_date DESC
    """
    df = pd.read_sql_query(query, conn, params=[vehicle_type])
    conn.close()
    return df
