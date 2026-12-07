import math, sqlite3, requests, folium, streamlit as st
from streamlit_folium import st_folium
from streamlit_js_eval import get_geolocation

st.set_page_config(page_title="دوائي القريب", page_icon="💊", layout="wide")

# ضع رقم فودافون كاش الخاص بك هنا:
VODAFONE_CASH_NUMBER = "010XXXXXXXX"

AREAS = {
    "مصر الجديدة (روكسي / الكوربة)": (30.0910, 31.3200),
    "منشية البكري / الخليفة المأمون": (30.0860, 31.3120),
    "مدينة نصر (عباس العقاد)": (30.0561, 31.3301),
    "المعادي": (29.9602, 31.2569),
    "الدقي / المهندسين": (30.0385, 31.2118),
    "وسط البلد": (30.0444, 31.2357),
}

st.markdown("""<style>
@import url('https://googleapis.com');
html, body, [class*="css"] { font-family: 'Tajawal', sans-serif !important; direction: rtl; text-align: right; }
.stApp { background-color: #f7fafc; }
.header-box { background: linear-gradient(135deg, #2b6cb0 0%, #319795 100%); padding: 28px; border-radius: 20px; color: #fff; margin-bottom: 24px; box-shadow: 0 4px 20px rgba(49,151,149,0.15); }
.header-box h1 { color: #fff !important; margin: 0 0 8px 0; font-size: 2rem; font-weight: 800; }
.header-box p { color: #e6fffa !important; margin: 0; font-size: 1.05rem; }
.card { background: #ffffff; border-radius: 16px; padding: 20px; margin-bottom: 16px; border: 1px solid #e2e8f0; border-right: 5px solid #319795; box-shadow: 0 2px 10px rgba(0,0,0,0.03); }
.card-gold { background: #fffff0; border-right: 5px solid #d69e2e; }
.tag-gold { background: #fefcbf; color: #975a16; padding: 4px 12px; border-radius: 20px; font-size: 0.8rem; font-weight: 700; }
.tag-dist { background: #ebf8ff; color: #2b6cb0; padding: 4px 12px; border-radius: 20px; font-size: 0.85rem; font-weight: 700; }
.route-info { background: #e6fffa; border: 1px solid #81e6d9; padding: 14px 18px; border-radius: 12px; color: #234e52; font-weight: 700; margin-bottom: 16px; }
.stButton > button { border-radius: 12px !important; background-color: #2b6cb0 !important; color: #fff !important; font-weight: 700 !important; padding: 10px !important; border: none !important; width: 100%; }
</style>""", unsafe_allow_html=True)

def calc_dist(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)

def get_route(lat1, lon1, lat2, lon2):
    try:
        r = requests.get(f"http://project-osrm.org{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson", timeout=4).json()
        if r.get("routes"):
            pts = [[lat, lon] for lon, lat in r["routes"][0]["geometry"]["coordinates"]]
            return pts, round(r["routes"][0]["distance"]/1000, 2), max(1, round(r["routes"][0]["duration"]/60))
    except Exception:
        pass
    return [[lat1, lon1], [lat2, lon2]], calc_dist(lat1, lon1, lat2, lon2), 5

conn = sqlite3.connect("dawaey_clean.db", check_same_thread=False)
c = conn.cursor()
c.execute("CREATE TABLE IF NOT EXISTS pharmacies (id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT, lat REAL, lon REAL, feat INTEGER DEFAULT 0)")
c.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY, pid INTEGER, med TEXT, price TEXT, src TEXT)")
conn.commit()

if c.execute("SELECT COUNT(*) FROM pharmacies").fetchone()[0] == 0:
    c.executemany("INSERT INTO pharmacies (name, phone, address, lat, lon, feat) VALUES (?,?,?,?,?,?)", [
        ("صيدلية الأمل", "0100000001", "شارع الخليفة المأمون - مصر الجديدة", 30.0885, 31.3180, 1),
        ("صيدلية الشفاء", "0100000002", "ميدان روكسي - مصر الجديدة", 30.0920, 31.3155, 0),
        ("صيدلية النور", "0100000003", "شارع الأهرام - الكوربة", 30.0915, 31.3250, 0),
    ])
    c.executemany("INSERT INTO inventory (pid, med, price, src) VALUES (?,?,?,?)", [
        (1, "أوجمنتين 1 جم", "135 جنيه", "الصيدلية"),
        (1, "بانادول إكسترا", "45 جنيه", "الصيدلية"),
        (2, "أوجمنتين 1 جم", "135 جنيه", "مساهمة مجتمعية"),
        (2, "كونكور 5 مجم", "80 جنيه", "الصيدلية"),
        (3, "إنسولين لانتوس", "520 جنيه", "الصيدلية"),
    ])
    conn.commit()
