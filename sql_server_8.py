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
    """เข้ารหัสผ่านด้วย SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()


# ==========================================
# หมวดที่ 1: จัดการผู้ใช้งาน (Users)
# ==========================================
def init_admin():
    """สร้างบัญชี admin เริ่มต้น (admin / 1234) หากยังไม่มีผู้ใช้ในตาราง Users"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM Users")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO Users (username, password_hash, role) VALUES (?, ?, ?)",
            ("admin", hash_password("1234"), "Admin")
        )
        conn.commit()
    conn.close()


def verify_user(username: str, password: str):
    """ตรวจสอบการเข้าสู่ระบบ คืนค่า dict ของผู้ใช้หากถูกต้อง"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT user_id, username, role FROM Users WHERE username = ? AND password_hash = ?",
        (username.strip(), hash_password(password))
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"user_id": row[0], "username": row[1], "role": row[2]}
    return None


def register_user(username: str, password: str, role: str = "Evaluator") -> bool:
    """สมัครผู้ใช้งานใหม่"""
    conn = get_connection()
    try:
        conn.cursor().execute(
            "INSERT INTO Users (username, password_hash, role) VALUES (?, ?, ?)",
            (username.strip(), hash_password(password), role)
        )
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        return False
    finally:
        conn.close()


# ==========================================
# หมวดที่ 2: ประเภทรถและผู้เข้าอบรม (VehicleTypes & Trainees)
# ==========================================
def get_vehicle_types() -> pd.DataFrame:
    """ดึงรายการประเภทรถที่เปิดใช้งานทั้งหมด"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT vehicle_type_id, vehicle_name, max_total_score
        FROM VehicleTypes
        WHERE is_active = 1
        ORDER BY vehicle_type_id
        """,
        conn
    )
    conn.close()
    return df


def get_all_trainees() -> pd.DataFrame:
    """ดึงรายชื่อผู้เข้าอบรมทั้งหมดพร้อมชื่อประเภทรถ"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT 
            t.emp_id,
            t.full_name,
            t.department,
            t.emp_type,
            t.vehicle_type_id,
            vt.vehicle_name,
            vt.max_total_score
        FROM Trainees t
        INNER JOIN VehicleTypes vt ON t.vehicle_type_id = vt.vehicle_type_id
        ORDER BY t.emp_id
        """,
        conn
    )
    conn.close()
    return df


def add_trainee(emp_id: str, full_name: str, department: str, emp_type: str, vehicle_type_id: int) -> bool:
    """เพิ่มรายชื่อผู้เข้าอบรมใหม่"""
    conn = get_connection()
    try:
        conn.cursor().execute(
            """
            INSERT INTO Trainees (emp_id, full_name, department, emp_type, vehicle_type_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (emp_id.strip(), full_name.strip(), department.strip(), emp_type, int(vehicle_type_id))
        )
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        return False
    finally:
        conn.close()


def update_trainee(emp_id: str, full_name: str, department: str, emp_type: str, vehicle_type_id: int):
    """แก้ไขข้อมูลผู้เข้าอบรมพร้อมอัปเดตเวลาแก้ไขล่าสุด"""
    conn = get_connection()
    conn.cursor().execute(
        """
        UPDATE Trainees
        SET full_name = ?,
            department = ?,
            emp_type = ?,
            vehicle_type_id = ?,
            updated_at = GETDATE()
        WHERE emp_id = ?
        """,
        (full_name.strip(), department.strip(), emp_type, int(vehicle_type_id), emp_id)
    )
    conn.commit()
    conn.close()


def delete_trainee(emp_id: str):
    """ลบรายชื่อผู้เข้าอบรม (ผลประเมินที่ผูกอยู่จะถูกลบอัตโนมัติตาม ON DELETE CASCADE)"""
    conn = get_connection()
    conn.cursor().execute("DELETE FROM Trainees WHERE emp_id = ?", (emp_id,))
    conn.commit()
    conn.close()


# ==========================================
# หมวดที่ 3: เกณฑ์การประเมิน (MainTopics & SubCriteria)
# ==========================================
def get_criteria_by_vehicle_id(vehicle_type_id: int) -> pd.DataFrame:
    """ดึงหัวข้อหลักและรายการย่อยสำหรับตัดคะแนนตามประเภทรถ"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT 
            mt.topic_id,
            mt.topic_order,
            mt.topic_name,
            mt.max_topic_score,
            sc.criteria_id,
            sc.criteria_name,
            sc.deduct_per_time
        FROM MainTopics mt
        INNER JOIN SubCriteria sc ON mt.topic_id = sc.topic_id
        WHERE mt.vehicle_type_id = ? AND sc.is_active = 1
        ORDER BY mt.topic_order, sc.criteria_id
        """,
        conn,
        params=[int(vehicle_type_id)]
    )
    conn.close()
    return df


