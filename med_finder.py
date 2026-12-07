import math
import sqlite3
import folium
import streamlit as st
from streamlit_folium import st_folium
from streamlit_js_eval import get_geolocation

# ==========================================
# إعدادات الصفحة ورقم فودافون كاش
# ==========================================
st.set_page_config(
    page_title="دوائي القريب | منصة البحث عن الأدوية الناقصة",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ضع رقم فودافون كاش الخاص بك هنا:
VODAFONE_CASH_NUMBER = "010XXXXXXXX"

# قائمة المناطق الجاهزة (بديل سريع في حالة عدم تفعيل الـ GPS)
AREAS = {
    "مصر الجديدة (روكسي / الكوربة)": (30.0910, 31.3200),
    "منشية البكري / الخليفة المأمون": (30.0860, 31.3120),
    "مدينة نصر (عباس العقاد)": (30.0561, 31.3301),
    "المعادي": (29.9602, 31.2569),
    "الدقي / المهندسين": (30.0385, 31.2118),
    "وسط البلد": (30.0444, 31.2357),
}

# ==========================================
# التنسيق الجمالي (تطبيق موبايل/ويب عصري)
# ==========================================
st.markdown(
    """
<style>
@import url('https://googleapis.com');

html, body, [class*="css"] {
    font-family: 'Cairo', sans-serif !important;
    direction: rtl;
    text-align: right;
}

.stApp {
    background: linear-gradient(135deg, #f4f9fd 0%, #ebf7f2 100%);
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0a3d62 0%, #1e3799 100%);
}
[data-testid="stSidebar"] * {
    color: #ffffff !important;
}

.hero-box {
    background: linear-gradient(120deg, #0a3d62 0%, #00897b 100%);
    padding: 26px 30px;
    border-radius: 20px;
    color: white;
    box-shadow: 0 10px 25px rgba(10, 61, 98, 0.16);
    margin-bottom: 22px;
}
.hero-box h1 {
    color: #ffffff !important;
    font-size: 2rem;
    font-weight: 800;
    margin: 0 0 6px 0;
}
.hero-box p {
    color: #e0f2f1 !important;
    font-size: 1.05rem;
    margin: 0;
}

.pharm-card {
    background-color: #ffffff;
    border-radius: 16px;
    padding: 18px 22px;
    margin-bottom: 16px;
    border-right: 6px solid #00897b;
    box-shadow: 0 5px 15px rgba(0, 0, 0, 0.06);
}
.pharm-card-featured {
    background: linear-gradient(135deg, #fffef7 0%, #fff8e1 100%);
    border-right: 6px solid #f39c12;
}
.pharm-header {
    font-size: 1.25rem;
    font-weight: 800;
    color: #0a3d62;
    margin-bottom: 8px;
}
.badge-gold {
    background-color: #f39c12;
    color: #ffffff;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 700;
    margin-right: 6px;
}
.badge-km {
    background-color: #e1f5fe;
    color: #0277bd;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.82rem;
    font-weight: 700;
}
.info-line {
    margin: 5px 0;
    font-size: 0.98rem;
    color: #333333;
}
.gps-link {
    display: inline-block;
    background: linear-gradient(90deg, #00897b 0%, #00695c 100%);
    color: #ffffff !important;
    padding: 9px 20px;
    border-radius: 10px;
    text-decoration: none;
    font-weight: 700;
    margin-top: 10px;
    box-shadow: 0 4px 10px rgba(0, 137, 123, 0.25);
}

.stTextInput input, .stSelectbox div[data-baseweb="select"] {
    border-radius: 12px !important;
    border: 1.5px solid #b3e5fc !important;
    background-color: #ffffff !important;
}
.stButton > button {
    border-radius: 12px !important;
    background: linear-gradient(90deg, #0a3d62 0%, #1e3799 100%) !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    padding: 10px 20px !important;
    border: none !important;
    width: 100%;
}
</style>
""",
    unsafe_allow_html=True,
)


def calculate_distance(lat1, lon1, lat2, lon2):
  R = 6371.0
  dlat = math.radians(lat2 - lat1)
  dlon = math.radians(lon2 - lon1)
  a = (
      math.sin(dlat / 2) ** 2
      + math.cos(math.radians(lat1))
      * math.cos(math.radians(lat2))
      * math.sin(dlon / 2) ** 2
  )
  c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
  return round(R * c, 2)


# ==========================================
# قاعدة البيانات
# ==========================================
conn = sqlite3.connect("pharmacy_finder_final.db", check_same_thread=False)
c = conn.cursor()

c.execute("""
    CREATE TABLE IF NOT EXISTS pharmacies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        phone TEXT,
        address TEXT,
        lat REAL,
        lon REAL,
        is_featured INTEGER DEFAULT 0
    )
""")

c.execute("""
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pharmacy_id INTEGER,
        med_name TEXT,
        price TEXT,
        added_by TEXT,
        status TEXT,
        FOREIGN KEY(pharmacy_id) REFERENCES pharmacies(id)
    )
""")
conn.commit()

c.execute("SELECT COUNT(*) FROM pharmacies")
if c.fetchone()[0] == 0:
  sample_pharmacies = [
      (
          "صيدلية الأمل",
          "0100000001",
          "شارع الخليفة المأمون - مصر الجديدة",
          30.0885,
          31.3180,
          1,
      ),
      (
          "صيدلية الشفاء",
          "0100000002",
          "ميدان روكسي - مصر الجديدة",
          30.0920,
          31.3155,
          0,
      ),
      (
          "صيدلية النور",
          "0100000003",
          "شارع الأهرام - الكوربة",
          30.0915,
          31.3250,
          0,
      ),
  ]
  c.executemany(
      "INSERT INTO pharmacies (name, phone, address, lat, lon, is_featured)"
      " VALUES (?, ?, ?, ?, ?, ?)",
      sample_pharmacies,
  )

  sample_meds = [
      (1, "أوجمنتين 1 جم", "135 جنيه", "الصيدلية", "متوفر"),
      (1, "بانادول إكسترا", "45 جنيه", "الصيدلية", "متوفر"),
      (2, "أوجمنتين 1 جم", "135 جنيه", "مساهمة مجتمعية", "متوفر"),
      (2, "كونكور 5 مجم", "80 جنيه", "الصيدلية", "متوفر"),
      (3, "إنسولين لانتوس", "520 جنيه", "الصيدلية", "متوفر"),
  ]
  c.executemany(
      "INSERT INTO inventory (pharmacy_id, med_name, price, added_by, status)"
      " VALUES (?, ?, ?, ?, ?)",
      sample_meds,
  )
  conn.commit()

# ==========================================
# القائمة العلوية للتنقل السريع (أسهل للموبايل)
# ==========================================
st.markdown(
    '<div class="hero-box">'
    "<h1>💊 دوائي القريب</h1>"
    "<p>ابحث عن دوائك الناقص واعرف أقرب صيدلية متوفر فيها حالاً مع أسرع مسار"
    " GPS للوصول</p>"
    "</div>",
    unsafe_allow_html=True,
)

nav1, nav2, nav3 = st.columns(3)
if "page" not in st.session_state:
  st.session_state.page = "search"

with nav1:
  if st.button("🔍 ابحث عن دواء"):
    st.session_state.page = "search"
with nav2:
  if st.button("🤝 بلّغ عن دواء لقيته"):
    st.session_state.page = "crowd"
with nav3:
  if st.button("🏥 إدارة الصيدليات"):
    st.session_state.page = "pharmacy"

st.divider()

# ==========================================
# 1. شاشة البحث والخريطة (للمريض)
# ==========================================
if st.session_state.page == "search":
  col_s1, col_s2, col_s3 = st.columns([2.5, 1.5, 1])

  with col_s1:
    search_query = st.text_input(
        "🔍 اكتب اسم الدواء:",
        placeholder="مثال: أوجمنتين، كونكور، إنسولين...",
    )

  with col_s2:
    selected_area = st.selectbox("📍 أو اختر منطقتك:", list(AREAS.keys()))
    user_lat, user_lon = AREAS[selected_area]

  with col_s3:
    st.write("")
    st.write("")
    use_gps = st.checkbox("🛰️ تفعيل GPS تلقائي", value=True)

  # محاولة جلب موقع الـ GPS الحقيقي من المتصفح/الموبايل
  if use_gps:
    loc = get_geolocation()
    if loc and "coords" in loc:
      user_lat = loc["coords"]["latitude"]
      user_lon = loc["coords"]["longitude"]
      st.caption("✅ تم تحديد موقعك الحالي بدقة عبر الـ GPS")

  # تجهيز الخريطة
  m = folium.Map(
      location=[user_lat, user_lon], zoom_start=14, tiles="CartoDB positron"
  )
  folium.Marker(
      [user_lat, user_lon],
      tooltip="موقعك الحالي",
      icon=folium.Icon(color="blue", icon="user"),
  ).add_to(m)

  if search_query.strip():
    c.execute(
        """
            SELECT p.name, p.phone, p.address, p.lat, p.lon, p.is_featured, i.med_name, i.price, i.added_by
            FROM inventory i
            JOIN pharmacies p ON i.pharmacy_id = p.id
            WHERE i.med_name LIKE ? AND i.status = 'متوفر'
        """,
        (f"%{search_query.strip()}%",),
    )
    results = c.fetchall()
  else:
    c.execute(
        "SELECT name, phone, address, lat, lon, is_featured FROM pharmacies"
    )
    results = [
        (r[0], r[1], r[2], r[3], r[4], r[5], "جميع الأدوية المسجلة", "", "")
        for r in c.fetchall()
    ]

  if results:
    results_with_dist = []
    for r in results:
      dist = calculate_distance(user_lat, user_lon, r[3], r[4])
      results_with_dist.append((r[5], dist, r))
    results_with_dist.sort(key=lambda x: (-x[0], x[1]))

    # إضافة دبابيس الصيدليات على الخريطة
    for is_feat, dist, (
        p_name,
        phone,
        address,
        lat,
        lon,
        _,
        med_name,
        price,
        added_by,
    ) in results_with_dist:
      gmaps_url = (
          f"https://google.com{lat},{lon}"
      )
      star = "⭐ " if is_feat else ""
      pin_color = "orange" if is_feat else "green"

      popup_html = (
          '<div style="direction: rtl; text-align: right; width: 210px;'
          ' font-family: sans-serif;">'
          f'<h4 style="margin:0 0 5px 0; color:#0a3d62;">{star}{p_name}</h4>'
          f'<p style="margin:2px 0;"><b>الدواء:</b> {med_name}</p>'
          f'<p style="margin:2px 0;"><b>السعر:</b> {price}</p>'
          f'<p style="margin:2px 0;"><b>المسافة:</b> {dist} كم</p>'
          f'<p style="margin:2px 0;"><b>تليفون:</b> {phone}</p>'
          f'<a href="{gmaps_url}" target="_blank" style="background-color:'
          " #00897b; color: white; padding: 6px 12px; text-decoration: none;"
          ' border-radius: 6px; display: inline-block; margin-top: 6px;">🚗'
          " اذهب للصيدلية</a>"
          "</div>"
      )
      folium.Marker(
          [lat, lon],
          popup=folium.Popup(popup_html, max_width=250),
