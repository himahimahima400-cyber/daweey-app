import math
import sqlite3
import folium
import streamlit as st
from streamlit_folium import st_folium

# ==========================================
# إعدادات الصفحة ورقم فودافون كاش
# ==========================================
st.set_page_config(
    page_title="دوائي القريب | منصة البحث عن الأدوية الناقصة",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ضع رقم فودافون كاش الخاص بك بين علامتي التنصيص في السطر التالي:
VODAFONE_CASH_NUMBER = "010XXXXXXXX"

# ==========================================
# التنسيق الجمالي وتحسين الرسومات والمسافات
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
    padding: 32px 35px;
    border-radius: 20px;
    color: white;
    box-shadow: 0 10px 25px rgba(10, 61, 98, 0.18);
    margin-bottom: 28px;
}
.hero-box h1 {
    color: #ffffff !important;
    font-size: 2.3rem;
    font-weight: 800;
    margin: 0 0 10px 0;
}
.hero-box p {
    color: #e0f2f1 !important;
    font-size: 1.15rem;
    margin: 0;
}

.stat-card {
    background: #ffffff;
    padding: 18px;
    border-radius: 15px;
    text-align: center;
    box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    border-bottom: 4px solid #00897b;
    margin-bottom: 20px;
}
.stat-num {
    font-size: 1.8rem;
    font-weight: 800;
    color: #0a3d62;
}
.stat-label {
    font-size: 0.95rem;
    color: #555555;
    font-weight: 600;
}

.pharm-card {
    background-color: #ffffff;
    border-radius: 16px;
    padding: 20px 24px;
    margin-bottom: 18px;
    border-right: 6px solid #00897b;
    box-shadow: 0 5px 15px rgba(0, 0, 0, 0.06);
}
.pharm-card-featured {
    background: linear-gradient(135deg, #fffef7 0%, #fff8e1 100%);
    border-right: 6px solid #f39c12;
}
.pharm-header {
    font-size: 1.3rem;
    font-weight: 800;
    color: #0a3d62;
    margin-bottom: 10px;
}
.badge-gold {
    background-color: #f39c12;
    color: #ffffff;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 0.8rem;
    font-weight: 700;
    margin-right: 8px;
}
.badge-km {
    background-color: #e1f5fe;
    color: #0277bd;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 0.85rem;
    font-weight: 700;
}
.info-line {
    margin: 6px 0;
    font-size: 1rem;
    color: #333333;
}
.gps-link {
    display: inline-block;
    background: linear-gradient(90deg, #00897b 0%, #00695c 100%);
    color: #ffffff !important;
    padding: 10px 22px;
    border-radius: 10px;
    text-decoration: none;
    font-weight: 700;
    margin-top: 12px;
    box-shadow: 0 4px 10px rgba(0, 137, 123, 0.25);
}

.stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"] {
    border-radius: 12px !important;
    border: 1.5px solid #b3e5fc !important;
    background-color: #ffffff !important;
    padding: 10px !important;
}
.stButton > button {
    border-radius: 12px !important;
    background: linear-gradient(90deg, #0a3d62 0%, #1e3799 100%) !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    padding: 10px 24px !important;
    border: none !important;
    width: 100%;
}
</style>
""",
    unsafe_allow_html=True,
)


# ==========================================
# دالة حساب المسافة بالكيلومتر
# ==========================================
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
# قاعدة البيانات والبيانات الأولية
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
# القائمة الجانبية
# ==========================================
st.sidebar.markdown("## 💊 دوائي القريب")
st.sidebar.markdown("دليلك السريع للوصول للأدوية الناقصة في أقرب صيدلية حولك.")
st.sidebar.divider()
mode = st.sidebar.radio(
    "اختر الخدمة المطلوبة:",
    [
        "🔍 البحث عن دواء (للمريض)",
        "🤝 بلّغ عن دواء لقيته (مساهمة)",
        "🏥 لوحة تحكم الصيدلية",
    ],
)

# ==========================================
# 1. شاشة المريض (البحث والخريطة)
# ==========================================
if mode == "🔍 البحث عن دواء (للمريض)":
  st.markdown(
      '<div class="hero-box">'
      "<h1>💊 دوائي القريب</h1>"
      "<p>ابحث عن دوائك الناقص واعرف أقرب صيدلية متوفر فيها حالاً مع أسرع مسار"
      " للوصول</p>"
      "</div>",
      unsafe_allow_html=True,
  )

  # شريط إحصائيات سريع
  c.execute("SELECT COUNT(*) FROM pharmacies")
  total_pharms = c.fetchone()[0]
  c.execute("SELECT COUNT(*) FROM inventory WHERE status = 'متوفر'")
  total_meds = c.fetchone()[0]

  s1, s2, s3 = st.columns(3)
  with s1:
    st.markdown(
        f'<div class="stat-card"><div class="stat-num">{total_pharms}</div><div'
        ' class="stat-label">🏥 صيدلية مسجلة</div></div>',
        unsafe_allow_html=True,
    )
  with s2:
    st.markdown(
        f'<div class="stat-card"><div class="stat-num">{total_meds}</div><div'
        ' class="stat-label">💊 دواء متوفر حالياً</div></div>',
        unsafe_allow_html=True,
    )
  with s3:
    st.markdown(
        '<div class="stat-card"><div class="stat-num">24/7</div><div'
        ' class="stat-label">⚡ تحديث لحظي ومباشر</div></div>',
        unsafe_allow_html=True,
    )

  # شريط البحث والموقع
  col_search, col_lat, col_lon = st.columns([3, 1, 1])
  with col_search:
    search_query = st.text_input(
        "🔍 اكتب اسم الدواء الذي تبحث عنه:",
        placeholder="مثال: أوجمنتين، كونكور، إنسولين...",
    )
  with col_lat:
    user_lat = st.number_input("خط العرض (موقعك)", value=30.0860, format="%.4f")
  with col_lon:
    user_lon = st.number_input("خط الطول (موقعك)", value=31.3120, format="%.4f")

  st.write("")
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

    col_map, col_list = st.columns([1.2, 1], gap="large")

    with col_map:
      st.subheader("🗺️ خريطة الصيدليات المتاحة")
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

