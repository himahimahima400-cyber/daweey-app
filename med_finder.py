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
