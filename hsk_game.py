import streamlit as st
import random
import streamlit.components.v1 as components
import json
import os
import time
from datetime import datetime, timedelta

# --- 0. HỆ THỐNG LƯU TRỮ & THUẬT TOÁN MEMRISE SRS ---
DATA_FILE = "vocab_data.json"

SRS_INTERVALS = {
    1: 4, 2: 12, 3: 24, 4: 144, 
    5: 288, 6: 1152, 7: 2304, 8: 4320     
}

def get_plant_status(level, next_review_iso):
    now = datetime.now()
    next_review = datetime.fromisoformat(next_review_iso)
    if level == 0: return "Sẵn sàng học", "🌱 Hạt giống", "ready-learn"
    if now >= next_review: return "Cần ôn tập", "💧 Đang khát", "ready-review"
    
    delta = next_review - now
    if delta.total_seconds() < 3600: time_str = f"Ôn trong {int(delta.total_seconds()//60)} phút"
    elif delta.days == 0: time_str = f"Ôn trong {int(delta.total_seconds()//3600)} giờ"
    else: time_str = f"Ôn trong {delta.days} ngày"
        
    if level <= 2: icon = "🪴 Chậu non"
    elif level <= 4: icon = "🌿 Cây đang lớn"
    elif level <= 6: icon = "🌺 Ra nụ"
    else: icon = "🌻 Nở rộ"
    return time_str, icon, "waiting"

def load_data():
    now_iso = datetime.now().isoformat()
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "game_state" not in data or "current_tasks" not in data.get("game_state", {}):
                data["game_state"] = {
                    "current_round": 0, "current_index": 0, 
                    "current_tasks": [], "show_answer": False, 
                    "feedback_html": "", "learning_progress": {}
                }
            if "current_page" not in data: data["current_page"] = "Trang Chủ"
            
            for item in data.get("vocab", []):
                if "folder" not in item: item["folder"] = "HSK Chung"
                if "lesson" not in item: item["lesson"] = "Chưa phân loại"
                if "level" not in item: item["level"] = 0
                if "next_review" not in item: item["next_review"] = now_iso
                if "pinyin" not in item: item["pinyin"] = ""
                if "note" not in item: item["note"] = ""
            return data
    return {
        "vocab": [], 
        "game_state": {"current_round": 0, "current_index": 0, "current_tasks": [], "show_answer": False, "feedback_html": "", "learning_progress": {}},
        "current_page": "Trang Chủ"
    }

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

if 'app_data' not in st.session_state:
    st.session_state.app_data = load_data()

def save_current_state():
    save_data(st.session_state.app_data)


# --- 1. CSS GIAO DIỆN KIỂU MEMRISE APP ---
st.markdown("""
<style>
    :root {
        --bg-color: #f7f9fa; --header-bg: #00a28f; --btn-yellow: #ffc800; --btn-yellow-shadow: #d1a400;
        --text-dark: #2b3b4c; --sidebar-bg: #e8f5e9;
    }
    .stApp { background-color: var(--bg-color); color: var(--text-dark); font-family: 'Inter', 'Segoe UI', sans-serif; }
    .stMarkdownContainer h1, .stMarkdownContainer h2, .stMarkdownContainer h3 { color: var(--header-bg) !important; font-weight: 800; }
    [data-testid="stSidebar"] { background-color: var(--sidebar-bg); border-right: 2px solid #c8e6c9; padding-top: 20px; }
    div.stButton > button { border-radius: 12px; font-weight: 700; transition: all 0.2s ease; text-transform: none; }
    button[kind="primary"] {
        background-color: var(--btn-yellow) !important; color: var(--text-dark) !important; border: none;
        border-radius: 20px; font-weight: 800; font-size: 1.3rem; padding: 15px 24px; box-shadow: 0 5px 0 var(--btn-yellow-shadow);
        text-transform: uppercase; width: 100%; margin-top: 10px;
    }
    button[kind="primary"]:active { box-shadow: none; transform: translateY(5px); }
    .stForm, .stTextArea { background-color: #ffffff; border: 2px solid #e1e5e8; border-radius: 16px; padding: 24px; box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
    .stTextInput > div > div > input { color: var(--text-dark) !important; font-size: 1.4rem; background-color: #f0f2f5; border: 2px solid #e1e5e8; border-radius: 12px; text-align: center; font-weight: bold; }
    .stProgress > div > div > div > div { background-color: var(--header-bg); }
    
    .badge-ready-learn { background-color: #e1e5e8; color: #5a6b7c; padding: 6px 12px; border-radius: 12px; font-size: 0.85rem; font-weight: bold;}
    .badge-ready-review { background-color: #ffc800; color: #2b3b4c; padding: 6px 12px; border-radius: 12px; font-size: 0.85rem; font-weight: bold;}
    .badge-waiting { background-color: #f0f2f5; color: #5a6b7c; padding: 6px 12px; border-radius: 12px; font-size: 0.85rem; font-weight: bold;}
    
    .mc-btn > button {
        background-color: white !important; color: var(--header-bg) !important; border: 2px solid var(--header-bg) !important;
        border-radius: 12px; font-size: 1.1rem; padding: 12px; box-shadow: none; width: 100%; font-weight: bold;
    }
    .mc-btn > button:hover { background-color: var(--sidebar-bg) !important; }
</style>
""", unsafe_allow_html=True)


