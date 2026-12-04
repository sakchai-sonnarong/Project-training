import streamlit as st
import db  # นำเข้าไฟล์เชื่อมต่อฐานข้อมูล

st.set_page_config(page_title="ระบบประเมินผลการอบรมขับขี่ (SQL Server)", layout="wide")

# ตรวจสอบการเชื่อมต่อ อัปเดตคอลัมน์ status และสร้างบัญชี admin เริ่มต้น
try:
    db.init_admin()
except Exception as e:
    st.error(f"ไม่สามารถเชื่อมต่อ SQL Server ได้ กรุณาตรวจสอบไฟล์ db.py: {e}")
    st.stop()

# ==========================================
# ส่วนที่ 1: ระบบ Session และหน้า Login / Register
# ==========================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "username" not in st.session_state:
    st.session_state.username = ""
if "role" not in st.session_state:
    st.session_state.role = ""
if "eval_flash_msg" not in st.session_state:
    st.session_state.eval_flash_msg = ""


def show_login_page():
    st.title("🔐 เข้าสู่ระบบประเมินผลการอบรม")
    tab1, tab2 = st.tabs(["เข้าสู่ระบบ (Login)", "สมัครผู้ใช้งานใหม่ (Register)"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("ชื่อผู้ใช้งาน (Username)", placeholder="admin")
            password = st.text_input("รหัสผ่าน (Password)", type="password", placeholder="1234")
            if st.form_submit_button("เข้าสู่ระบบ", use_container_width=True):
                user = db.verify_user(username, password)
                if user:
                    st.session_state.logged_in = True
                    st.session_state.user_id = user["user_id"]
                    st.session_state.username = user["username"]
                    st.session_state.role = user["role"]
                    st.rerun()
                else:
                    st.error("ชื่อผู้ใช้งานหรือรหัสผ่านไม่ถูกต้อง")

    with tab2:
        with st.form("register_form"):
            new_user = st.text_input("ตั้งชื่อผู้ใช้งานใหม่")
            new_pass = st.text_input("ตั้งรหัสผ่านใหม่", type="password")
            confirm_pass = st.text_input("ยืนยันรหัสผ่าน", type="password")
            if st.form_submit_button("สร้างบัญชี", use_container_width=True):
                if not new_user or not new_pass:
                    st.warning("กรุณากรอกข้อมูลให้ครบถ้วน")
                elif new_pass != confirm_pass:
                    st.error("รหัสผ่านไม่ตรงกัน")
                elif db.register_user(new_user, new_pass):
                    st.success("สร้างบัญชีสำเร็จ! กรุณาเข้าสู่ระบบ")
                else:
                    st.error("ชื่อผู้ใช้งานนี้มีอยู่ในระบบแล้ว")


# ==========================================
# ส่วนที่ 2: หน้าจัดการรายชื่อผู้เข้าอบรม
# ==========================================
def show_trainee_management():
    st.header("👥 จัดการรายชื่อผู้เข้าอบรม")

    df_vehicles = db.get_vehicle_types()
    if df_vehicles.empty:
        st.error("ไม่พบข้อมูลประเภทรถในตาราง VehicleTypes กรุณาเพิ่มข้อมูลในเมนูจัดการประเภทรถก่อน")
        return

    vehicle_map = dict(zip(df_vehicles["vehicle_name"], df_vehicles["vehicle_type_id"]))
    vehicle_names = list(vehicle_map.keys())
    emp_types = ["พนักงานประจำ", "พนักงานสัญญาจ้าง (Subcontract)", "พนักงานทดลองงาน"]

    tab_add, tab_edit = st.tabs(["➕ เพิ่มรายชื่อใหม่", "✏️ แก้ไข / ลบรายชื่อ"])

    # --- แท็บเพิ่มรายชื่อ ---
    with tab_add:
        with st.form("add_trainee_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                emp_id = st.text_input("รหัสพนักงาน *")
                full_name = st.text_input("ชื่อ-นามสกุล *")
                department = st.text_input("แผนก *")
            with col2:
                emp_type = st.selectbox("ประเภทพนักงาน *", emp_types)
                vehicle_name = st.selectbox("ประเภทรถที่เข้าอบรม *", vehicle_names)

            if st.form_submit_button("บันทึกข้อมูลผู้เข้าอบรม"):
                if not emp_id or not full_name or not department:
                    st.warning("กรุณากรอกข้อมูลที่มีเครื่องหมาย * ให้ครบถ้วน")
                elif db.add_trainee(emp_id, full_name, department, emp_type, vehicle_map[vehicle_name]):
                    st.success(f"เพิ่มข้อมูล {full_name} ({emp_id}) เรียบร้อยแล้ว")
                else:
                    st.error("รหัสพนักงานนี้มีอยู่ในระบบแล้ว")

    # --- แท็บแก้ไข / ลบ ---
    with tab_edit:
        df_trainees = db.get_all_trainees()
        if df_trainees.empty:
            st.info("ยังไม่มีรายชื่อผู้เข้าอบรมในระบบ")
        else:
            options = [f"{r['emp_id']} - {r['full_name']}" for _, r in df_trainees.iterrows()]
            selected = st.selectbox("เลือกผู้เข้าอบรมที่ต้องการแก้ไขหรือลบ", options)
            sel_id = selected.split(" - ")[0]
            row = df_trainees[df_trainees["emp_id"] == sel_id].iloc[0]

            with st.form("edit_trainee_form"):
                st.text_input("รหัสพนักงาน (ไม่สามารถแก้ไขได้)", value=row["emp_id"], disabled=True)
                new_name = st.text_input("ชื่อ-นามสกุล", value=row["full_name"])
                new_dept = st.text_input("แผนก", value=row["department"])
                new_emp_type = st.selectbox(
                    "ประเภทพนักงาน",
                    emp_types,
                    index=emp_types.index(row["emp_type"]) if row["emp_type"] in emp_types else 0
                )
                new_vehicle_name = st.selectbox(
                    "ประเภทรถที่เข้าอบรม",
                    vehicle_names,
                    index=vehicle_names.index(row["vehicle_name"]) if row["vehicle_name"] in vehicle_names else 0
                )

                c1, c2 = st.columns(2)
                save_btn = c1.form_submit_button("💾 บันทึกการแก้ไข", use_container_width=True)
                del_btn = c2.form_submit_button("🗑️ ลบรายชื่อนี้", type="primary", use_container_width=True)

                if save_btn:
                    db.update_trainee(sel_id, new_name, new_dept, new_emp_type, vehicle_map[new_vehicle_name])
                    st.success("อัปเดตข้อมูลเรียบร้อยแล้ว")
                    st.rerun()

                if del_btn:
                    db.delete_trainee(sel_id)
                    st.warning(f"ลบข้อมูลรหัสพนักงาน {sel_id} เรียบร้อยแล้ว")
                    st.rerun()

    st.divider()
    st.subheader("📋 รายชื่อผู้เข้าอบรมทั้งหมด")
    df_all = db.get_all_trainees()
    if not df_all.empty:
        df_display = df_all[["emp_id", "full_name", "department", "emp_type", "vehicle_name"]].rename(columns={
            "emp_id": "รหัสพนักงาน",
            "full_name": "ชื่อ-นามสกุล",
            "department": "แผนก",
            "emp_type": "ประเภทพนักงาน",
            "vehicle_type": "ประเภทรถที่เข้าอบรม",
            "vehicle_name": "ประเภทรถที่เข้าอบรม"
        })
        st.dataframe(df_display, use_container_width=True, hide_index=True)
    else:
        st.info("ยังไม่มีข้อมูลผู้เข้าอบรม")


# ==========================================
# ส่วนที่ 3: หน้าประเมินรายบุคคล (รองรับบันทึกชั่วคราว / กลับมาสอบต่อ / แก้ไข)
# ==========================================
def show_evaluation_page():
    st.header("📝 ประเมินผลรายบุคคล")

    # แสดงข้อความแจ้งเตือนหลังบันทึกสำเร็จ
    if st.session_state.eval_flash_msg:
        st.success(st.session_state.eval_flash_msg)
        st.session_state.eval_flash_msg = ""

    # แสดงรายชื่อผู้ที่ยัง "กำลังประเมิน" ค้างอยู่ (ทุก User ที่ล็อกอินเห็นร่วมกันและมารับช่วงสอบต่อได้)
    df_pending = db.get_in_progress_evaluations()
    if not df_pending.empty:
        with st.expander(f"⏳ รายชื่อผู้ที่กำลังประเมินค้างไว้ ({len(df_pending)} รายการ) - ทุก User สามารถมารับช่วงสอบต่อได้", expanded=True):
            st.dataframe(
                df_pending.drop(columns=["eval_id"]),
                use_container_width=True,
                hide_index=True
            )

    df_trainees = db.get_all_trainees()
    if df_trainees.empty:
        st.warning("กรุณาเพิ่มรายชื่อผู้เข้าอบรมก่อนทำการประเมิน")
        return

    col_sel1, col_sel2 = st.columns(2)
    with col_sel1:
        trainee_options = [
            f"{r['emp_id']} - {r['full_name']} | {r['department']} ({r['vehicle_name']})"
            for _, r in df_trainees.iterrows()
        ]
        selected_str = st.selectbox("1. เลือกผู้เข้าอบรม", trainee_options)
        emp_id = selected_str.split(" - ")[0]
        trainee_row = df_trainees[df_trainees["emp_id"] == emp_id].iloc[0]

    vehicle_type_id = int(trainee_row["vehicle_type_id"])
    vehicle_name = trainee_row["vehicle_name"]
    max_total_score = int(trainee_row["max_total_score"])

    # ดึงประวัติใบประเมินเดิมของพนักงานคนนี้ (ถ้ามีใบที่ 'กำลังประเมิน' จะถูกจัดไว้ลำดับแรก)
    # ใส่รายการเดิมลงในตัวเลือก (ให้ 'กำลังประเมิน' ขึ้นก่อนเพื่อความสะดวกเวลาสลับคนหรือสลับ User กลับมาสอบต่อ)
    for _, erow in df_existing.iterrows():
        icon = "⏳ สอบต่อ" if erow["status"] == "กำลังประเมิน" else "✏️ แก้ไขผลเดิม"
        label = (
            f"{icon} | ใบประเมิน #{erow['eval_id']} ({erow['status']}) "
            f"- คะแนน {erow['total_score']}/{max_total_score} "
            f"[โดย: {erow['evaluator_name']} | {erow['eval_date_str']}]"
        )
        eval_mode_options.append(label)
        eval_mode_map[label] = {
            "eval_id": int(erow["eval_id"]),
            "status": erow["status"],
            "remark": erow["remark"],
            "evaluator_name": erow["evaluator_name"]
        }

    new_eval_label = "➕ เริ่มใบประเมินใหม่"
    eval_mode_options.append(new_eval_label)
    eval_mode_map[new_eval_label] = None

    # ถ้ามีใบที่กำลังประเมินค้างไว้ ให้เลือกใบนี้อัตโนมัติ แต่ถ้าไม่มีให้เลือก "เริ่มใบประเมินใหม่" เป็นค่าเริ่มต้น
    default_idx = 0 if (not df_existing.empty and df_existing.iloc[0]["status"] == "กำลังประเมิน") else len(eval_mode_options) - 1

    with col_sel2:
        selected_mode_label = st.selectbox(
            "2. เลือกรายการประเมิน (สอบต่อ / แก้ไข / เริ่มใหม่)",
            eval_mode_options,
            index=default_idx,
            key=f"eval_mode_sel_{emp_id}"
        )

    active_eval = eval_mode_map[selected_mode_label]
    active_eval_id = active_eval["eval_id"] if active_eval else None
    mode_key = f"edit_{active_eval_id}" if active_eval_id else "new"

    # โหลดจำนวนครั้งที่ทำผิดเดิมและหมายเหตุเดิม (กรณีสอบต่อหรือแก้ไข)
    saved_mistakes = db.get_evaluation_mistakes_map(active_eval_id) if active_eval_id else {}
    saved_remark = active_eval["remark"] if active_eval else ""

    if active_eval_id:
        st.warning(
            f"📌 กำลังเปิด **ใบประเมิน #{active_eval_id}** (สถานะปัจจุบัน: **{active_eval['status']}**) "
            f"| ผู้เข้าอบรม: **{trainee_row['full_name']}** ({vehicle_name}) "
            f"| ผู้บันทึกล่าสุด: **{active_eval['evaluator_name']}** "
            f"*(ผู้ใช้งานปัจจุบัน **{st.session_state.username}** สามารถทำต่อ แก้ไข หรือลบใบประเมินนี้ได้)*"
        )
    else:
        st.info(
            f"🆕 กำลังสร้างใบประเมินใหม่ | **ผู้เข้าอบรม:** {trainee_row['full_name']} | "
            f"**แผนก:** {trainee_row['department']} | **ประเภทรถ:** {vehicle_name}"
        )

    df_criteria = db.get_criteria_by_vehicle_id(vehicle_type_id)
    if df_criteria.empty:
        st.error(f"ไม่พบเกณฑ์การประเมินสำหรับรถประเภท: {vehicle_name}")
        return

    st.caption("ระบุจำนวนครั้งที่ผู้เข้าอบรมทำผิดพลาดในแต่ละรายการ สามารถบันทึกชั่วคราวไว้ก่อนเพื่อไปประเมินคนอื่นแล้วค่อยกลับมาทำต่อได้")

    topic_scores_list = []
    mistakes_list = []
    total_deducted = 0
    total_score = 0

    grouped = df_criteria.groupby(["topic_order", "topic_id", "topic_name", "max_topic_score"], sort=True)

    for (_, topic_id, topic_name, max_topic_score), group in grouped:
        st.subheader(f"{topic_name} (คะแนนเต็ม {int(max_topic_score)} คะแนน)")
        topic_deducted = 0

        for _, item in group.iterrows():
            col_text, col_count, col_sub = st.columns([5, 2, 2])
            crit_id = int(item["criteria_id"])
            points_per_time = int(item["deduct_per_time"])
            default_count = saved_mistakes.get(crit_id, 0)

            with col_text:
                st.markdown(f"**{item['criteria_name']}** *(หัก {points_per_time} คะแนน/ครั้ง)*")

            with col_count:
                mistake_count = st.number_input(
                    "จำนวนครั้ง",
                    min_value=0,
                    max_value=20,
                    value=default_count,
                    step=1,
                    key=f"cnt_{emp_id}_{mode_key}_{crit_id}",
                    label_visibility="collapsed"
                )

            item_deduct = mistake_count * points_per_time

            with col_sub:
                if item_deduct > 0:
                    st.markdown(f":red[**หัก -{item_deduct} คะแนน**]")
                else:
                    st.markdown(":gray[0 คะแนน]")

            if mistake_count > 0:
                topic_deducted += item_deduct
                mistakes_list.append({
                    "criteria_id": crit_id,
                    "mistake_count": int(mistake_count),
                    "deducted_points": int(item_deduct)
                })

        topic_score = max(0, int(max_topic_score) - topic_deducted)
        topic_scores_list.append({
            "topic_id": int(topic_id),
            "topic_name": topic_name,
            "topic_deducted": int(topic_deducted),
            "topic_score": int(topic_score)
        })
        total_deducted += topic_deducted
        total_score += topic_score

    st.divider()
    remark = st.text_input(
        "หมายเหตุเพิ่มเติม (เช่น บันทึกว่าสอบถึงข้อไหนแล้ว)",
        value=saved_remark,
        placeholder="เช่น สอบข้อ 1 เสร็จแล้ว รอสอบข้อ 2-3 ช่วงบ่าย",
        key=f"remark_{emp_id}_{mode_key}"
    )

    # แสดง Metric สรุปคะแนนเรียลไทม์
    cols = st.columns(len(topic_scores_list) + 1)
    for idx, ts in enumerate(topic_scores_list):
        cols[idx].metric(ts["topic_name"], f"{ts['topic_score']} คะแนน")
    cols[-1].metric("คะแนนรวมทั้งหมด", f"{total_score} / {max_total_score}")

    # ปุ่มบันทึก 2 แบบ: บันทึกชั่วคราว (ไว้กลับมาสอบต่อ) และ บันทึกเสร็จสิ้น
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        save_draft_btn = st.button(
            "⏳ บันทึกชั่วคราว (ไว้กลับมาสอบต่อภายหลัง)",
            use_container_width=True
        )
    with btn_col2:
        save_final_btn = st.button(
            "✅ บันทึกผลการประเมิน (เสร็จสิ้น)",
            type="primary",
            use_container_width=True
        )

    if save_draft_btn or save_final_btn:
        new_status = "กำลังประเมิน" if save_draft_btn else "เสร็จสิ้น"
        try:
            if active_eval_id:
                db.update_evaluation(
                    eval_id=active_eval_id,
                    evaluator_user_id=st.session_state.user_id,
                    total_deducted=total_deducted,
                    total_score=total_score,
                    remark=remark,
                    status=new_status,
                    topic_scores_list=topic_scores_list,
                    mistakes_list=mistakes_list
                )
                st.session_state.eval_flash_msg = (
                    f"อัปเดตใบประเมิน #{active_eval_id} ของ {trainee_row['full_name']} สำเร็จ "
                    f"(สถานะ: {new_status} | คะแนน {total_score}/{max_total_score})"
                )
            else:
                new_id = db.save_evaluation(
                    emp_id=emp_id,
                    vehicle_type_id=vehicle_type_id,
                    evaluator_user_id=st.session_state.user_id,
                    total_deducted=total_deducted,
                    total_score=total_score,
                    remark=remark,
                    status=new_status,
                    topic_scores_list=topic_scores_list,
                    mistakes_list=mistakes_list
                )
                st.session_state.eval_flash_msg = (
                    f"สร้างใบประเมิน #{new_id} ของ {trainee_row['full_name']} สำเร็จ "
                    f"(สถานะ: {new_status} | คะแนน {total_score}/{max_total_score})"
                )
            st.rerun()
        except Exception as e:
            st.error(f"เกิดข้อผิดพลาดในการบันทึก: {e}")

    # ส่วนลบใบประเมิน (แสดงเฉพาะเมื่อเลือกใบประเมินที่มีอยู่ในระบบแล้ว)
    if active_eval_id:
        st.divider()
        with st.expander(f"🗑️ ลบใบประเมิน #{active_eval_id} (คลิกเพื่อเปิดเมนูการลบ)"):
            st.caption("การลบใบประเมินจะลบทั้งคะแนนแยกข้อหลักและรายการข้อผิดพลาดของใบประเมินนี้ออกจากฐานข้อมูลอย่างถาวร")
            confirm_del = st.checkbox(
                f"ยืนยันการลบใบประเมิน #{active_eval_id} ของ {trainee_row['full_name']}",
                key=f"confirm_del_eval_{active_eval_id}"
            )
            if st.button(
                "🗑️ ยืนยันลบใบประเมินนี้ถาวร",
                type="primary",
                disabled=not confirm_del,
                key=f"btn_del_eval_{active_eval_id}"
            ):
                try:
                    db.delete_evaluation(active_eval_id)
                    st.session_state.eval_flash_msg = f"ลบใบประเมิน #{active_eval_id} ของ {trainee_row['full_name']} เรียบร้อยแล้ว"
                    st.rerun()
                except Exception as e:
                    st.error(f"เกิดข้อผิดพลาดในการลบใบประเมิน: {e}")


# ==========================================
# ส่วนที่ 4: หน้าสรุปคะแนนรายบุคคล
# ==========================================
def show_summary_page():
    st.header("📊 สรุปคะแนนการประเมินรายบุคคล")

    df_vehicles = db.get_vehicle_types()
    if df_vehicles.empty:
        st.info("ไม่พบข้อมูลประเภทรถ")
        return

    vehicle_map = dict(zip(df_vehicles["vehicle_name"], df_vehicles["vehicle_type_id"]))

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        selected_vehicle_name = st.selectbox("เลือกประเภทรถที่ต้องการดูสรุปคะแนน", list(vehicle_map.keys()))
    with col_f2:
        status_filter = st.selectbox("กรองตามสถานะการประเมิน", ["ทั้งหมด", "เสร็จสิ้น", "กำลังประเมิน"])

    selected_vehicle_id = vehicle_map[selected_vehicle_name]
    df = db.get_evaluation_summary(selected_vehicle_id)

    if df.empty:
        st.info(f"ยังไม่มีข้อมูลผลการประเมินสำหรับ {selected_vehicle_name}")
        return

    if status_filter != "ทั้งหมด":
        df = df[df["สถานะ"] == status_filter]
        if df.empty:
            st.info(f"ไม่พบข้อมูลที่มีสถานะ '{status_filter}'")
            return

    # เรียงลำดับชื่อหัวข้อหลักตาม topic_order
    topic_cols = (
        df[["topic_order", "topic_name"]]
        .drop_duplicates()
        .sort_values("topic_order")["topic_name"]
        .tolist()
    )

    pivot_df = df.pivot_table(
        index=[
            "eval_id", "รหัสพนักงาน", "ชื่อ-นามสกุล", "แผนก", "สถานะ",
            "total_score", "max_total_score", "รายละเอียดข้อผิดพลาด",
            "หมายเหตุ", "ผู้ประเมิน", "วันที่ประเมิน"
        ],
        columns="topic_name",
        values="topic_score",
        aggfunc="first"
    ).reset_index()

    pivot_df["คะแนนรวมทั้งหมด/20"] = pivot_df.apply(
        lambda r: f"{int(r['total_score'])} / {int(r['max_total_score'])}", axis=1
    )

    display_cols = (
        ["รหัสพนักงาน", "ชื่อ-นามสกุล", "แผนก", "สถานะ"]
        + topic_cols
        + ["คะแนนรวมทั้งหมด/20", "รายละเอียดข้อผิดพลาด", "หมายเหตุ", "ผู้ประเมิน", "วันที่ประเมิน"]
    )

    st.dataframe(pivot_df[display_cols], use_container_width=True, hide_index=True)

    csv_data = pivot_df[display_cols].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="📥 ดาวน์โหลดตารางสรุปคะแนน (CSV / Excel)",
        data=csv_data,
        file_name=f"summary_{selected_vehicle_name}.csv",
        mime="text/csv"
    )


# ==========================================
# ส่วนที่ 4.1: หน้าจัดการประเภทรถและเกณฑ์การประเมิน
# ==========================================
def show_criteria_management():
    st.header("⚙️ จัดการประเภทรถและเกณฑ์การประเมิน")

    tab_veh, tab_topic, tab_sub = st.tabs([
        "🚗 1. จัดการประเภทรถ",
        "📂 2. จัดการหัวข้อหลัก",
        "📌 3. จัดการรายการตัดคะแนนย่อย"
    ])

    # ------------------------------------------
    # แท็บที่ 1: จัดการประเภทรถ (VehicleTypes)
    # ------------------------------------------
    with tab_veh:
        col_add, col_edit = st.columns(2)

        with col_add:
            st.subheader("➕ เพิ่มประเภทรถใหม่")
            with st.form("add_vehicle_form", clear_on_submit=True):
                v_name = st.text_input("ชื่อประเภทรถ *", placeholder="เช่น รถบรรทุก 6 ล้อ, รถเครน")
                v_max = st.number_input("คะแนนเต็มรวม", min_value=1, max_value=100, value=20, step=1)
                if st.form_submit_button("บันทึกประเภทรถใหม่", use_container_width=True):
                    if not v_name.strip():
                        st.warning("กรุณากรอกชื่อประเภทรถ")
                    elif db.add_vehicle_type(v_name, v_max):
                        st.success(f"เพิ่มประเภทรถ '{v_name}' เรียบร้อยแล้ว")
                        st.rerun()
                    else:
                        st.error("ชื่อประเภทรถนี้มีอยู่ในระบบแล้ว")

        with col_edit:
            st.subheader("✏️ แก้ไข / เปิด-ปิดใช้งานประเภทรถ")
            df_veh_all = db.get_all_vehicle_types_admin()
            if df_veh_all.empty:
                st.info("ยังไม่มีข้อมูลประเภทรถ")
            else:
                veh_opts = {
                    f"{r['vehicle_name']} ({'เปิดใช้งาน' if r['is_active'] else 'ปิดใช้งาน'})": int(r["vehicle_type_id"])
                    for _, r in df_veh_all.iterrows()
                }
                sel_v_label = st.selectbox("เลือกประเภทรถที่ต้องการแก้ไข", list(veh_opts.keys()))
                sel_v_id = veh_opts[sel_v_label]
                v_row = df_veh_all[df_veh_all["vehicle_type_id"] == sel_v_id].iloc[0]

                with st.form("edit_vehicle_form"):
                    edit_v_name = st.text_input("ชื่อประเภทรถ", value=v_row["vehicle_name"])
                    edit_v_max = st.number_input("คะแนนเต็มรวม", min_value=1, max_value=100, value=int(v_row["max_total_score"]), step=1)
                    edit_v_active = st.checkbox("เปิดใช้งานประเภทรถนี้", value=bool(v_row["is_active"]))
                    if st.form_submit_button("💾 บันทึกการแก้ไขประเภทรถ", use_container_width=True):
                        if not edit_v_name.strip():
                            st.warning("กรุณากรอกชื่อประเภทรถ")
                        elif db.update_vehicle_type(sel_v_id, edit_v_name, edit_v_max, edit_v_active):
                            st.success("อัปเดตข้อมูลประเภทรถเรียบร้อยแล้ว")
                            st.rerun()
                        else:
                            st.error("ไม่สามารถอัปเดตได้ ชื่อประเภทรถอาจซ้ำกับที่มีอยู่")

        st.divider()
        df_veh_table = db.get_all_vehicle_types_admin()
        if not df_veh_table.empty:
            df_veh_display = df_veh_table.copy()
            df_veh_display["สถานะ"] = df_veh_display["is_active"].apply(lambda x: "✅ เปิดใช้งาน" if x else "⛔ ปิดใช้งาน")
            st.dataframe(
                df_veh_display[["vehicle_type_id", "vehicle_name", "max_total_score", "สถานะ"]].rename(columns={
                    "vehicle_type_id": "รหัส",
                    "vehicle_name": "ชื่อประเภทรถ",
                    "max_total_score": "คะแนนเต็มรวม"
                }),
                use_container_width=True,
                hide_index=True
            )

    # ------------------------------------------
    # แท็บที่ 2: จัดการหัวข้อหลัก (MainTopics)
    # ------------------------------------------
    with tab_topic:
        df_veh_active = db.get_all_vehicle_types_admin()
        if df_veh_active.empty:
            st.warning("กรุณาเพิ่มประเภทรถในแท็บที่ 1 ก่อน")
        else:
            veh_map = {r["vehicle_name"]: (int(r["vehicle_type_id"]), int(r["max_total_score"])) for _, r in df_veh_active.iterrows()}
            sel_veh_name = st.selectbox("เลือกประเภทรถสำหรับจัดการหัวข้อหลัก", list(veh_map.keys()), key="topic_veh_sel")
            sel_veh_id, veh_max_score = veh_map[sel_veh_name]

            df_topics = db.get_topics_by_vehicle_id(sel_veh_id)
            current_sum = int(df_topics["max_topic_score"].sum()) if not df_topics.empty else 0

            if current_sum == veh_max_score:
                st.success(f"ผลรวมคะแนนเต็มทุกหัวข้อหลัก: **{current_sum} / {veh_max_score} คะแนน** (ครบตามเกณฑ์)")
            else:
                st.warning(f"ผลรวมคะแนนเต็มทุกหัวข้อหลักปัจจุบันคือ **{current_sum} / {veh_max_score} คะแนน** กรุณาปรับให้ครบ {veh_max_score} คะแนน")

            col_t_add, col_t_edit = st.columns(2)
            with col_t_add:
                st.subheader("➕ เพิ่มหัวข้อหลักใหม่")
                next_order = int(df_topics["topic_order"].max()) + 1 if not df_topics.empty else 1
                with st.form("add_topic_form", clear_on_submit=True):
                    t_order = st.number_input("ลำดับข้อ", min_value=1, max_value=50, value=next_order, step=1)
                    t_name = st.text_input("ชื่อหัวข้อหลัก *", placeholder="เช่น 1. การตรวจเช็กก่อนขับ")
                    t_max = st.number_input("คะแนนเต็มของหัวข้อนี้", min_value=1, max_value=100, value=5, step=1)
                    if st.form_submit_button("เพิ่มหัวข้อหลัก", use_container_width=True):
                        if not t_name.strip():
                            st.warning("กรุณากรอกชื่อหัวข้อหลัก")
                        else:
                            db.add_main_topic(sel_veh_id, t_order, t_name, t_max)
                            st.success(f"เพิ่มหัวข้อ '{t_name}' เรียบร้อยแล้ว")
                            st.rerun()

            with col_t_edit:
                st.subheader("✏️ แก้ไข / ลบหัวข้อหลัก")
                if df_topics.empty:
                    st.info("ยังไม่มีหัวข้อหลักสำหรับประเภทรถนี้")
                else:
                    topic_opts = {f"ลำดับ {r['topic_order']}: {r['topic_name']}": int(r["topic_id"]) for _, r in df_topics.iterrows()}
                    sel_t_label = st.selectbox("เลือกหัวข้อหลัก", list(topic_opts.keys()))
                    sel_t_id = topic_opts[sel_t_label]
                    t_row = df_topics[df_topics["topic_id"] == sel_t_id].iloc[0]

                    with st.form("edit_topic_form"):
                        e_order = st.number_input("ลำดับข้อ", min_value=1, max_value=50, value=int(t_row["topic_order"]), step=1)
                        e_name = st.text_input("ชื่อหัวข้อหลัก", value=t_row["topic_name"])
                        e_max = st.number_input("คะแนนเต็มของหัวข้อนี้", min_value=1, max_value=100, value=int(t_row["max_topic_score"]), step=1)

                        b1, b2 = st.columns(2)
                        save_t = b1.form_submit_button("💾 บันทึกการแก้ไข", use_container_width=True)
                        del_t = b2.form_submit_button("🗑️ ลบหัวข้อนี้", type="primary", use_container_width=True)

                        if save_t:
                            db.update_main_topic(sel_t_id, e_order, e_name, e_max)
                            st.success("อัปเดตหัวข้อหลักเรียบร้อยแล้ว")
                            st.rerun()
                        if del_t:
                            if db.delete_main_topic(sel_t_id):
                                st.warning("ลบหัวข้อหลักเรียบร้อยแล้ว")
                                st.rerun()
                            else:
                                st.error("ไม่สามารถลบได้ เนื่องจากหัวข้อนี้มีประวัติการประเมินพนักงานผูกอยู่แล้ว")

            st.divider()
            if not df_topics.empty:
                st.dataframe(
                    df_topics[["topic_order", "topic_name", "max_topic_score"]].rename(columns={
                        "topic_order": "ลำดับ",
                        "topic_name": "ชื่อหัวข้อหลัก",
                        "max_topic_score": "คะแนนเต็ม"
                    }),
                    use_container_width=True,
                    hide_index=True
                )

    # ------------------------------------------
    # แท็บที่ 3: จัดการรายการตัดคะแนนย่อย (SubCriteria)
    # ------------------------------------------
    with tab_sub:
        df_veh_all = db.get_all_vehicle_types_admin()
        if df_veh_all.empty:
            st.warning("กรุณาเพิ่มประเภทรถในแท็บที่ 1 ก่อน")
        else:
            veh_map_sub = {r["vehicle_name"]: int(r["vehicle_type_id"]) for _, r in df_veh_all.iterrows()}
            c_sel1, c_sel2 = st.columns(2)
            with c_sel1:
                sel_v_sub = st.selectbox("เลือกประเภทรถ", list(veh_map_sub.keys()), key="sub_veh_sel")
                sel_v_sub_id = veh_map_sub[sel_v_sub]

            df_topics_sub = db.get_topics_by_vehicle_id(sel_v_sub_id)
            if df_topics_sub.empty:
                st.warning("ประเภทรถนี้ยังไม่มีหัวข้อหลัก กรุณาเพิ่มในแท็บที่ 2 ก่อน")
            else:
                topic_map_sub = {
                    f"{r['topic_name']} (เต็ม {r['max_topic_score']} คะแนน)": int(r["topic_id"])
                    for _, r in df_topics_sub.iterrows()
                }
                with c_sel2:
                    sel_t_sub = st.selectbox("เลือกหัวข้อหลัก", list(topic_map_sub.keys()), key="sub_topic_sel")
                    sel_t_sub_id = topic_map_sub[sel_t_sub]

                df_sub = db.get_sub_criteria_by_topic_id(sel_t_sub_id)
                col_s_add, col_s_edit = st.columns(2)

                with col_s_add:
                    st.subheader("➕ เพิ่มรายการตัดคะแนนย่อย")
                    with st.form("add_sub_form", clear_on_submit=True):
                        s_name = st.text_input("รายละเอียดข้อผิดพลาด *", placeholder="เช่น ไม่คาดเข็มขัดนิรภัยก่อนออกรถ")
                        s_deduct = st.number_input("คะแนนที่หักต่อ 1 ครั้ง", min_value=1, max_value=20, value=2, step=1)
                        if st.form_submit_button("เพิ่มรายการตัดคะแนน", use_container_width=True):
                            if not s_name.strip():
                                st.warning("กรุณากรอกรายละเอียดข้อผิดพลาด")
                            else:
                                db.add_sub_criteria(sel_t_sub_id, s_name, s_deduct)
                                st.success("เพิ่มรายการตัดคะแนนเรียบร้อยแล้ว")
                                st.rerun()

                with col_s_edit:
                    st.subheader("✏️ แก้ไข / ปิดใช้งาน / ลบรายการย่อย")
                    if df_sub.empty:
                        st.info("ยังไม่มีรายการตัดคะแนนย่อยในหัวข้อนี้")
                    else:
                        sub_opts = {
                            f"{r['criteria_name']} (-{r['deduct_per_time']} คะแนน)": int(r["criteria_id"])
                            for _, r in df_sub.iterrows()
                        }
                        sel_s_label = st.selectbox("เลือกรายการย่อย", list(sub_opts.keys()))
                        sel_s_id = sub_opts[sel_s_label]
                        s_row = df_sub[df_sub["criteria_id"] == sel_s_id].iloc[0]

                        with st.form("edit_sub_form"):
                            es_name = st.text_input("รายละเอียดข้อผิดพลาด", value=s_row["criteria_name"])
                            es_deduct = st.number_input("คะแนนที่หักต่อ 1 ครั้ง", min_value=1, max_value=20, value=int(s_row["deduct_per_time"]), step=1)
                            es_active = st.checkbox("เปิดใช้งานรายการนี้", value=bool(s_row["is_active"]))

                            sb1, sb2 = st.columns(2)
                            save_s = sb1.form_submit_button("💾 บันทึกการแก้ไข", use_container_width=True)
                            del_s = sb2.form_submit_button("🗑️ ลบรายการนี้", type="primary", use_container_width=True)

                            if save_s:
                                db.update_sub_criteria(sel_s_id, es_name, es_deduct, es_active)
                                st.success("อัปเดตรายการตัดคะแนนเรียบร้อยแล้ว")
                                st.rerun()
                            if del_s:
                                if db.delete_sub_criteria(sel_s_id):
                                    st.warning("ลบรายการตัดคะแนนเรียบร้อยแล้ว")
                                    st.rerun()
                                else:
                                    st.error("ไม่สามารถลบได้ เนื่องจากมีประวัติการประเมินผูกอยู่ กรุณานำเครื่องหมายถูก 'เปิดใช้งานรายการนี้' ออกแทน")

                st.divider()
                if not df_sub.empty:
                    df_sub_display = df_sub.copy()
                    df_sub_display["สถานะ"] = df_sub_display["is_active"].apply(lambda x: "✅ เปิดใช้งาน" if x else "⛔ ปิดใช้งาน")
                    st.dataframe(
                        df_sub_display[["criteria_id", "criteria_name", "deduct_per_time", "สถานะ"]].rename(columns={
                            "criteria_id": "รหัส",
                            "criteria_name": "รายละเอียดข้อผิดพลาด",
                            "deduct_per_time": "หักคะแนน/ครั้ง"
                        }),
                        use_container_width=True,
                        hide_index=True
                    )


# ==========================================
# ส่วนที่ 5: เมนูหลัก
# ==========================================
def main():
    if not st.session_state.logged_in:
        show_login_page()
    else:
        st.sidebar.title("🧭 เมนูหลัก")
        st.sidebar.write(f"ผู้ใช้งาน: **{st.session_state.username}** ({st.session_state.role})")

        menu = st.sidebar.radio(
            "เลือกหน้าการทำงาน",
            [
                "จัดการรายชื่อผู้เข้าอบรม",
                "จัดการประเภทรถและเกณฑ์ประเมิน",
                "ประเมินรายบุคคล",
                "สรุปคะแนนรายบุคคล"
            ]
        )

        st.sidebar.divider()
        if st.sidebar.button("🚪 ออกจากระบบ", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.user_id = None
            st.session_state.username = ""
            st.session_state.role = ""
            st.rerun()

        if menu == "จัดการรายชื่อผู้เข้าอบรม":
            show_trainee_management()
        elif menu == "จัดการประเภทรถและเกณฑ์ประเมิน":
            show_criteria_management()
        elif menu == "ประเมินรายบุคคล":
            show_evaluation_page()
        elif menu == "สรุปคะแนนรายบุคคล":
            show_summary_page()


if __name__ == "__main__":
    main()