st.markdown('<div class="header-box"><h1>💊 دوائي القريب</h1><p>منصة هادئة وسريعة للوصول لأقرب صيدلية يتوفر بها دوائك الناقص</p></div>', unsafe_allow_html=True)

tab_search, tab_crowd, tab_pharm = st.tabs(["🔍 ابحث عن دواء", "🤝 بلّغ عن دواء لقيته", "🏥 بوابة الصيدليات"])

if "route_target" not in st.session_state:
    st.session_state.route_target = None

with tab_search:
    col1, col2, col3 = st.columns([2.5, 1.5, 1])
    q = col1.text_input("اسم الدواء:", placeholder="اكتب اسم الدواء هنا...")
    area = col2.selectbox("منطقتك:", list(AREAS.keys()))
    ulat, ulon = AREAS[area]
    col3.write(""); col3.write("")
    if col3.checkbox("🛰️ GPS تلقائي", value=True):
        loc = get_geolocation()
        if loc and "coords" in loc:
            ulat, ulon = loc["coords"]["latitude"], loc["coords"]["longitude"]

    m = folium.Map(location=[ulat, ulon], zoom_start=15, tiles="CartoDB positron")
    folium.Marker([ulat, ulon], tooltip="موقعك الحالي", icon=folium.Icon(color="blue", icon="user")).add_to(m)

    if st.session_state.route_target:
        tname, tlat, tlon, taddr = st.session_state.route_target
        pts, km, mins = get_route(ulat, ulon, tlat, tlon)
        folium.PolyLine(pts, color="#2b6cb0", weight=6, opacity=0.85).add_to(m)
        st.markdown(f'<div class="route-info">🧭 المسار إلى {tname} ({taddr}) — المسافة: {km} كم | الوقت: {mins} دقائق</div>', unsafe_allow_html=True)
        if st.button("إغلاق المسار"):
            st.session_state.route_target = None
            st.rerun()

    if q.strip():
        rows = c.execute("SELECT p.id, p.name, p.phone, p.address, p.lat, p.lon, p.feat, i.med, i.price, i.src FROM inventory i JOIN pharmacies p ON i.pid=p.id WHERE i.med LIKE ?", (f"%{q.strip()}%",)).fetchall()
    else:
        rows = [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], "", "", "") for r in c.execute("SELECT id, name, phone, address, lat, lon, feat FROM pharmacies").fetchall()]

    if rows:
        ranked = sorted([(r[6], calc_dist(ulat, ulon, r[4], r[5]), r) for r in rows], key=lambda x: (-x[0], x[1]))
        for feat, dist, (pid, pname, phone, addr, lat, lon, _, med, price, src) in ranked:
            folium.Marker([lat, lon], tooltip=f"{pname} ({dist} كم)", icon=folium.Icon(color="orange" if feat else "green", icon="plus-sign")).add_to(m)

        st_folium(m, use_container_width=True, height=380)

        for idx, (feat, dist, (pid, pname, phone, addr, lat, lon, _, med, price, src)) in enumerate(ranked):
            cls = "card card-gold" if feat else "card"
            badge = '<span class="tag-gold">⭐ مميزة</span>' if feat else ""
            med_html = f"<p style='margin:6px 0;'>💊 <b>الدواء:</b> {med} &nbsp;|&nbsp; 💰 <b>السعر:</b> {price} &nbsp;|&nbsp; 📝 <b>المصدر:</b> {src}</p>" if q.strip() else ""
            st.markdown(f'<div class="{cls}"><h4 style="margin:0 0 8px 0; color:#1a365d;">🏥 {pname} {badge} <span class="tag-dist">📏 {dist} كم</span></h4>{med_html}<p style="margin:0; color:#4a5568;">📍 {addr} &nbsp;|&nbsp; 📞 {phone}</p></div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            if b1.button(f"🧭 ارسم الطريق إلى {pname}", key=f"r_{pid}_{idx}"):
                st.session_state.route_target = (pname, lat, lon, addr)
                st.rerun()
            b2.link_button("🗺️ فتح في خرائط جوجل", f"https://google.com{lat},{lon}", use_container_width=True)
    else:
        st.info("هذا الدواء غير مسجل حالياً. يمكنك إضافته من تبويب (بلّغ عن دواء لقيته).")
        st_folium(m, use_container_width=True, height=350)

with tab_crowd:
    st.subheader("🤝 ساهم بمعلومة وساعد مريض")
    pharms = {f"{n} — {a}": i for i, n, a in c.execute("SELECT id, name, address FROM pharmacies").fetchall()}
    with st.form("crowd_f", clear_on_submit=True):
        sel = st.selectbox("اختر الصيدلية:", list(pharms.keys()))
        med = st.text_input("اسم الدواء المتوفر:")
        price = st.text_input("السعر (اختياري):")
        if st.form_submit_button("📢 نشر البلاغ") and med:
            c.execute("INSERT INTO inventory (pid, med, price, src) VALUES (?,?,?,'مساهمة مجتمعية')", (pharms[sel], med, price or "السعر الرسمي"))
            conn.commit()
            st.success("✅ شكراً لمساهمتك! تم نشر الدواء على الخريطة.")

with tab_pharm:
    sub1, sub2, sub3 = st.tabs(["➕ تحديث الأدوية", "🏥 تسجيل صيدلية", "⭐ الاشتراك المميز"])
    with sub1:
        pdict = {n: i for i, n in c.execute("SELECT id, name FROM pharmacies").fetchall()}
        sp = st.selectbox("اختر صيدليتك:", list(pdict.keys()))
        if sp:
            pid = pdict[sp]
            with st.form("add_f", clear_on_submit=True):
                mn, mp = st.text_input("اسم الدواء"), st.text_input("السعر")
                if st.form_submit_button("✅ إضافة للقائمة") and mn:
                    c.execute("INSERT INTO inventory (pid, med, price, src) VALUES (?,?,?,'الصيدلية')", (pid, mn, mp))
                    conn.commit(); st.rerun()
            for mid, mname, mprice in c.execute("SELECT id, med, price FROM inventory WHERE pid=?", (pid,)).fetchall():
                ca, cb = st.columns([4, 1])
                ca.write(f"💊 **{mname}** ({mprice})")
                if cb.button("حذف", key=f"del_{mid}"):
                    c.execute("DELETE FROM inventory WHERE id=?", (mid,))
                    conn.commit(); st.rerun()
    with sub2:
        st.write("اضغط على موقع الصيدلية على الخريطة:")
        rmap = st_folium(folium.Map(location=[30.0875, 31.3242], zoom_start=15, tiles="CartoDB positron"), use_container_width=True, height=320, key="rmap")
        if rmap and rmap.get("last_clicked"):
            plat, plon = rmap["last_clicked"]["lat"], rmap["last_clicked"]["lng"]
            st.success("✅ تم تحديد الموقع بنجاح!")
            with st.form("reg_f", clear_on_submit=True):
                pn, pp, pa = st.text_input("اسم الصيدلية"), st.text_input("التليفون"), st.text_input("العنوان")
                if st.form_submit_button("💾 حفظ الصيدلية") and pn and pp:
                    c.execute("INSERT INTO pharmacies (name, phone, address, lat, lon, feat) VALUES (?,?,?,?,?,0)", (pn, pp, pa, plat, plon))
                    conn.commit(); st.success("🎉 تم تسجيل الصيدلية!")
    with sub3:
        st.info(f"💳 **الاشتراك الشهري: 100 جنيه**\n\nللتحويل عبر **فودافون كاش** على رقم: **{VODAFONE_CASH_NUMBER}**")
        with st.form("pay_f"):
            st.text_input("اسم الصيدلية")
            st.text_input("الرقم المحول منه")
            if st.form_submit_button("📩 إرسال تأكيد التحويل"):
                st.success("تم استلام طلبك بنجاح!")