# --- 2. LOGIC GAME & TASK ENGINE ---
gs = st.session_state.app_data["game_state"]

def get_mc_choices(correct_ans, key_to_fetch):
    all_vocab = st.session_state.app_data["vocab"]
    pool = list(set([w[key_to_fetch] for w in all_vocab if w[key_to_fetch].strip().lower() != correct_ans.strip().lower()]))
    if len(pool) < 3: choices = [correct_ans] + pool
    else: choices = [correct_ans] + random.sample(pool, 3)
    random.shuffle(choices)
    return choices

def start_mixed_session(filtered_vocab=None):
    now = datetime.now()
    source_vocab = filtered_vocab if filtered_vocab is not None else st.session_state.app_data["vocab"]
    new_words = [w for w in source_vocab if w.get("level", 0) == 0]
    review_words = [w for w in source_vocab if w.get("level", 0) > 0 and datetime.fromisoformat(w["next_review"]) <= now]
    selected_new = random.sample(new_words, min(len(new_words), 5))
    selected_review = random.sample(review_words, min(len(review_words), 10))
    tasks = []
    for w in selected_new: tasks.append({"cn": w["cn"], "task_type": "flashcard"})
    for w in selected_review: tasks.append({"cn": w["cn"], "task_type": "review"})
    random.shuffle(tasks)
    if tasks:
        st.session_state.app_data["game_state"].update({"current_round": 1, "current_index": 0, "current_tasks": tasks, "show_answer": False, "feedback_html": "", "learning_progress": {}})
        st.session_state.app_data["current_page"] = "Đang Học"
        save_current_state()
        st.rerun()

def add_new_words(raw_text, folder_name, lesson_name):
    lines = raw_text.strip().split('\n')
    added_count = 0
    existing_cn = [item['cn'] for item in st.session_state.app_data["vocab"]]
    now_iso = datetime.now().isoformat()
    for line in lines:
        if not line.strip(): continue
        parts = [p.strip() for p in line.split('|')]
        if len(parts) == 1: parts = [p.strip() for p in line.split('-')]
        if len(parts) >= 2:
            cn = parts[0]
            if len(parts) >= 4: pinyin, vn, note = parts[1], parts[2], parts[3]
            elif len(parts) == 3: pinyin, vn, note = parts[1], parts[2], ""
            else: pinyin, vn, note = "", parts[1], ""
            if cn and vn and (cn not in existing_cn):
                st.session_state.app_data["vocab"].append({"cn": cn, "pinyin": pinyin, "vn": vn, "note": note, "folder": folder_name, "lesson": lesson_name, "level": 0, "next_review": now_iso})
                existing_cn.append(cn)
                added_count += 1
    if added_count > 0: save_data(st.session_state.app_data); st.success(f"🌱 Đã trồng xong {added_count} hạt giống!")