# ==========================================
# หมวดที่ 3.1: เพิ่ม / แก้ไข / ลบ ประเภทรถ หัวข้อหลัก และรายการตัดคะแนนย่อย
# ==========================================
def get_all_vehicle_types_admin() -> pd.DataFrame:
    """ดึงประเภทรถทั้งหมด (รวมทั้งที่เปิดและปิดใช้งาน) สำหรับหน้าจัดการ"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT vehicle_type_id, vehicle_name, max_total_score, is_active
        FROM VehicleTypes
        ORDER BY vehicle_type_id
        """,
        conn
    )
    conn.close()
    return df


def add_vehicle_type(vehicle_name: str, max_total_score: int = 20) -> bool:
    """เพิ่มประเภทรถใหม่"""
    conn = get_connection()
    try:
        conn.cursor().execute(
            "INSERT INTO VehicleTypes (vehicle_name, max_total_score, is_active) VALUES (?, ?, 1)",
            (vehicle_name.strip(), int(max_total_score))
        )
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        return False
    finally:
        conn.close()


def update_vehicle_type(vehicle_type_id: int, vehicle_name: str, max_total_score: int, is_active: bool) -> bool:
    """แก้ไขข้อมูลประเภทรถ หรือเปิด/ปิดสถานะการใช้งาน"""
    conn = get_connection()
    try:
        conn.cursor().execute(
            """
            UPDATE VehicleTypes
            SET vehicle_name = ?, max_total_score = ?, is_active = ?
            WHERE vehicle_type_id = ?
            """,
            (vehicle_name.strip(), int(max_total_score), 1 if is_active else 0, int(vehicle_type_id))
        )
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        return False
    finally:
        conn.close()


def get_topics_by_vehicle_id(vehicle_type_id: int) -> pd.DataFrame:
    """ดึงหัวข้อหลักทั้งหมดของประเภทรถที่เลือก"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT topic_id, vehicle_type_id, topic_order, topic_name, max_topic_score
        FROM MainTopics
        WHERE vehicle_type_id = ?
        ORDER BY topic_order, topic_id
        """,
        conn,
        params=[int(vehicle_type_id)]
    )
    conn.close()
    return df


def add_main_topic(vehicle_type_id: int, topic_order: int, topic_name: str, max_topic_score: int):
    """เพิ่มหัวข้อหลักใหม่ให้ประเภทรถ"""
    conn = get_connection()
    conn.cursor().execute(
        """
        INSERT INTO MainTopics (vehicle_type_id, topic_order, topic_name, max_topic_score)
        VALUES (?, ?, ?, ?)
        """,
        (int(vehicle_type_id), int(topic_order), topic_name.strip(), int(max_topic_score))
    )
    conn.commit()
    conn.close()


def update_main_topic(topic_id: int, topic_order: int, topic_name: str, max_topic_score: int):
    """แก้ไขหัวข้อหลัก"""
    conn = get_connection()
    conn.cursor().execute(
        """
        UPDATE MainTopics
        SET topic_order = ?, topic_name = ?, max_topic_score = ?
        WHERE topic_id = ?
        """,
        (int(topic_order), topic_name.strip(), int(max_topic_score), int(topic_id))
    )
    conn.commit()
    conn.close()


def delete_main_topic(topic_id: int) -> bool:
    """ลบหัวข้อหลัก (คืนค่า False หากหัวข้อนี้มีประวัติการประเมินผูกอยู่แล้ว)"""
    conn = get_connection()
    try:
        conn.cursor().execute("DELETE FROM MainTopics WHERE topic_id = ?", (int(topic_id),))
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        conn.rollback()
        return False
    finally:
        conn.close()


def get_sub_criteria_by_topic_id(topic_id: int) -> pd.DataFrame:
    """ดึงรายการตัดคะแนนย่อยทั้งหมดของหัวข้อหลักที่เลือก"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT criteria_id, topic_id, criteria_name, deduct_per_time, is_active
        FROM SubCriteria
        WHERE topic_id = ?
        ORDER BY criteria_id
        """,
        conn,
        params=[int(topic_id)]
    )
    conn.close()
    return df


def add_sub_criteria(topic_id: int, criteria_name: str, deduct_per_time: int):
    """เพิ่มรายการตัดคะแนนย่อย"""
    conn = get_connection()
    conn.cursor().execute(
        """
        INSERT INTO SubCriteria (topic_id, criteria_name, deduct_per_time, is_active)
        VALUES (?, ?, ?, 1)
        """,
        (int(topic_id), criteria_name.strip(), int(deduct_per_time))
    )
    conn.commit()
    conn.close()


def update_sub_criteria(criteria_id: int, criteria_name: str, deduct_per_time: int, is_active: bool):
    """แก้ไขรายการตัดคะแนนย่อย หรือเปิด/ปิดใช้งาน"""
    conn = get_connection()
    conn.cursor().execute(
        """
        UPDATE SubCriteria
        SET criteria_name = ?, deduct_per_time = ?, is_active = ?
        WHERE criteria_id = ?
        """,
        (criteria_name.strip(), int(deduct_per_time), 1 if is_active else 0, int(criteria_id))
    )
    conn.commit()
    conn.close()


