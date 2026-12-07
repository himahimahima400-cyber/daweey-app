import math
import sqlite3
import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="دوائي القريب | منصة البحث عن الأدوية الناقصة",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    @import url('https://googleapis.com');

    html, body, [class*="css"] {
        font-family: 'Cairo', sans-serif;
        direction: rtl;
        text-align: right;
    }

    .stApp {
        background: linear-gradient(135deg, #f0f7ff 0%, #e6f4ea 100%);
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d47a1 0%, #1565c0 100%);
        color: white;
    }
    [data-testid="stSidebar"] * {
        color: white !important;
    }

    .hero-banner {
        background: linear-gradient(90deg, #1565c0 0%, #00897b 100%);
        padding: 25px 30px;
        border-radius: 16px;
        color: white;
        box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
        margin-bottom: 25px;
        text-align: right;
    }
    .hero-banner h1 {
        color: white !important;
        margin: 0;
        font-size: 2.1rem;
        font-weight: 700;
    }
    .hero-banner p {
        color: #e0f2f1 !important;
        margin-top: 8px;
        font-size: 1.1rem;
    }

    .pharm-card {
        background-color: #ffffff;
        border-radius: 14px;
        padding: 18px 20px;
        margin-bottom: 15px;
        border-right: 6px solid #00897b;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
    }
    .pharm-card-featured {
        background: linear-gradient(135deg, #fffdf5 0%, #fff8e1 100%);
        border-right: 6px solid #ffb300;
    }
    .pharm-title {
        font-size: 1.25rem;
        font-weight: 700;
        color: #0d47a1;
        margin-bottom: 6px;
    }
    .badge-featured {
        background-color: #ffb300;
        color: #212121;
        padding: 3px 10px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 700;
        margin-right: 8px;
    }
    .badge-dist {
        background-color: #e3f2fd;
        color: #1565c0;
        padding: 3px 10px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .gps-btn {
        display: inline-block;
        background: linear-gradient(90deg, #00897b 0%, #00695c 100%);
        color: white !important;
        padding: 8px 18px;
        border-radius: 8px;
        text-decoration: none;
        font-weight: 600;
        margin-top: 10px;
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


conn = sqlite3.connect("pharmacy_finder_v2.db", check_same_thread=False)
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
      (2, "أوجمنتين 1 جم", "135 جنيه", "مساهمة مستخدم", "متوفر"),
      (2, "كونكور 5 مجم", "80 جنيه", "الصيدلية", "متوفر"),
      (3, "إنسولين لانتوس", "520 جنيه", "الصيدلية", "متوفر"),
  ]
  c.executemany(
      "INSERT INTO inventory (pharmacy_id, med_name, price, added_by, status)"
      " VALUES (?, ?, ?, ?, ?)",
      sample_meds,
  )
  conn.commit()

st.sidebar.markdown("## 💊 دوائي القريب")
st.sidebar.markdown("منصة مجتمعية للوصول السريع للأدوية الناقصة في منطقتك.")
st.sidebar.divider()
mode = st.sidebar.radio(
    "اختر القسم:",
    [
        "🔍 البحث عن دواء (للمريض)",
        "🤝 بلّغ عن دواء لقيته (مساهمة)",
        "🏥 لوحة تحكم الصيدلية",
    ],
)

if mode == "🔍 البحث عن دواء (للمريض)":
  st.markdown(
      """
    <div class="hero-banner">
        <h1>💊 دوائي القريب</h1>
        <p>ابحث عن دوائك الناقص واعرف أقرب صيدلية متوفر فيها حالاً مع أسرع مسار للوصول</p>
    </div>
    """,
      unsafe_allow_html=True,
  )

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

    col_map, col_list = st.columns([3, 2])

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

        popup_html = f"""
                <div style="direction: rtl; text-align: right; width: 210px; font-family: sans-serif;">
                    <h4 style="margin:0 0 5px 0; color:#0d47a1;">{star}{p_name}</h4>
                    <p style="margin:2px 0;"><b>الدواء:</b> {med_name}</p>
                    <p style="margin:2px 0;"><b>السعر:</b> {price}</p>
                    <p style="margin:2px 0;"><b>المسافة:</b> {dist} كم</p>
                    <p style="margin:2px 0;"><b>تليفون:</b> {phone}</p>
                    <a href="{gmaps_url}" target="_blank" style="background-color: #00897b; color: white; padding: 6px 12px; text-decoration: none; border-radius: 6px; display: inline-block; margin-top: 6px;">
                        🚗 اذهب للصيدلية
                    </a>
                </div>
                """
        folium.Marker(
            [lat, lon],
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=f"{star}{p_name} ({dist} كم)",
            icon=folium.Icon(color=pin_color, icon="plus-sign"),
        ).add_to(m)

      st_folium(m, width=720, height=480)

    with col_list:
      st.subheader(f"📋 النتائج الأقرب إليك ({len(results_with_dist)})")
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
        card_class = (
            "pharm-card pharm-card-featured" if is_feat else "pharm-card"
        )
        feat_badge = (
            '<span class="badge-featured">⭐ صيدلية مميزة</span>'
            if is_feat
            else ""
        )
        med_info = (
            f"<p style='margin:4px 0;'>💊 <b>الدواء:</b> {med_name} &nbsp;|&nbsp;"
            f" 💰 <b>السعر:</b> {price} &nbsp;|&nbsp; 📝 <b>المصدر:</b>"
            f" {added_by}</p>"
            if search_query.strip()
            else ""
        )

        st.markdown(
                st.markdown(
            f'<div class="{card_class}">'
            f'<div class="pharm-title">🏥 {p_name} {feat_badge} <span class="badge-dist">📏 {dist} كم</span></div>'
            f'{med_info}'
            f'<p style="margin:4px 0; color:#424242;">📍 <b>العنوان:</b> {address}</p>'
            f'<p style="margin:4px 0; color:#424242;">📞 <b>تليفون للتأكيد:</b> {phone}</p>'
            f'<a href="{gmaps_url}" target="_blank" class="gps-btn">🚗 افتح خط السير على GPS</a>'
            f'</div>',
            unsafe_allow_html=True,
        )
  else:
    st.warning("⚠️ هذا الدواء غير مسجل حالياً في الصيدليات القريبة.")
    st_folium(m, width=720, height=420)

elif mode == "🤝 بلّغ عن دواء لقيته (مساهمة)":
  st.markdown(
      '<div class="hero-banner"><h1>🤝 ساعد غيرك وبلّغ عن دواء</h1><p>معلومة بسيطة منك ممكن تنقذ مريض بيدور على دواء ناقص</p></div>',
      unsafe_allow_html=True,
  )
  c.execute("SELECT id, name, address FROM pharmacies")
  pharms = c.fetchall()
  pharm_options = {f"{name} — {addr}": pid for pid, name, addr in pharms}
  with st.container(border=True):
    with st.form("crowd_form", clear_on_submit=True):
      selected = st.selectbox("اختر الصيدلية التي يتوفر بها الدواء:", list(pharm_options.keys()))
      med_name = st.text_input("اسم الدواء المتوفر:")
      price = st.text_input("السعر (اختياري):")
      if st.form_submit_button("📢 نشر البلاغ الآن"):
        if med_name:
          pid = pharm_options[selected]
          c.execute(
              "INSERT INTO inventory (pharmacy_id, med_name, price, added_by, status) VALUES (?, ?, ?, 'مساهمة مجتمعية', 'متوفر')",
              (pid, med_name, price if price else "السعر الرسمي"),
          )
          conn.commit()
          st.success("✅ جزاك الله خيراً! تم إضافة الدواء للخريطة ليراه الباحثون فوراً.")
        else:
          st.error("من فضلك اكتب اسم الدواء أولاً.")

elif mode == "🏥 لوحة تحكم الصيدلية":
  st.markdown(
      '<div class="hero-banner"><h1>🏥 لوحة تحكم الصيدليات</h1><p>أضف صيدليتك مجاناً وحدّث قائمة الأدوية المتوفرة</p></div>',
      unsafe_allow_html=True,
  )
  tab1, tab2, tab3 = st.tabs(["➕ إدارة الأدوية", "🏥 تسجيل صيدلية", "⭐ الباقة المميزة"])

  with tab1:
    c.execute("SELECT id, name FROM pharmacies")
    pharm_dict = {name: pid for pid, name in c.fetchall()}
    selected_pharm = st.selectbox("اختر صيدليتك:", list(pharm_dict.keys()))
    if selected_pharm:
      pid = pharm_dict[selected_pharm]
      with st.form("add_med_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
          med_name = st.text_input("اسم الدواء المتوفر")
        with col2:
          price = st.text_input("السعر الرسمي")
        if st.form_submit_button("✅ إضافة للقائمة"):
          if med_name:
            c.execute(
                "INSERT INTO inventory (pharmacy_id, med_name, price, added_by, status) VALUES (?, ?, ?, 'الصيدلية', 'متوفر')",
                (pid, med_name, price),
            )
            conn.commit()
            st.success(f"تمت إضافة {med_name} بنجاح!")
            st.rerun()
      st.subheader("📦 الأدوية المتاحة حالياً:")
      c.execute("SELECT id, med_name, price FROM inventory WHERE pharmacy_id = ? AND status = 'متوفر'", (pid,))
      for mid, mname, mprice in c.fetchall():
        col_a, col_b = st.columns([4, 1])
        col_a.info(f"💊 **{mname}** — السعر: {mprice}")
        if col_b.button("❌ نفذت الكمية", key=f"del_{mid}"):
          c.execute("DELETE FROM inventory WHERE id = ?", (mid,))
          conn.commit()
          st.rerun()

  with tab2:
    st.write("اضغط على موقع الصيدلية بدقة على الخريطة ثم املأ البيانات:")
    m_reg = folium.Map(location=[30.0875, 31.3242], zoom_start=14, tiles="CartoDB positron")
    reg_map = st_folium(m_reg, width=650, height=350, key="reg_map")
    if reg_map and reg_map.get("last_clicked"):
      plat = reg_map["last_clicked"]["lat"]
      plon = reg_map["last_clicked"]["lng"]
      st.success(f"📍 تم تحديد الإحداثيات: {plat:.4f}, {plon:.4f}")
      with st.form("reg_pharm_form", clear_on_submit=True):
        pname = st.text_input("اسم الصيدلية")
        pphone = st.text_input("رقم التليفون / الواتساب")
        paddress = st.text_input("العنوان بالتفصيل")
        if st.form_submit_button("💾 تسجيل الصيدلية مجاناً"):
          if pname and pphone:
            c.execute(
                "INSERT INTO pharmacies (name, phone, address, lat, lon, is_featured) VALUES (?, ?, ?, ?, ?, 0)",
                (pname, pphone, paddress, plat, plon),
            )
            conn.commit()
            st.success("🎉 تم تسجيل الصيدلية بنجاح!")

  with tab3:
    st.subheader("⭐ اجعل صيدليتك في صدارة نتائج البحث")
    VODAFONE_CASH_NUMBER = "ضع رقم فودافون كاش هنا"
    st.info(f"💳 **قيمة الاشتراك الشهري: 100 جنيه**\n\nللتحويل عبر **فودافون كاش** على رقم: **{VODAFONE_CASH_NUMBER}**")
    with st.form("payment_confirm"):
      pharm_sub = st.text_input("اسم الصيدلية")
      sender_num = st.text_input("الرقم المحول منه")
      if st.form_submit_button("📩 إرسال تأكيد التحويل للتفعيل"):
        st.success("تم استلام طلب التفعيل بنجاح! سيتم تفعيل الباقة المميزة خلال دقائق.")

           