def evaluate_answer(user_ans, task, vocab_ref):
    correct_ans = vocab_ref['vn'] if "vn" in task["task_type"] else vocab_ref['cn']
    user_ans_clean = user_ans.strip().lower()
    correct_ans_clean = correct_ans.strip().lower()
    possible_answers = [ans.strip() for ans in correct_ans_clean.replace('/', ',').replace(';', ',').split(',')]
    is_correct = user_ans_clean == correct_ans_clean or user_ans_clean in possible_answers
    word_cn = task["cn"]
    task_type = task["task_type"]
    
    if is_correct:
        if task_type.startswith("learn_"):
            if word_cn not in gs["learning_progress"]: gs["learning_progress"][word_cn] = []
            if task_type not in gs["learning_progress"][word_cn]: gs["learning_progress"][word_cn].append(task_type)
            if len(gs["learning_progress"][word_cn]) >= 3:
                vocab_ref["level"] = 1
                vocab_ref["next_review"] = (datetime.now() + timedelta(hours=SRS_INTERVALS[1])).isoformat()
                st.toast(f"🎉 Xuất sắc! Từ '{word_cn}' đã mọc thành Cây non!", icon="🌟")
            gs["feedback_html"] = f"✅ **Chính xác!**"
        elif task_type.startswith("review"):
            new_level = min(vocab_ref.get("level", 0) + 1, 8) 
            vocab_ref["level"] = new_level
            vocab_ref["next_review"] = (datetime.now() + timedelta(hours=SRS_INTERVALS.get(new_level, 4320))).isoformat()
            status_msg, icon, _ = get_plant_status(new_level, vocab_ref["next_review"])
            gs["feedback_html"] = f"✅ **Chuẩn!** Hẹn gặp lại vào: **{status_msg}** {icon}"
    else:
        if task_type.startswith("learn_"):
            gs["feedback_html"] = f"❌ **Sai rồi!** Đáp án đúng: **{correct_ans}**"; new_task = task.copy()
            if "choices" in new_task: new_task["choices"] = get_mc_choices(correct_ans, "vn" if "vn" in task_type else "cn")
            gs["current_tasks"].append(new_task)
        else:
            vocab_ref["level"] = 1; vocab_ref["next_review"] = (datetime.now() + timedelta(hours=SRS_INTERVALS[1])).isoformat()
            gs["feedback_html"] = f"❌ **Quên rùi!** Đáp án đúng: **{correct_ans}** (Hạ cấp)"; new_task = task.copy()
            if "choices" in new_task: new_task["choices"] = get_mc_choices(correct_ans, "vn" if "vn" in task_type else "cn")
            gs["current_tasks"].append(new_task)
    gs["show_answer"] = True; save_current_state()

def change_page(page_name):
    st.session_state.app_data["current_page"] = page_name
    save_data(st.session_state.app_data)

# --- 3. SIDEBAR (THANH THEO DÕI TIẾN ĐỘ) ---
with st.sidebar:
    st.markdown("<h2 style='text-align: center; color: #00a28f; margin-bottom: 0;'>🌸 HSK MASTER</h2>", unsafe_allow_html=True)
    st.write("---")
    
    all_vocab = st.session_state.app_data["vocab"]
    total_words = len(all_vocab)
    
    learned_count = len([w for w in all_vocab if w.get("level", 0) >= 1])
    mastered_count = len([w for w in all_vocab if w.get("level", 0) >= 5])
    
    if total_words > 0:
        st.markdown(f"**Đã gieo mầm (Level 1+):** {int((learned_count/total_words)*100)}%")
        st.progress(learned_count / total_words)
        st.markdown(f"<p style='font-size: 0.8rem; color: #5a6b7c; text-align: right;'>{learned_count} / {total_words} từ đã học qua</p>", unsafe_allow_html=True)
        
        st.markdown(f"**Đã nở hoa (Level 5+):** {int((mastered_count/total_words)*100)}%")
        st.progress(mastered_count / total_words)
    
    st.write("---")
    if st.button("🏠 Bảng Điều Khiển", use_container_width=True): change_page("Trang Chủ"); st.rerun()
    if st.button("🏆 Ôn Tập Tự Do", use_container_width=True): change_page("Ôn Tập Tự Do"); st.rerun()
    if st.button("➕ Thêm Từ (Gieo Hạt)", use_container_width=True): change_page("Thêm Từ"); st.rerun()
    if st.button("📚 Quản Lý Thư Mục", use_container_width=True): change_page("Thống Kê"); st.rerun()
    if st.button("⚙️ Cài Đặt", use_container_width=True): change_page("Cài Đặt"); st.rerun()
    st.write("---")
    now = datetime.now()
    pending = len([w for w in all_vocab if w.get("level", 0) == 0 or (w.get("level", 0) > 0 and datetime.fromisoformat(w.get("next_review", now.isoformat())) <= now)])
    if pending > 0:
        if st.button(f"💧 TƯỚI MẠCH CHÍNH ({pending})", type="primary"): start_mixed_session()