def delete_sub_criteria(criteria_id: int) -> bool:
    """ลบรายการตัดคะแนนย่อย (คืนค่า False หากเคยถูกใช้บันทึกประวัติการประเมินแล้ว)"""
    conn = get_connection()
    try:
        conn.cursor().execute("DELETE FROM SubCriteria WHERE criteria_id = ?", (int(criteria_id),))
        conn.commit()
        return True
    except pyodbc.IntegrityError:
        conn.rollback()
        return False
    finally:
        conn.close()


# ==========================================
# หมวดที่ 4: บันทึกและสรุปผลการประเมิน (Evaluations, TopicScores, Mistakes)
# ==========================================
def save_evaluation(
    emp_id: str,
    vehicle_type_id: int,
    evaluator_user_id: int,
    total_deducted: int,
    total_score: int,
    remark: str,
    topic_scores_list: list,
    mistakes_list: list
):
    """
    บันทึกผลการประเมินลง 3 ตารางพร้อมกันภายใน Transaction เดียว:
    1. Evaluations (หัวใบประเมิน)
    2. EvaluationTopicScores (คะแนนแยกตามข้อหลัก)
    3. EvaluationMistakes (จำนวนครั้งที่ทำผิดในแต่ละข้อย่อย)
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # 1. บันทึกหัวใบประเมินและดึง eval_id
        cursor.execute(
            """
            INSERT INTO Evaluations (
                emp_id, vehicle_type_id, evaluator_user_id,
                total_deducted, total_score, remark
            )
            OUTPUT INSERTED.eval_id
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                emp_id,
                int(vehicle_type_id),
                int(evaluator_user_id) if evaluator_user_id else None,
                int(total_deducted),
                int(total_score),
                remark.strip() if remark and remark.strip() else None
            )
        )
        eval_id = cursor.fetchone()[0]

        # 2. บันทึกคะแนนแยกตามข้อหลัก
        for ts in topic_scores_list:
            cursor.execute(
                """
                INSERT INTO EvaluationTopicScores (eval_id, topic_id, topic_deducted, topic_score)
                VALUES (?, ?, ?, ?)
                """,
                (eval_id, int(ts["topic_id"]), int(ts["topic_deducted"]), int(ts["topic_score"]))
            )

        # 3. บันทึกจำนวนครั้งที่ทำผิดรายข้อย่อย (เฉพาะข้อที่ผิดมากกว่า 0 ครั้ง)
        for mk in mistakes_list:
            if mk["mistake_count"] > 0:
                cursor.execute(
                    """
                    INSERT INTO EvaluationMistakes (eval_id, criteria_id, mistake_count, deducted_points)
                    VALUES (?, ?, ?, ?)
                    """,
                    (eval_id, int(mk["criteria_id"]), int(mk["mistake_count"]), int(mk["deducted_points"]))
                )

        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def get_evaluation_summary(vehicle_type_id: int) -> pd.DataFrame:
    """ดึงข้อมูลสรุปคะแนนรายบุคคลแยกตามข้อหลัก พร้อมรายละเอียดข้อผิดพลาดและผู้ประเมิน"""
    conn = get_connection()
    query = """
        SELECT 
            e.eval_id,
            t.emp_id AS [รหัสพนักงาน],
            t.full_name AS [ชื่อ-นามสกุล],
            t.department AS [แผนก],
            mt.topic_order,
            mt.topic_name,
            ets.topic_score,
            e.total_score,
            vt.max_total_score,
            ISNULL((
                SELECT STRING_AGG(
                    CONCAT(sc.criteria_name, N' (ผิด ', em.mistake_count, N' ครั้ง, -', em.deducted_points, N' คะแนน)'),
                    N', '
                )
                FROM EvaluationMistakes em
                INNER JOIN SubCriteria sc ON em.criteria_id = sc.criteria_id
                WHERE em.eval_id = e.eval_id
            ), N'ไม่มีข้อผิดพลาด') AS [รายละเอียดข้อผิดพลาด],
            ISNULL(e.remark, N'-') AS [หมายเหตุ],
            ISNULL(u.username, N'-') AS [ผู้ประเมิน],
            FORMAT(e.eval_date, 'yyyy-MM-dd HH:mm') AS [วันที่ประเมิน]
        FROM Evaluations e
        INNER JOIN Trainees t ON e.emp_id = t.emp_id
        INNER JOIN VehicleTypes vt ON e.vehicle_type_id = vt.vehicle_type_id
        INNER JOIN EvaluationTopicScores ets ON e.eval_id = ets.eval_id
        INNER JOIN MainTopics mt ON ets.topic_id = mt.topic_id
        LEFT JOIN Users u ON e.evaluator_user_id = u.user_id
        WHERE e.vehicle_type_id = ?
        ORDER BY e.eval_date DESC, mt.topic_order
    """
    df = pd.read_sql_query(query, conn, params=[int(vehicle_type_id)])
    conn.close()
    return df