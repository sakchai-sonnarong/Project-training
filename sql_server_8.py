import pyodbc
import hashlib
import pandas as pd
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

# ==========================================
# หมวดที่ 4: บันทึก แก้ไข ลบ ดึงประวัติ และสรุปผลการประเมิน
# ==========================================
def get_in_progress_evaluations() -> pd.DataFrame:
    """ดึงรายการประเมินที่ยังอยู่ระหว่างสอบ (สถานะ 'กำลังประเมิน') ของทุกคน เพื่อให้ User อื่นมารับช่วงต่อได้"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT 
            e.eval_id,
            t.emp_id AS [รหัสพนักงาน],
            t.full_name AS [ชื่อ-นามสกุล],
            t.department AS [แผนก],
            vt.vehicle_name AS [ประเภทรถ],
            e.total_score AS [คะแนนล่าสุด],
            ISNULL(u.username, N'-') AS [ผู้บันทึกล่าสุด],
            FORMAT(e.eval_date, 'yyyy-MM-dd HH:mm') AS [อัปเดตล่าสุด]
        FROM Evaluations e
        INNER JOIN Trainees t ON e.emp_id = t.emp_id
        INNER JOIN VehicleTypes vt ON e.vehicle_type_id = vt.vehicle_type_id
        LEFT JOIN Users u ON e.evaluator_user_id = u.user_id
        WHERE e.status = N'กำลังประเมิน'
        ORDER BY e.eval_date DESC
        """,
        conn
    )
    conn.close()
    return df


def get_evaluations_by_emp_id(emp_id: str, vehicle_type_id: int) -> pd.DataFrame:
    """ดึงประวัติใบประเมินเดิมของพนักงานคนนั้นทั้งหมด ไม่จำกัดผู้ประเมิน (เรียงเอา 'กำลังประเมิน' ขึ้นก่อน)"""
    conn = get_connection()
    df = pd.read_sql_query(
        """
        SELECT 
            e.eval_id,
            e.total_score,
            ISNULL(e.status, N'เสร็จสิ้น') AS status,
            ISNULL(e.remark, N'') AS remark,
            ISNULL(u.username, N'-') AS evaluator_name,
            FORMAT(e.eval_date, 'yyyy-MM-dd HH:mm') AS eval_date_str
        FROM Evaluations e
        LEFT JOIN Users u ON e.evaluator_user_id = u.user_id
        WHERE e.emp_id = ? AND e.vehicle_type_id = ?
        ORDER BY CASE WHEN e.status = N'กำลังประเมิน' THEN 0 ELSE 1 END, e.eval_date DESC
        """,
        conn,
        params=[emp_id, int(vehicle_type_id)]
    )
    conn.close()
    return df


def get_evaluation_mistakes_map(eval_id: int) -> dict:
    """ดึงจำนวนครั้งที่ทำผิดเดิมของใบประเมิน คืนค่าเป็น dict {criteria_id: mistake_count}"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT criteria_id, mistake_count FROM EvaluationMistakes WHERE eval_id = ?",
        (int(eval_id),)
    )
    result = {int(row[0]): int(row[1]) for row in cursor.fetchall()}
    conn.close()
    return result


def save_evaluation(
    emp_id: str,
    vehicle_type_id: int,
    evaluator_user_id: int,
    total_deducted: int,
    total_score: int,
    remark: str,
    status: str,
    topic_scores_list: list,
    mistakes_list: list
) -> int:
    """สร้างใบประเมินใหม่และบันทึกข้อมูลลง 3 ตารางภายใน Transaction เดียว"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO Evaluations (
                emp_id, vehicle_type_id, evaluator_user_id,
                total_deducted, total_score, remark, status
            )
            OUTPUT INSERTED.eval_id
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                emp_id,
                int(vehicle_type_id),
                int(evaluator_user_id) if evaluator_user_id else None,
                int(total_deducted),
                int(total_score),
                remark.strip() if remark and remark.strip() else None,
                status
            )
        )
        eval_id = int(cursor.fetchone()[0])

        for ts in topic_scores_list:
            cursor.execute(
                """
                INSERT INTO EvaluationTopicScores (eval_id, topic_id, topic_deducted, topic_score)
                VALUES (?, ?, ?, ?)
                """,
                (eval_id, int(ts["topic_id"]), int(ts["topic_deducted"]), int(ts["topic_score"]))
            )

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
        return eval_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def update_evaluation(
    eval_id: int,
    evaluator_user_id: int,
    total_deducted: int,
    total_score: int,
    remark: str,
    status: str,
    topic_scores_list: list,
    mistakes_list: list
):
    """อัปเดตใบประเมินเดิม (กรณีกลับมาสอบต่อหรือแก้ไขคะแนน) ภายใน Transaction เดียว"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # 1. อัปเดตหัวใบประเมิน
        cursor.execute(
            """
            UPDATE Evaluations
            SET evaluator_user_id = ?,
                total_deducted = ?,
                total_score = ?,
                remark = ?,
                status = ?,
                eval_date = GETDATE()
            WHERE eval_id = ?
            """,
            (
                int(evaluator_user_id) if evaluator_user_id else None,
                int(total_deducted),
                int(total_score),
                remark.strip() if remark and remark.strip() else None,
                status,
                int(eval_id)
            )
        )

        # 2. ล้างคะแนนข้อหลักและข้อผิดพลาดเดิมของใบประเมินนี้ แล้วบันทึกชุดใหม่เข้าไป
        cursor.execute("DELETE FROM EvaluationTopicScores WHERE eval_id = ?", (int(eval_id),))
        cursor.execute("DELETE FROM EvaluationMistakes WHERE eval_id = ?", (int(eval_id),))

        for ts in topic_scores_list:
            cursor.execute(
                """
                INSERT INTO EvaluationTopicScores (eval_id, topic_id, topic_deducted, topic_score)
                VALUES (?, ?, ?, ?)
                """,
                (int(eval_id), int(ts["topic_id"]), int(ts["topic_deducted"]), int(ts["topic_score"]))
            )

        for mk in mistakes_list:
            if mk["mistake_count"] > 0:
                cursor.execute(
                    """
                    INSERT INTO EvaluationMistakes (eval_id, criteria_id, mistake_count, deducted_points)
                    VALUES (?, ?, ?, ?)
                    """,
                    (int(eval_id), int(mk["criteria_id"]), int(mk["mistake_count"]), int(mk["deducted_points"]))
                )

        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def delete_evaluation(eval_id: int):
    """ลบใบประเมินตาม eval_id (ข้อมูลใน EvaluationTopicScores และ EvaluationMistakes จะถูกลบอัตโนมัติตาม ON DELETE CASCADE)"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM Evaluations WHERE eval_id = ?", (int(eval_id),))
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def get_evaluation_summary(vehicle_type_id: int) -> pd.DataFrame:
    """ดึงข้อมูลสรุปคะแนนรายบุคคลแยกตามข้อหลัก พร้อมสถานะ รายละเอียดข้อผิดพลาด และผู้ประเมิน"""
    conn = get_connection()
    query = """
        SELECT 
            e.eval_id,
            t.emp_id AS [รหัสพนักงาน],
            t.full_name AS [ชื่อ-นามสกุล],
            t.department AS [แผนก],
            ISNULL(e.status, N'เสร็จสิ้น') AS [สถานะ],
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