# --- 4. KHU VỰC HIỂN THỊ CHÍNH ---

if st.session_state.app_data["current_page"] == "Trang Chủ":
    st.markdown("<h2 style='color: #00a28f;'>Mục Tiêu & Lộ Trình</h2>", unsafe_allow_html=True)
    now = datetime.now()
    n_words = len([w for w in all_vocab if w.get("level", 0) == 0])
    l_words = len([w for w in all_vocab if w.get("level", 0) >= 1 and w.get("level", 0) < 5])
    m_words = len([w for w in all_vocab if w.get("level", 0) >= 5])
    
    st.markdown(f"""
    <div style='background-color: #ffffff; border-radius: 16px; padding: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.05); margin-bottom: 20px; border: 2px solid #e1e5e8; display: flex; justify-content: space-around; text-align: center;'>
        <div style="flex:1;"><div style='font-size: 2.2rem; font-weight: 800; color: #00a28f;'>{n_words}</div><div style='font-weight: bold;'>🌱 Hạt Giống</div><div style='font-size:0.7rem; color:#888;'>Level 0</div></div>
        <div style="flex:1; border-left: 1px solid #eee; border-right: 1px solid #eee;"><div style='font-size: 2.2rem; font-weight: 800; color: #ffc800;'>{l_words}</div><div style='font-weight: bold;'>🌿 Mầm Xanh</div><div style='font-size:0.7rem; color:#888;'>Đã học 3 bước</div></div>
        <div style="flex:1;"><div style='font-size: 2.2rem; font-weight: 800; color: #ff4b4b;'>{m_words}</div><div style='font-weight: bold;'>🌻 Hoa Nở</div><div style='font-size:0.7rem; color:#888;'>Đã thành thục</div></div>
    </div>
    """, unsafe_allow_html=True)
    
    folders = sorted(set([w.get('folder', 'HSK Chung') for w in all_vocab]))
    for f in folders:
        with st.expander(f"📁 {f}", expanded=True):
            f_vocab = [w for w in all_vocab if w.get('folder') == f]
            lessons = sorted(set([w.get('lesson', 'Chưa phân loại') for w in f_vocab]))
            cols = st.columns(3)
            for i, l in enumerate(lessons):
                l_vocab = [w for w in f_vocab if w.get('lesson') == l]
                due = len([w for w in l_vocab if w.get("level", 0) == 0 or (w.get("level", 0) > 0 and datetime.fromisoformat(w["next_review"]) <= now)])
                with cols[i % 3]:
                    st.markdown(f"**{l}** ({len(l_vocab)} từ)")
                    if due > 0:
                        if st.button(f"Ôn {due} từ", key=f"b_{f}_{l}"): start_mixed_session(l_vocab)
                    else: st.markdown("✅ Hoàn thành")

