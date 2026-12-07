import math, sqlite3, requests, folium, streamlit as st
from streamlit_folium import st_folium
from streamlit_js_eval import get_geolocation

st.set_page_config(page_title="دوائي القريب | ملاحة حية", page_icon="💊", layout="wide")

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
html, body, [class*="css"] { font-family: 'Cairo', sans-serif !important; direction: rtl; text-align: right; }
.stApp { background: linear-gradient(135deg, #f4f9fd 0%, #ebf7f2 100%); }
.hero-box { background: linear-gradient(120deg, #0a3d62 0%, #00897b 100%); padding: 24px; border-radius: 18px; color: white; margin-bottom: 18px; }
.hero-box h1 { color: #ffffff !important; margin: 0 0 5px 0; font-size: 1.9rem; }
.pharm-card { background: #fff; border-radius: 14px; padding: 16px 20px; margin-bottom: 12px; border-right: 6px solid #00897b; box-shadow: 0 4px 12px rgba(0,0,0,0.06); }
.pharm-card-feat { background: #fffdf5; border-right: 6px solid #f39c12; }
.badge-gold { background: #f39c12; color: #fff; padding: 3px 10px; border-radius: 15px; font-size: 0.8rem; }
.badge-km { background: #e1f5fe; color: #0277bd; padding: 3px 10px; border-radius: 15px; font-size: 0.8rem; font-weight: 700; }
.route-banner { background: #e8f5e9; border: 2px solid #00897b; padding: 14px; border-radius: 12px; margin-bottom: 15px; color: #004d40; font-weight: 700; }
.stButton > button { border-radius: 10px !important; background: #0a3d62 !important; color: #fff !important; font-weight: 700 !important; width: 100%; }
</style>""", unsafe_allow_html=True)

def calc_dist(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)

def get_live_route(lat1, lon1, lat2, lon2):
    try:
        url = f"http://project-osrm.org{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson"
        res = requests.get(url, timeout=5).json()
        if res.get("routes"):
            coords = res["routes"][0]["geometry"]["coordinates"]
            return [[lat, lon] for lon, lat in coords], round(res["routes"][0]["distance"]/1000, 2), max(1, round(res["routes"][0]["duration"]/60))
    except Exception:
        pass
    return [[lat1, lon1], [lat2, lon2]], calc_dist(lat1, lon1, lat2, lon2), 5

conn = sqlite3.connect("pharmacy_live.db", check_same_thread=False)
c = conn.cursor()
c.execute("CREATE TABLE IF NOT EXISTS pharmacies (id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT, lat REAL, lon REAL, is_feat INTEGER DEFAULT 0)")
c.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY, pharm_id INTEGER, med TEXT, price TEXT, by TEXT, status TEXT)")
conn.commit()

if c.execute("SELECT COUNT(*) FROM pharmacies").fetchone()[0] == 0:
    c.executemany("INSERT INTO pharmacies (name, phone, address, lat, lon, is_feat) VALUES (?,?,?,?,?,?)", [
        ("صيدلية الأمل", "0100000001", "شارع الخليفة المأمون - مصر الجديدة", 30.0885, 31.3180, 1),
        ("صيدلية الشفاء", "0100000002", "ميدان روكسي - مصر الجديدة", 30.0920, 31.3155, 0),
        ("صيدلية النور", "0100000003", "شارع الأهرام - الكوربة", 30.0915, 31.3250, 0),
    ])
    c.executemany("INSERT INTO inventory (pharm_id, med, price, by, status) VALUES (?,?,?,?,?)", [
        (1, "أوجمنتين 1 جم", "135 جنيه", "الصيدلية", "متوفر"),
        (1, "بانادول إكسترا", "45 جنيه", "الصيدلية", "متوفر"),
        (2, "أوجمنتين 1 جم", "135 جنيه", "مساهمة مجتمعية", "متوفر"),
        (2, "كونكور 5 مجم", "80 جنيه", "الصيدلية", "متوفر"),
        (3, "إنسولين لانتوس", "520 جنيه", "الصيدلية", "متوفر"),
    ])
    conn.commit()

st.markdown('<div class="hero-box"><h1>💊 دوائي القريب (خريطة حية)</h1><p>حدد وجهتك وشاهد مسار الشوارع الحقيقي للوصول لأقرب صيدلية مباشرة</p></div>', unsafe_allow_html=True)

if "page" not in st.session_state: st.session_state.page = "search"
if "target_pharm" not in st.session_state: st.session_state.target_pharm = None

n1, n2, n3 = st.columns(3)
if n1.button("🔍 ابحث عن دواء"): st.session_state.page = "search"
if n2.button("🤝 بلّغ عن دواء لقيته"): st.session_state.page = "crowd"
if n3.button("🏥 إدارة الصيدليات"): st.session_state.page = "pharm"
st.divider()

if st.session_state.page == "search":
    c1, c2, c3 = st.columns([2.5, 1.5, 1])
    q = c1.text_input("🔍 اكتب اسم الدواء:", placeholder="مثال: أوجمنتين، كونكور، إنسولين...")
    area = c2.selectbox("📍 منطقتك:", list(AREAS.keys()))
    ulat, ulon = AREAS[area]
    c3.write(""); c3.write("")
    if c3.checkbox("🛰️ GPS حي", value=True):
        loc = get_geolocation()
        if loc and "coords" in loc:
            ulat, ulon = loc["coords"]["latitude"], loc["coords"]["longitude"]

    m = folium.Map(location=[ulat, ulon], zoom_start=15, tiles="OpenStreetMap")
    folium.Marker([ulat, ulon], tooltip="📍 موقعك الحالي", icon=folium.Icon(color="blue", icon="user")).add_to(m)

    if st.session_state.target_pharm:
        t_name, t_lat, t_lon, t_addr = st.session_state.target_pharm
        pts, r_km, r_min = get_live_route(ulat, ulon, t_lat, t_lon)
        folium.PolyLine(pts, color="#0d47a1", weight=6, opacity=0.85, tooltip="مسار الوصول").add_to(m)
        st.markdown(f'<div class="route-banner">🧭 جاري التوجيه إلى: {t_name} ({t_addr}) — المسافة الفعلية: {r_km} كم | الوقت المتوقع: {r_min} دقائق</div>', unsafe_allow_html=True)
        if st.button("❌ إلغاء المسار الحالي"):
            st.session_state.target_pharm = None
            st.rerun()

    if q.strip():
        rows = c.execute("SELECT p.id, p.name, p.phone, p.address, p.lat, p.lon, p.is_feat, i.med, i.price, i.by FROM inventory i JOIN pharmacies p ON i.pharm_id=p.id WHERE i.med LIKE ? AND i.status='متوفر'", (f"%{q.strip()}%",)).fetchall()
    else:
        rows = [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], "", "", "") for r in c.execute("SELECT id, name, phone, address, lat, lon, is_feat FROM pharmacies").fetchall()]

    if rows:
        ranked = sorted([(r[6], calc_dist(ulat, ulon, r[4], r[5]), r) for r in rows], key=lambda x: (-x[0], x[1]))
        for feat, dist, (pid, pname, phone, addr, lat, lon, _, med, price, by) in ranked:
            folium.Marker([lat, lon], tooltip=f"🏥 {pname} ({dist} كم)", icon=folium.Icon(color="orange" if feat else "green", icon="plus-sign")).add_to(m)

        st_folium(m, use_container_width=True, height=400)

        st.subheader(f"📋 الصيدليات المتاحة ({len(ranked)})")
        for idx, (feat, dist, (pid, pname, phone, addr, lat, lon, _, med, price, by)) in enumerate(ranked):
            cls = "pharm-card pharm-card-feat" if feat else "pharm-card"
            badge = '<span class="badge-gold">⭐ مميزة</span>' if feat else ""
            med_txt = f"<div>💊 <b>الدواء:</b> {med} | 💰 <b>السعر:</b> {price} | 📝 <b>المصدر:</b> {by}</div>" if q.strip() else ""
            st.markdown(f'<div class="{cls}"><h4>🏥 {pname} {badge} <span class="badge-km">📏 {dist} كم</span></h4>{med_txt}<div>📍 <b>العنوان:</b> {addr} | 📞 <b>تليفون:</b> {phone}</div></div>', unsafe_allow_html=True)
            b1, b2 = st.columns(2)
            if b1.button(f"🧭 ارسم الطريق الحي إلى {pname}", key=f"go_{pid}_{idx}"):
                st.session_state.target_pharm = (pname, lat, lon, addr)
                st.rerun()
            b2.link_button("🗺️ فتح في تطبيق الخرائط الخارجي", f"https://google.com{lat},{lon}", use_container_width=True)
    else:
        st.warning("⚠️ هذا الدواء غير مسجل حالياً في الصيدليات القريبة.")
        st_folium(m, use_container_width=True, height=350)

elif st.session_state.page == "crowd":
    st.subheader("🤝 بلّغ عن دواء ناقص لقيته")
    pharms = {f"{n} — {a}": i for i, n, a in c.execute("SELECT id, name, address FROM pharmacies").fetchall()}
    with st.form("crowd", clear_on_submit=True):
        sel = st.selectbox("اختر الصيدلية:", list(pharms.keys()))
        med = st.text_input("اسم الدواء المتوفر:")
        price = st.text_input("السعر (اختياري):")
        if st.form_submit_button("📢 نشر البلاغ الآن") and med:
            c.execute("INSERT INTO inventory (pharm_id, med, price, by, status) VALUES (?,?,?,'مساهمة مجتمعية','متوفر')", (pharms[sel], med, price or "السعر الرسمي"))
            conn.commit()
            st.success("✅ جزاك الله خيراً! تم إضافة الدواء للخريطة فوراً.")

elif st.session_state.page == "pharm":
    t1, t2, t3 = st.tabs(["➕ إدارة الأدوية", "🏥 تسجيل صيدلية", "⭐ الاشتراك المميز"])
    with t1:
        pdict = {n: i for i, n in c.execute("SELECT id, name FROM pharmacies").fetchall()}
        sp = st.selectbox("اختر صيدليتك:", list(pdict.keys()))
        if sp:
            pid = pdict[sp]
            with st.form("add_m", clear_on_submit=True):
                mname, mprice = st.text_input("اسم الدواء"), st.text_input("السعر")
                if st.form_submit_button("✅ إضافة") and mname:
                    c.execute("INSERT INTO inventory (pharm_id, med, price, by, status) VALUES (?,?,?,'الصيدلية','متوفر')", (pid, mname, mprice))
                    conn.commit(); st.rerun()
            items = c.execute("SELECT id, med, price FROM inventory WHERE pharm_id=? AND status='متوفر'", (pid,)).fetchall()
            for mid, mn, mp in items:
                ca, cb = st.columns([4, 1])
                ca.info(f"💊 **{mn}** ({mp})")
                if cb.button("❌ خلص", key=f"d_{mid}"):
                    c.execute("DELETE FROM inventory WHERE id=?", (mid,))
                    conn.commit(); st.rerun()
        with t2:
        st.info("👆 اضغط على مكان الصيدلية بدقة على خريطة الشوارع:")
        rmap = st_folium(folium.Map(location=[30.0875, 31.3242], zoom_start=15, tiles="OpenStreetMap"), use_container_width=True, height=340, key="rmap")
        if rmap and rmap.get("last_clicked"):
            plat, plon = rmap["last_clicked"]["lat"], rmap["last_clicked"]["lng"]
            st.success("✅ تم تحديد موقع الصيدلية بدقة!")
            with st.form("reg_p", clear_on_submit=True):
                pn, pp, pa = st.text_input("اسم الصيدلية"), st.text_input("التليفون"), st.text_input("العنوان")
                if st.form_submit_button("💾 حفظ الصيدلية") and pn and pp:
                    c.execute("INSERT INTO pharmacies (name, phone, address, lat, lon, is_feat) VALUES (?,?,?,?,?,0)", (pn, pp, pa, plat, plon))
                    conn.commit()
                    st.success("🎉 تم تسجيل الصيدلية!")

    with t3:
        st.info(f"💳 **الاشتراك الشهري: 100 جنيه**\n\nللتحويل عبر **فودافون كاش** على رقم: **{VODAFONE_CASH_NUMBER}**")
        with st.form("pay"):
            st.text_input("اسم الصيدلية")
            st.text_input("الرقم المحول منه")
            if st.form_submit_button("📩 إرسال تأكيد التحويل"):
                st.success("تم استلام طلبك! سيتم تفعيل الباقة الذهبية خلال دقائق.")
