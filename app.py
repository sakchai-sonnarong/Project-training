import streamlit as st
import db  # นำเข้าไฟล์เชื่อมต่อฐานข้อมูล

st.set_page_config(page_title="ระบบประเมินผลการอบรมขับขี่ (SQL Server)", layout="wide")

# ตรวจสอบการเชื่อมต่อและสร้างบัญชี admin เริ่มต้น
try:
    db.init_admin()
except Exception as e:
    st.error(f"ไม่สามารถเชื่อมต่อ SQL Server ได้ กรุณาตรวจสอบไฟล์ db.py: {e}")
    st.stop()

# ==========================================
# ส่วนที่ 1: หน้า Login และ Register
# ==========================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "username" not in st.session_state:
    st.session_state.username = ""

def show_login_page():
    st.title("🔐 เข้าสู่ระบบประเมินผลการอบรม")
    tab1, tab2 = st.tabs(["เข้าสู่ระบบ (Login)", "สมัครผู้ใช้งานใหม่ (Register)"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("ชื่อผู้ใช้งาน (Username)", placeholder="admin")
            password = st.text_input("รหัสผ่าน (Password)", type="password", placeholder="1234")
            if st.form_submit_button("เข้าสู่ระบบ", use_container_width=True):
                if db.verify_user(username, password):
                    st.session_state.logged_in = True
                    st.session_state.username = username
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
    vehicle_list = db.get_vehicle_types()
    emp_types = ["พนักงานประจำ", "พนักงานสัญญาจ้าง (Subcontract)", "พนักงานทดลองงาน"]

    tab_add, tab_edit = st.tabs(["➕ เพิ่มรายชื่อใหม่", "✏️ แก้ไข / ลบรายชื่อ"])

    with tab_add:
        with st.form("add_trainee_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                emp_id = st.text_input("รหัสพนักงาน *")
                full_name = st.text_input("ชื่อ-นามสกุล *")
                department = st.text_input("แผนก *")
            with col2:
                emp_type = st.selectbox("ประเภทพนักงาน *", emp_types)
                vehicle_type = st.selectbox("ประเภทรถที่เข้าอบรม *", vehicle_list)

            if st.form_submit_button("บันทึกข้อมูลผู้เข้าอบรม"):
                if not emp_id or not full_name or not department:
                    st.warning("กรุณากรอกข้อมูลที่มีเครื่องหมาย * ให้ครบถ้วน")
                elif db.add_trainee(emp_id, full_name, department, emp_type, vehicle_type):
                    st.success(f"เพิ่มข้อมูล {full_name} เรียบร้อยแล้ว")
                else:
                    st.error("รหัสพนักงานนี้มีอยู่ในระบบแล้ว")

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
                st.text_input("รหัสพนักงาน", value=row["emp_id"], disabled=True)
                new_name = st.text_input("ชื่อ-นามสกุล", value=row["full_name"])
                new_dept = st.text_input("แผนก", value=row["department"])
                new_emp_type = st.selectbox(
                    "ประเภทพนักงาน", emp_types,
                    index=emp_types.index(row["emp_type"]) if row["emp_type"] in emp_types else 0
                )
                new_vehicle = st.selectbox(
                    "ประเภทรถที่เข้าอบรม", vehicle_list,
                    index=vehicle_list.index(row["vehicle_type"]) if row["vehicle_type"] in vehicle_list else 0
                )

                c1, c2 = st.columns(2)
                save_btn = c1.form_submit_button("💾 บันทึกการแก้ไข", use_container_width=True)
                del_btn = c2.form_submit_button("🗑️ ลบรายชื่อนี้", type="primary", use_container_width=True)

                if save_btn:
                    db.update_trainee(sel_id, new_name, new_dept, new_emp_type, new_vehicle)
                    st.success("อัปเดตข้อมูลเรียบร้อยแล้ว")
                    st.rerun()

                if del_btn:
                    db.delete_trainee(sel_id)
                    st.warning(f"ลบข้อมูลรหัสพนักงาน {sel_id} เรียบร้อยแล้ว")
                    st.rerun()

    st.divider()
    st.subheader("📋 รายชื่อผู้เข้าอบรมทั้งหมด")
    df_all = db.get_all_trainees().rename(columns={
        "emp_id": "รหัสพนักงาน",
        "full_name": "ชื่อ-นามสกุล",
        "department": "แผนก",
        "emp_type": "ประเภทพนักงาน",
        "vehicle_type": "ประเภทรถที่เข้าอบรม"
    })
    st.dataframe(df_all, use_container_width=True, hide_index=True)

# ==========================================
# ส่วนที่ 3: หน้าประเมินรายบุคคล
# ==========================================
def show_evaluation_page():
    st.header("📝 ประเมินผลรายบุคคล")
    df_trainees = db.get_all_trainees()

    if df_trainees.empty:
        st.warning("กรุณาเพิ่มรายชื่อผู้เข้าอบรมก่อนทำการประเมิน")
        return

    trainee_options = [
        f"{r['emp_id']} - {r['full_name']} | {r['department']} ({r['vehicle_type']})"
        for _, r in df_trainees.iterrows()
    ]
    selected_str = st.selectbox("เลือกผู้เข้าอบรม", trainee_options)
    emp_id = selected_str.split(" - ")[0]
    trainee_row = df_trainees[df_trainees["emp_id"] == emp_id].iloc[0]
    vehicle_type = trainee_row["vehicle_type"]

    st.info(f"**ผู้เข้าอบรม:** {trainee_row['full_name']} | **แผนก:** {trainee_row['department']} | **ประเภทรถที่อบรม:** {vehicle_type}")

    df_criteria = db.get_criteria_by_vehicle(vehicle_type)
    if df_criteria.empty:
        st.error(f"ไม่พบเกณฑ์การประเมินสำหรับรถประเภท: {vehicle_type}")
        return

    st.caption("ติ๊กเลือกรายการที่ผู้เข้าอบรมทำผิดพลาดเพื่อหักคะแนน")

    topic_results = {}
    total_score = 0

    for topic, group in df_criteria.groupby("main_topic", sort=True):
        max_topic_score = int(group["max_topic_score"].iloc[0])
        st.subheader(f"{topic} (คะแนนเต็ม {max_topic_score} คะแนน)")

        deducted_sum = 0
        deducted_list = []

        for _, item in group.iterrows():
            label = f"{item['sub_item']} (**-{item['deduct_points']} คะแนน**)"
            if st.checkbox(label, key=f"crit_{emp_id}_{item['criteria_id']}"):
                deducted_sum += int(item["deduct_points"])
                deducted_list.append(f"{item['sub_item']} (-{item['deduct_points']})")

        topic_score = max(0, max_topic_score - deducted_sum)
        topic_results[topic] = {
            "score": topic_score,
            "deducted_items": ", ".join(deducted_list) if deducted_list else "ไม่มีข้อผิดพลาด"
        }
        total_score += topic_score

    st.divider()
    cols = st.columns(len(topic_results) + 1)
    for idx, (topic, res) in enumerate(topic_results.items()):
        cols[idx].metric(topic, f"{res['score']} คะแนน")
    cols[-1].metric("คะแนนรวมทั้งหมด", f"{total_score} / 20")

    if st.button("💾 บันทึกผลการประเมินลง SQL Server", type="primary", use_container_width=True):
        try:
            db.save_evaluation(emp_id, vehicle_type, total_score, topic_results)
            st.success(f"บันทึกผลการประเมินของรหัสพนักงาน {emp_id} สำเร็จ (คะแนนรวม {total_score}/20)")
        except Exception as e:
            st.error(f"เกิดข้อผิดพลาดในการบันทึก: {e}")

# ==========================================
# ส่วนที่ 4: หน้าสรุปคะแนนรายบุคคล
# ==========================================
def show_summary_page():
    st.header("📊 สรุปคะแนนการประเมินรายบุคคล")
    vehicle_list = db.get_vehicle_types()
    selected_vehicle = st.selectbox("เลือกประเภทรถที่ต้องการดูสรุปคะแนน", vehicle_list)

    df = db.get_evaluation_summary(selected_vehicle)
    if df.empty:
        st.info(f"ยังไม่มีข้อมูลผลการประเมินสำหรับ {selected_vehicle}")
        return

    pivot_df = df.pivot_table(
        index=["eval_id", "รหัสพนักงาน", "ชื่อ-นามสกุล", "แผนก", "วันที่ประเมิน", "total_score"],
        columns="main_topic",
        values="topic_score",
        aggfunc="first"
    ).reset_index()

    pivot_df["คะแนนรวมทั้งหมด/20"] = pivot_df["total_score"].apply(lambda x: f"{int(x)} / 20")
    topic_cols = sorted(df["main_topic"].unique().tolist())
    display_cols = ["รหัสพนักงาน", "ชื่อ-นามสกุล", "แผนก"] + topic_cols + ["คะแนนรวมทั้งหมด/20", "วันที่ประเมิน"]

    st.dataframe(pivot_df[display_cols], use_container_width=True, hide_index=True)

    csv_data = pivot_df[display_cols].to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="📥 ดาวน์โหลดตารางสรุปคะแนน (CSV / Excel)",
        data=csv_data,
        file_name=f"summary_{selected_vehicle}.csv",
        mime="text/csv"
    )

# ==========================================
# ส่วนที่ 5: เมนูหลัก
# ==========================================
def main():
    if not st.session_state.logged_in:
        show_login_page()
    else:
        st.sidebar.title("🧭 เมนูหลัก")
        st.sidebar.write(f"ผู้ใช้งาน: **{st.session_state.username}**")

        menu = st.sidebar.radio(
            "เลือกหน้าการทำงาน",
            ["จัดการรายชื่อผู้เข้าอบรม", "ประเมินรายบุคคล", "สรุปคะแนนรายบุคคล"]
        )

        st.sidebar.divider()
        if st.sidebar.button("🚪 ออกจากระบบ", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.username = ""
            st.rerun()

        if menu == "จัดการรายชื่อผู้เข้าอบรม":
            show_trainee_management()
        elif menu == "ประเมินรายบุคคล":
            show_evaluation_page()
        elif menu == "สรุปคะแนนรายบุคคล":
            show_summary_page()

if __name__ == "__main__":
    main()