elif st.session_state.app_data["current_page"] == "Ôn Tập Tự Do":
    st.markdown("<h2 style='color: #00a28f;'>🏆 Ôn Tập Tự Do (Level 1+)</h2>", unsafe_allow_html=True)
    eligible_words = [w for w in all_vocab if w.get("level", 0) >= 1]
    if not eligible_words: st.warning("Bạn chưa có từ nào vượt qua giai đoạn Học từ mới. Hãy học trước nhé!")
    else:
        options = sorted(list(set([f"{w.get('folder', 'Chung')} > {w.get('lesson', 'Chung')}" for w in eligible_words])))
        sel = st.multiselect("📚 Chọn bài muốn ôn tập:", options, default=options)
        filtered = [w for w in eligible_words if f"{w.get('folder', 'Chung')} > {w.get('lesson', 'Chung')}" in sel]
        if filtered:
            if st.button("🚀 BẮT ĐẦU ÔN TẬP", type="primary"):
                tasks = []
                for w in filtered:
                    rtype = random.choice(["review_mc_vn", "review_mc_cn", "review"])
                    if rtype == "review_mc_vn": tasks.append({"cn": w["cn"], "task_type": "review_mc_vn", "choices": get_mc_choices(w["vn"], "vn")})
                    elif rtype == "review_mc_cn": tasks.append({"cn": w["cn"], "task_type": "review_mc_cn", "choices": get_mc_choices(w["cn"], "cn")})
                    else: tasks.append({"cn": w["cn"], "task_type": "review"})
                random.shuffle(tasks)
                st.session_state.app_data["game_state"].update({"current_round": 1, "current_index": 0, "current_tasks": tasks, "show_answer": False, "feedback_html": "", "learning_progress": {}})
                change_page("Đang Học"); st.rerun()

elif st.session_state.app_data["current_page"] == "Thêm Từ":
    st.markdown("<h2 style='color: #00a28f;'>Gieo Hạt Giống Mới</h2>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    f_in = c1.text_input("Thư mục lớn (VD: HSK 2):", value="HSK 2")
    l_in = c2.text_input("Thư mục nhỏ (VD: Bài 1):", value="Bài 1")
    st.info("💡 **Gợi ý định dạng:** Chữ Hán | Phiên âm | Nghĩa | Mẹo nhớ")
    v_in = st.text_area("Nhập danh sách từ vựng vào đây:", height=250)
    if st.button("🌱 Trồng Vào Vườn", use_container_width=True):
        if v_in and f_in and l_in: add_new_words(v_in, f_in, l_in); change_page("Trang Chủ"); st.rerun()

# CẢNH BÁO: ĐÂY CHÍNH LÀ ĐOẠN CODE PHỤC HỒI GIAO DIỆN SIÊU ĐẸP CHO CẬU! ĐỪNG SỬA NHA 🥺
elif st.session_state.app_data["current_page"] == "Thống Kê":
    st.markdown(f"<h2 style='color: #00a28f;'>Thư Viện Từ Vựng ({len(all_vocab)} từ)</h2>", unsafe_allow_html=True)
    for f in sorted(set([w.get('folder', 'HSK Chung') for w in all_vocab])):
        st.markdown(f"### 📂 {f}")
        f_v = [w for w in all_vocab if w.get('folder') == f]
        for l in sorted(set([w.get('lesson', 'Chưa phân loại') for w in f_v])):
            with st.expander(f"📄 {l} ({len([w for w in f_v if w.get('lesson') == l])} từ)"):
                for i in [w for w in f_v if w.get('lesson') == l]:
                    t, icon, b = get_plant_status(i.get("level", 0), i.get("next_review", datetime.now().isoformat()))
                    
                    # Tách Mẹo nhớ ra một chuỗi HTML an toàn để tránh lỗi Python 3.9
                    note_str = i.get('note', '')
                    note_html = f"<div style='font-size: 0.9rem; color: #7a8b9a;'><span style='color:#ffc800'>💡</span> {note_str}</div>" if note_str else ""
                    
                    st.markdown(f"""
                    <div style='background-color: white; border: 1px solid #e1e5e8; border-radius: 12px; margin-bottom: 12px; padding: 16px 20px; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 2px 4px rgba(0,0,0,0.02);'>
                        <div>
                            <div style='display: flex; align-items: baseline; gap: 10px; margin-bottom: 4px;'>
                                <span style='font-size: 1.5rem; font-weight: bold; color: #2b3b4c;'>{i['cn']}</span>
                                <span style='font-size: 1.1rem; font-weight: bold; color: #ffc800;'>{i.get('pinyin', '')}</span>
                            </div>
                            <div style='font-size: 1.1rem; color: #00a28f; margin-bottom: 6px;'>{i['vn']}</div>
                            {note_html}
                        </div>
                        <div style='display: flex; flex-direction: column; align-items: flex-end; gap: 8px;'>
                            <div style='font-size: 1.1rem; font-weight: bold; color: #2b3b4c;'>{icon}</div>
                            <span class='badge-{b}' style='text-align: center;'>{t}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

elif st.session_state.app_data["current_page"] == "Cài Đặt":
    st.markdown("<h2 style='color: #00a28f;'>⚙️ Cài Đặt & Đồng Bộ</h2>", unsafe_allow_html=True)
    col_exp, col_imp = st.columns(2)
    with col_exp:
        st.write("1. Xuất dữ liệu ra file:")
        st.download_button("📥 TẢI FILE (.JSON)", json.dumps(st.session_state.app_data, ensure_ascii=False, indent=4), file_name="hsk_backup.json", mime="application/json", use_container_width=True)
    with col_imp:
        st.write("2. Nhập từ file có sẵn:")
        up = st.file_uploader("Chọn file .json", type="json")
        if up:
            if st.button("📤 KHÔI PHỤC", use_container_width=True):
                st.session_state.app_data = json.load(up); save_data(st.session_state.app_data); st.rerun()
    st.write("---")
    words = st.multiselect("Xóa từ:", options=[item['cn'] for item in all_vocab])
    if st.button("Xóa từ đã chọn"):
        if words: st.session_state.app_data["vocab"] = [i for i in all_vocab if i['cn'] not in words]; save_data(st.session_state.app_data); st.rerun()
    st.write("---")
    if st.checkbox("Xóa sạch dữ liệu") and st.button("💣 RESET TẤT CẢ", type="primary"):
        st.session_state.app_data["vocab"] = []; save_data(st.session_state.app_data); st.rerun()

elif st.session_state.app_data["current_page"] == "Đang Học":
    if gs["current_round"] == 1:
        st.markdown("<h2 style='text-align: center; color: #00a28f;'>💦 Đang Tưới Cây</h2>", unsafe_allow_html=True)
        total = len(gs["current_tasks"]); curr = gs["current_index"]
        st.progress(curr/total if total>0 else 1.0, text=f"Task {curr+1}/{total}")
        if curr < total:
            task = gs["current_tasks"][curr]
            v_ref = next((i for i in all_vocab if i["cn"] == task["cn"]), None)
            if gs["show_answer"]:
                st.markdown(f"<div style='background-color:#fff;border:2px solid #e1e5e8;border-radius:12px;padding:20px;margin-bottom:15px;text-align:center;font-size:1.2rem;'>{gs['feedback_html']}</div>", unsafe_allow_html=True)
                if v_ref.get("note"): st.markdown(f"<div style='background-color: #fffde7; border-left: 4px solid #ffc800; padding: 15px; border-radius: 8px; margin-bottom: 20px; color: #2b3b4c;'>💡 <b>Mẹo nhớ:</b> {v_ref['note']}</div>", unsafe_allow_html=True)
                if st.button("TIẾP TỤC ➡️", type="primary", use_container_width=True):
                    gs["show_answer"] = False; gs["current_index"] += 1
                    if gs["current_index"] >= len(gs["current_tasks"]): gs["current_round"] = 4
                    save_current_state(); st.rerun()
            else:
                tt = task["task_type"]
                if tt == "flashcard":
                    
                    note_str_learn = v_ref.get('note', '')
                    note_html_learn = f"<div style='background-color: #e8f5e9; padding: 10px; border-radius: 8px; margin-top: 15px; color: #00a28f; font-style: italic;'>💡 Mẹo nhớ: {note_str_learn}</div>" if note_str_learn else ""
                    
                    st.markdown("<div style='text-align:center; margin-bottom: 10px;'><span class='badge-ready-learn'>HỌC TỪ MỚI</span></div>", unsafe_allow_html=True)
                    st.markdown(f"""
                    <div style='background-color:white; border:3px solid #00a28f; border-radius:16px; padding:30px 20px; text-align:center; margin-bottom:20px; box-shadow:0 4px 12px rgba(0,0,0,0.05);'>
                        <h1 style='font-size: 5rem; color: #2b3b4c !important; margin-bottom: 0;'>{v_ref['cn']}</h1>
                        <div style='font-size: 1.8rem; color: #ffc800; margin-bottom: 10px; font-weight: bold;'>{v_ref.get('pinyin', '')}</div>
                        <h3 style='color: #5a6b7c !important;'>Nghĩa là: <span style='color: #00a28f;'>{v_ref['vn']}</span></h3>
                        {note_html_learn}
                    </div>
                    """, unsafe_allow_html=True)
                    if st.button("MÌNH ĐÃ NHỚ! 🧠", type="primary"):
                        t1 = {"cn":v_ref["cn"],"task_type":"learn_mc_vn","choices":get_mc_choices(v_ref["vn"],"vn")}
                        t2 = {"cn":v_ref["cn"],"task_type":"learn_mc_cn","choices":get_mc_choices(v_ref["cn"],"cn")}
                        t3 = {"cn":v_ref["cn"],"task_type":"learn_type_cn"}
                        new_t = [t1, t2, t3]; random.shuffle(new_t)
                        gs["current_tasks"] = gs["current_tasks"][:curr+1] + new_t + gs["current_tasks"][curr+1:]
                        gs["current_index"] += 1; save_current_state(); st.rerun()
                elif "mc" in tt:
                    tag = "<span class='badge-ready-learn'>KIỂM TRA TỪ MỚI</span>" if tt.startswith("learn") else "<span class='badge-ready-review'>ÔN TẬP</span>"
                    st.markdown(f"<div style='text-align:center; margin-bottom: 10px;'>{tag}</div>", unsafe_allow_html=True)
                    q = f"Nghĩa của <span style='font-size:2.5rem; color:#00a28f;'>{v_ref['cn']}</span> là gì?" if "vn" in tt else f"Chữ Hán của <span style='color:#00a28f;'>'{v_ref['vn']}'</span> là gì?"
                    st.markdown(f"<h3 style='text-align:center; margin-bottom:20px;'>{q}</h3>", unsafe_allow_html=True)
                    for c in task["choices"]:
                        st.markdown('<div class="mc-btn">', unsafe_allow_html=True)
                        if st.button(c, key=f"mc_{curr}_{c}", use_container_width=True): evaluate_answer(c, task, v_ref); st.rerun()
                        st.markdown('</div>', unsafe_allow_html=True)
                else:
                    tag = "<span class='badge-ready-learn'>KIỂM TRA GÕ TỪ MỚI</span>" if tt.startswith("learn") else "<span class='badge-ready-review'>ÔN TẬP GÕ TỪ</span>"
                    st.markdown(f"<div style='text-align:center; margin-bottom: 10px;'>{tag}</div>", unsafe_allow_html=True)
                    st.markdown(f"<h3 style='text-align:center;'>Tiếng Trung của <strong>'{v_ref['vn']}'</strong> là gì?</h3>", unsafe_allow_html=True)
                    with st.form(key=f"f_{curr}", clear_on_submit=True):
                        ans = st.text_input("Gõ đáp án:", placeholder="Nhập Hán tự...")
                        if st.form_submit_button("KIỂM TRA"): 
                            if ans: evaluate_answer(ans, task, v_ref); st.rerun()
                            else: st.warning("Chưa nhập đáp án!")
    elif gs["current_round"] >= 4:
        st.markdown("<h2 style='text-align:center;color:#00a28f;margin-top:50px;'>🎉 XONG RỒI! 🎉</h2>", unsafe_allow_html=True); st.balloons()
        if st.button("🔙 VỀ TRANG CHỦ", use_container_width=True):
            gs["current_round"]=0; gs["current_index"]=0; change_page("Trang Chủ"); save_current_state(); st.rerun()

# --- 5. AUTO-FOCUS VÀ NHẤN ENTER ĐỂ TIẾP TỤC ---
if not gs.get("show_answer", False):
    # Focus vào ô nhập chữ (Typing)
    components.html(f"<script id='focus-script-{time.time()}'>setTimeout(function(){{const i=window.parent.document.querySelectorAll('input[type=\"text\"]');if(i.length>0)i[i.length-1].focus();}},150);</script>", height=0, width=0)
else:
    # MỚI: Tự động Focus vào nút màu vàng (TIẾP TỤC) để người dùng gõ phím Enter là qua câu luôn
    components.html(f"<script id='focus-btn-{time.time()}'>setTimeout(function(){{const b=window.parent.document.querySelectorAll('button[kind=\"primary\"]');if(b.length>0)b[b.length-1].focus();}},150);</script>", height=0, width=0)
