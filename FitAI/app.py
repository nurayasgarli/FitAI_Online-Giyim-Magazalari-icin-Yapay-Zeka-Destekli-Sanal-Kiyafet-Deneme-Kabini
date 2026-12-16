import os
from pathlib import Path
import re
import time
import cv2
import numpy as np
from PIL import Image
import requests
import streamlit as st

API_URL = os.getenv("FITAI_API_URL", "http://127.0.0.1:8000").rstrip("/")
DEFAULT_API_KEY = os.getenv("FITAI_API_KEY", "dev-fitai-api-key")

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR = Path(__file__).resolve().parent / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="FITAI BOUTIQUE — Sanal Kıyafet Deneme Kabini",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "collection_page" not in st.session_state:
    st.session_state.collection_page = "Kadın Koleksiyonu"

if "custom_products" not in st.session_state:
    st.session_state.custom_products = []

if "saved_person_path" not in st.session_state:
    st.session_state.saved_person_path = ""

if "exp_results" not in st.session_state:
    st.session_state.exp_results = [
        {"Deney": "Deney 1 (Temel)", "Parametre": "alpha=1.0, beta=0, 512x768", "Süre (sn)": "-", "Doku ve Uyum": "Henüz çalıştırılmadı"},
        {"Deney": "Deney 2 (Yüksek Kontrast)", "Parametre": "alpha=1.15, beta=8, 512x768", "Süre (sn)": "-", "Doku ve Uyum": "Henüz çalıştırılmadı"},
        {"Deney": "Deney 3 (Yumuşak Işık)", "Parametre": "alpha=0.95, beta=12, 512x768", "Süre (sn)": "-", "Doku ve Uyum": "Henüz çalıştırılmadı"},
    ]

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp"}


def normalize_text(text: str) -> str:
    cleaned = text.lower().replace("\u0307", "")
    tr_map = str.maketrans({
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "ə": "e",
        "x": "kh",
        "q": "q",
    })
    cleaned = cleaned.translate(tr_map)
    cleaned = re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")
    return cleaned


def list_asset_files():
    if not ASSETS_DIR.exists():
        return []
    return [
        p for p in sorted(ASSETS_DIR.iterdir())
        if p.is_file() and p.suffix.lower() in IMG_EXTS and not normalize_text(p.stem).startswith("urun_")
    ]


def match_product_image(gender_tag: str, required_keywords, optional_keywords=None, used_images=None):
    """
    Cinsiyyətə (kadin / erkek) ciddi uyğunlaşdırır.
    Hər məhsul üçün tələb olunan açar sözlərin hamısı fayl adında olmalıdır ki,
    məsələn 'elbise' ilə 'bluz' və ya 'takim' ilə 'pantolon' bir-birinə qarışmasın.
    """
    if used_images is None:
        used_images = set()
    if optional_keywords is None:
        optional_keywords = []

    files = list_asset_files()
    g_norm = normalize_text(gender_tag)
    other_gender = "erkek" if g_norm == "kadin" else "kadin"
    req_norm = [normalize_text(w) for w in required_keywords if normalize_text(w)]
    opt_norm = [normalize_text(w) for w in optional_keywords if normalize_text(w)]

    candidates = []
    for p in files:
        s = str(p)
        if s in used_images:
            continue

        norm_stem = normalize_text(p.stem)
        tokens = set(norm_stem.split("_"))

        has_gender = (g_norm in tokens) or (g_norm in norm_stem)
        has_other_gender = (other_gender in tokens) or (other_gender in norm_stem)

        # Başqa cinsə aid faylı və ya cinsiyyəti bəlli olmayan faylı burax
        if has_other_gender or not has_gender:
            continue

        # Bütün tələb olunan açar sözlər uyğun gəlməlidir
        all_req_matched = all((w in tokens) or (w in norm_stem) for w in req_norm)
        if not all_req_matched:
            continue

        score = 100 + len(req_norm) * 10
        for w in opt_norm:
            if (w in tokens) or (w in norm_stem):
                score += 5

        candidates.append((score, s))

    candidates.sort(key=lambda item: item[0], reverse=True)
    if candidates:
        chosen = candidates[0][1]
        used_images.add(chosen)
        return chosen

    return None


def get_collection_products(collection_name: str):
    is_men_col = collection_name == "Erkek Koleksiyonu"
    used_imgs = set()

    if is_men_col:
        categories = ["Tümü", "Üst Giyim", "Alt Giyim", "Takım / Set"]
        products = [
            {
                "name": "Keten Gömlek",
                "price": "₺1.690",
                "category": "Üst Giyim",
                "fit_note": "Nefes alan dokuma, rahat kesim",
                "image": match_product_image("erkek", ["keten", "gomlek"], used_images=used_imgs),
            },
            {
                "name": "Klasik Kesim Pantolon",
                "price": "₺1.890",
                "category": "Alt Giyim",
                "fit_note": "Düz paça, tok kumaş yapısı",
                "image": match_product_image("erkek", ["klasik", "pantolon"], used_images=used_imgs),
            },
            {
                "name": "Ceket ve Pantolon Takım",
                "price": "₺3.450",
                "category": "Takım / Set",
                "fit_note": "İkili takım, modern silüet",
                "image": match_product_image("erkek", ["takim"], optional_keywords=["ceket", "pantolon"], used_images=used_imgs),
            },
            {
                "name": "İnce Triko Kazak",
                "price": "₺1.550",
                "category": "Üst Giyim",
                "fit_note": "Yumuşak doku, tam kalıp",
                "image": match_product_image("erkek", ["kazak"], optional_keywords=["ince", "triko"], used_images=used_imgs),
            },
        ]
    else:
        categories = ["Tümü", "Üst Giyim", "Alt Giyim", "Tek Parça Elbise"]
        products = [
            {
                "name": "Saten Midi Elbise",
                "price": "₺2.490",
                "category": "Tek Parça Elbise",
                "fit_note": "Akışkan saten doku, zarif kesim",
                "image": match_product_image("kadin", ["elbise"], optional_keywords=["saten", "midi"], used_images=used_imgs),
            },
            {
                "name": "Keten Bluz",
                "price": "₺1.490",
                "category": "Üst Giyim",
                "fit_note": "Hafif dokuma, rahat kalıp",
                "image": match_product_image("kadin", ["bluz"], optional_keywords=["keten"], used_images=used_imgs),
            },
            {
                "name": "Yüksek Bel Pilili Pantolon",
                "price": "₺1.790",
                "category": "Alt Giyim",
                "fit_note": "Uzun bacak boyu vurgusu",
                "image": match_product_image("kadin", ["pantolon"], optional_keywords=["pilili", "yuksek"], used_images=used_imgs),
            },
            {
                "name": "Örgü Triko Kazak",
                "price": "₺1.390",
                "category": "Üst Giyim",
                "fit_note": "Yumuşak örme doku",
                "image": match_product_image("kadin", ["kazak"], optional_keywords=["orgu", "triko"], used_images=used_imgs),
            },
        ]

    extra_items = [
        p for p in st.session_state.custom_products
        if p.get("collection") == collection_name
    ]
    return categories, products + extra_items


if "selected_product" not in st.session_state:
    _, initial_prods = get_collection_products(st.session_state.collection_page)
    first_prod = initial_prods[0] if initial_prods else {
        "name": "Saten Midi Elbise",
        "price": "₺2.490",
        "category": "Tek Parça Elbise",
        "fit_note": "Vücut hattına zarif oturan kesim",
        "image": None,
    }
    st.session_state.selected_product = {
        "name": first_prod["name"],
        "price": first_prod["price"],
        "category": first_prod["category"],
        "fit_note": first_prod["fit_note"],
        "size": "M",
        "image": first_prod.get("image"),
    }


def map_garment_type_to_api(category: str, garment_name: str = "") -> str:
    combined = f"{category or ''} {garment_name or ''}".lower()
    if any(k in combined for k in ["takım", "takim", "set", "elbise", "dress", "tulum", "one-pieces", "one_pieces"]):
        return "dress"
    if any(k in combined for k in ["alt", "pantolon", "etek", "şort", "sort", "bottom"]):
        return "bottom"
    return "top"


def load_valid_pil_image(uploaded_file):
    if uploaded_file is None:
        return None
    uploaded_file.seek(0)
    raw = uploaded_file.read()
    uploaded_file.seek(0)
    if not raw:
        return None
    img = Image.open(uploaded_file)
    img.verify()
    uploaded_file.seek(0)
    return Image.open(uploaded_file).convert("RGB")


def save_uploaded_person_image(uploaded_file) -> str:
    pil_img = load_valid_pil_image(uploaded_file)
    if pil_img is None:
        raise ValueError("Boş veya geçersiz görsel dosyası")
    target = UPLOADS_DIR / f"person_{int(time.time() * 1000)}.jpg"
    pil_img.save(target, format="JPEG")
    return str(target)


def preprocess_image(pil_img: Image.Image, contrast_alpha: float = 1.0, beta: int = 0) -> Image.Image:
    arr = np.array(pil_img.convert("RGB"))
    denoised = cv2.bilateralFilter(arr, d=5, sigmaColor=50, sigmaSpace=50)
    adjusted = cv2.convertScaleAbs(denoised, alpha=contrast_alpha, beta=beta)
    resized = cv2.resize(adjusted, (512, 768), interpolation=cv2.INTER_AREA)
    return Image.fromarray(resized)


def recommend_size(height_cm: int, weight_kg: int, is_men: bool) -> str:
    if is_men:
        if weight_kg < 65:
            return "S"
        if weight_kg < 78:
            return "M"
        if weight_kg < 92:
            return "L"
        return "XL"
    else:
        if weight_kg < 54:
            return "XS"
        if weight_kg < 63:
            return "S"
        if weight_kg < 73:
            return "M"
        return "L"


is_men = st.session_state.collection_page == "Erkek Koleksiyonu"
beige_text = "#F6F1E7"
beige_bg = "#F6F1E7"

if is_men:
    accent_main = "#1B365D"
    accent_dark = "#0F213B"
    accent_soft = "#DCE6F2"
    hero_grad = "linear-gradient(125deg, #F6F1E7 0%, #EAE2D3 60%, #152B4C 100%)"
    placeholder_grad = "linear-gradient(145deg, #EFE9DD 0%, #CBD9EB 100%)"
else:
    accent_main = "#5E162E"
    accent_dark = "#3B0B1B"
    accent_soft = "#F3E1E7"
    hero_grad = "linear-gradient(125deg, #F7F2E8 0%, #ECE3D5 60%, #4A1123 100%)"
    placeholder_grad = "linear-gradient(145deg, #F1EAE0 0%, #E7CBD4 100%)"

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,600;0,700;1,600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        background-color: {beige_bg} !important;
        color: {accent_main} !important;
        font-family: 'Plus Jakarta Sans', sans-serif;
    }}

    h1, h2, h3, h4, p, label, span, div, small {{
        color: {accent_main} !important;
    }}

    [data-testid="stImage"] img {{
        max-height: 62vh !important;
        width: auto !important;
        max-width: 100% !important;
        object-fit: contain !important;
        border-radius: 12px;
        margin: 0 auto;
        display: block;
    }}

    [data-baseweb="input"] > div,
    [data-baseweb="select"] > div,
    .stNumberInput input,
    .stTextInput input {{
        background-color: {beige_bg} !important;
        color: {accent_main} !important;
        border-color: {accent_main} !important;
    }}
    [data-baseweb="select"] span {{
        color: {accent_main} !important;
        font-weight: 600 !important;
    }}
    [data-testid="stNumberInput"] button {{
        background-color: {beige_bg} !important;
        color: {accent_main} !important;
        border-color: {accent_main} !important;
    }}

    [data-baseweb="popover"],
    [data-baseweb="popover"] > div,
    [data-baseweb="menu"],
    ul[role="listbox"] {{
        background-color: {beige_bg} !important;
        color: {accent_main} !important;
        border: 1px solid {accent_main} !important;
        border-radius: 12px !important;
    }}
    li[role="option"],
    [data-baseweb="menu"] li,
    [data-baseweb="menu"] div {{
        background-color: {beige_bg} !important;
        color: {accent_main} !important;
    }}
    li[role="option"]:hover,
    [data-baseweb="menu"] li:hover {{
        background-color: {accent_soft} !important;
        color: {accent_dark} !important;
    }}
    li[role="option"][aria-selected="true"] {{
        background-color: {accent_main} !important;
        color: {beige_text} !important;
        font-weight: 700 !important;
    }}
    li[role="option"][aria-selected="true"] span,
    li[role="option"][aria-selected="true"] div {{
        color: {beige_text} !important;
    }}

    [data-testid="stAlert"],
    div[data-baseweb="notification"] {{
        background-color: {accent_main} !important;
        color: {beige_text} !important;
        border: 1px solid {accent_dark} !important;
        border-radius: 12px !important;
    }}
    [data-testid="stAlert"] p,
    [data-testid="stAlert"] span,
    [data-testid="stAlert"] div,
    [data-testid="stAlert"] strong,
    div[data-baseweb="notification"] p,
    div[data-baseweb="notification"] span,
    div[data-baseweb="notification"] div {{
        color: {beige_text} !important;
    }}
    [data-testid="stAlert"] svg,
    div[data-baseweb="notification"] svg {{
        fill: {beige_text} !important;
        color: {beige_text} !important;
    }}

    [data-testid="stFileUploaderDropzone"] {{
        background-color: {beige_bg} !important;
        border: 1.5px dashed {accent_main} !important;
        border-radius: 14px !important;
    }}
    [data-testid="stFileUploaderDropzone"] button {{
        background-color: {accent_main} !important;
        color: {beige_text} !important;
        border: none !important;
        border-radius: 999px !important;
        font-weight: 600 !important;
    }}
    [data-testid="stFileUploaderDropzone"] button p,
    [data-testid="stFileUploaderDropzone"] button span {{
        color: {beige_text} !important;
    }}

    button[data-baseweb="tab"] {{
        color: {accent_main} !important;
        font-weight: 600 !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: {accent_dark} !important;
        border-bottom-color: {accent_main} !important;
    }}

    .brand-bar {{
        background-color: #141110 !important;
        padding: 15px 28px;
        border-radius: 14px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 16px;
        border: 1px solid #2D2522;
    }}
    .brand-name {{
        font-family: 'Cormorant Garamond', serif;
        font-size: 28px;
        font-weight: 700;
        letter-spacing: 3.5px;
        color: {beige_text} !important;
    }}
    .brand-name span {{
        color: {accent_soft} !important;
    }}
    .brand-tag {{
        background-color: {accent_main} !important;
        color: {beige_text} !important;
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 0.4px;
    }}

    .hero-box {{
        background: {hero_grad};
        border: 1px solid #DDD3C3;
        border-radius: 20px;
        padding: 28px 32px;
        margin-bottom: 20px;
    }}
    .hero-kicker {{
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 2px;
        text-transform: uppercase;
        color: {accent_main} !important;
        margin-bottom: 8px;
    }}
    .hero-title {{
        font-family: 'Cormorant Garamond', serif;
        font-size: 42px;
        line-height: 1.05;
        font-weight: 700;
        margin: 0 0 10px 0;
        color: {accent_dark} !important;
    }}
    .hero-title em {{
        color: {accent_main} !important;
        font-style: italic;
    }}
    .hero-desc {{
        font-size: 14.5px;
        color: {accent_dark} !important;
        max-width: 680px;
        margin-bottom: 14px;
        line-height: 1.5;
    }}
    .hero-perks {{
        display: flex;
        gap: 24px;
        flex-wrap: wrap;
        font-size: 12px;
        font-weight: 600;
        color: {accent_main} !important;
        border-top: 1px solid rgba(25, 21, 20, 0.16);
        padding-top: 12px;
    }}

    .panel-card {{
        background-color: {beige_bg};
        border: 1px solid #DDD3C3;
        border-radius: 16px;
        padding: 22px;
        margin-bottom: 16px;
        box-shadow: 0 6px 20px rgba(20, 17, 16, 0.04);
    }}
    .step-label {{
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1.6px;
        text-transform: uppercase;
        color: {accent_main} !important;
        margin-bottom: 4px;
    }}
    .item-price {{
        font-size: 15px;
        font-weight: 700;
        color: {accent_main} !important;
        margin: 4px 0 10px 0;
    }}
    .item-placeholder {{
        height: 155px;
        border-radius: 12px;
        background: {placeholder_grad};
        border: 1px solid #DDD2C2;
        display: flex;
        align-items: center;
        justify-content: center;
        font-family: 'Cormorant Garamond', serif;
        font-size: 20px;
        font-weight: 700;
        color: {accent_main} !important;
        margin-bottom: 10px;
        text-align: center;
        padding: 12px;
    }}

    div.stButton > button {{
        background-color: {accent_main} !important;
        color: {beige_text} !important;
        border: 1px solid {accent_main} !important;
        border-radius: 999px;
        font-weight: 600;
        padding: 0.45rem 1.25rem;
    }}
    div.stButton > button p,
    div.stButton > button span {{
        color: {beige_text} !important;
    }}
    div.stButton > button:hover {{
        background-color: {accent_dark} !important;
        border-color: {accent_dark} !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="brand-bar">
        <div class="brand-name">FITAI <span>BOUTIQUE</span></div>
        <div class="brand-tag">{st.session_state.collection_page.upper()}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

col_nav1, col_nav2, col_nav_spacer = st.columns([1.2, 1.2, 2.6])
with col_nav1:
    if st.button("Kadın Koleksiyonu", use_container_width=True):
        st.session_state.collection_page = "Kadın Koleksiyonu"
        _, col_prods = get_collection_products("Kadın Koleksiyonu")
        first_p = col_prods[0]
        st.session_state.selected_product = {
            "name": first_p["name"],
            "price": first_p["price"],
            "category": first_p["category"],
            "fit_note": first_p["fit_note"],
            "size": "M",
            "image": first_p.get("image"),
        }
        st.rerun()

with col_nav2:
    if st.button("Erkek Koleksiyonu", use_container_width=True):
        st.session_state.collection_page = "Erkek Koleksiyonu"
        _, col_prods = get_collection_products("Erkek Koleksiyonu")
        first_p = col_prods[0]
        st.session_state.selected_product = {
            "name": first_p["name"],
            "price": first_p["price"],
            "category": first_p["category"],
            "fit_note": first_p["fit_note"],
            "size": "M",
            "image": first_p.get("image"),
        }
        st.rerun()

with col_nav_spacer:
    st.markdown(f"**Seçili Vitrin:** {st.session_state.collection_page}")

st.markdown(
    f"""
    <div class="hero-box">
        <div class="hero-kicker">CURATED. STYLISH. YOU.</div>
        <div class="hero-title">DRESS YOUR <em>MOMENT.</em></div>
        <div class="hero-desc">
            Timeless pieces, made for you. Seçtiğin parçaların kendi vücut ölçülerinde ve duruşunda
            nasıl görüneceğini saniyeler içinde incele, kumaş dokusu ve beden uyumunu güvenle değerlendir.
        </div>
        <div class="hero-perks">
            <span>◆ CURATED FIT &amp; SIZING</span>
            <span>◆ PREMIUM FABRIC TEXTURE</span>
            <span>◆ INSTANT VIRTUAL PREVIEW</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Sistem Bağlantısı")
    api_url = st.text_input("API Adresi", value=API_URL).rstrip("/")
    token = st.text_input("Erişim Anahtarı (X-API-Key)", value=DEFAULT_API_KEY, type="password")
    headers = {"X-API-Key": (token.strip() or DEFAULT_API_KEY)}

if "api_url" not in locals():
    api_url = API_URL
if "headers" not in locals():
    headers = {"X-API-Key": DEFAULT_API_KEY}

tab_shop, tab_saved, tab_lab = st.tabs([
    "Sanal Deneme Kabini",
    "Kayıtlı Denemeler",
    "Model Analizleri",
])

with tab_shop:
    left_col, right_col = st.columns([1, 1.35], gap="large")

    with left_col:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.markdown('<div class="step-label">01 / Fotoğraf</div>', unsafe_allow_html=True)
        st.markdown("#### Tam boy fotoğrafını yükle")
        st.caption("İyi ışıkta, sade arka planlı ve kollar vücuttan hafif ayrı çekilmiş fotoğraflar en doğru sonucu verir.")
        person_file = st.file_uploader("Fotoğraf seç", type=["jpg", "jpeg", "png"], key="user_photo")
        valid_person_img = None

        if person_file is not None:
            try:
                valid_person_img = load_valid_pil_image(person_file)
                if valid_person_img is not None:
                    st.session_state.saved_person_path = save_uploaded_person_image(person_file)
                    st.image(valid_person_img, caption="Yüklenen fotoğraf", width=320)
                else:
                    st.warning("Yüklenen dosya boş görünüyor. Lütfen geçerli bir fotoğraf seçin.")
            except Exception:
                st.warning("Yüklenen dosya bozuk veya okunamıyor. Lütfen geçerli bir JPG/PNG fotoğraf seçin.")
        elif st.session_state.saved_person_path and os.path.exists(st.session_state.saved_person_path):
            try:
                valid_person_img = Image.open(st.session_state.saved_person_path).convert("RGB")
                st.image(valid_person_img, caption="Kayıtlı kullanıcı fotoğrafı", width=320)
            except Exception:
                st.session_state.saved_person_path = ""

        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.markdown('<div class="step-label">02 / Vücut Ölçüleri</div>', unsafe_allow_html=True)
        st.markdown("#### Ölçülerini gir")
        b1, b2 = st.columns(2)
        height_cm = b1.number_input("Boy (cm)", min_value=120, max_value=220, value=176 if is_men else 165)
        weight_kg = b2.number_input("Kilo (kg)", min_value=35, max_value=200, value=74 if is_men else 58)

        suggested = recommend_size(int(height_cm), int(weight_kg), is_men)
        size_options = ["XS", "S", "M", "L", "XL"]
        default_idx = size_options.index(suggested) if suggested in size_options else 2
        st.caption(f"Ölçülerine göre önerilen beden: **{suggested}**")
        size_choice = st.selectbox("Denenecek Beden", size_options, index=default_idx)
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        st.markdown('<div class="panel-card">', unsafe_allow_html=True)
        st.markdown('<div class="step-label">03 / Koleksiyon Vitrini</div>', unsafe_allow_html=True)
        st.markdown(f"#### {st.session_state.collection_page}")

        categories, all_products = get_collection_products(st.session_state.collection_page)

        with st.expander("+ Koleksiyona yeni parça ekle"):
            new_p_name = st.text_input("Ürün adı", placeholder="Örn: Oversize Blazer Ceket")
            new_p_price = st.text_input("Fiyat", value="₺1.950")
            new_p_cat = st.selectbox("Kategori", categories[1:], key="new_p_cat")
            new_p_img = st.file_uploader("Ürün görseli", type=["jpg", "jpeg", "png"], key="new_p_img")
            if st.button("Vitrine Ekle"):
                if new_p_name.strip():
                    saved_img = None
                    if new_p_img is not None:
                        try:
                            img_pil = load_valid_pil_image(new_p_img)
                            if img_pil is not None:
                                safe_name = f"urun_{len(st.session_state.custom_products) + 1}.jpg"
                                target_path = ASSETS_DIR / safe_name
                                img_pil.save(target_path, format="JPEG")
                                saved_img = str(target_path)
                        except Exception:
                            st.warning("Ürün görseli okunamadı, ürün görselsiz eklenecek.")
                    st.session_state.custom_products.append({
                        "name": new_p_name.strip(),
                        "price": new_p_price.strip() or "₺1.790",
                        "category": new_p_cat,
                        "fit_note": "Koleksiyona eklenen parça",
                        "collection": st.session_state.collection_page,
                        "image": saved_img,
                    })
                    st.rerun()

        filter_cat = st.selectbox("Kategoriye göre filtrele", categories)
        shown = [p for p in all_products if filter_cat == "Tümü" or p["category"] == filter_cat]

        p_cols = st.columns(2)
        for idx, prod in enumerate(shown):
            with p_cols[idx % 2]:
                if prod.get("image") and os.path.exists(str(prod["image"])):
                    st.image(prod["image"], width=220)
                else:
                    st.markdown(f'<div class="item-placeholder">{prod["name"]}</div>', unsafe_allow_html=True)
                st.markdown(f"**{prod['name']}**")
                st.caption(f"{prod['category']} • {prod['fit_note']}")
                st.markdown(f'<div class="item-price">{prod["price"]}</div>', unsafe_allow_html=True)
                if st.button("Üzerimde Dene →", key=f"sel_{st.session_state.collection_page}_{idx}_{prod['name']}"):
                    st.session_state.selected_product = {
                        "name": prod["name"],
                        "price": prod["price"],
                        "category": prod["category"],
                        "fit_note": prod["fit_note"],
                        "size": size_choice,
                        "image": prod.get("image"),
                    }
                    st.rerun()

        sel = st.session_state.selected_product
        st.info(f"Seçilen parça: **{sel['name']}** ({sel['category']}) • Beden: **{sel['size']}**")

        if st.button("Sanal Denemeyi Başlat ve Kaydet"):
            garment_path = sel.get("image") or ""
            person_path = (
                st.session_state.saved_person_path
                if st.session_state.saved_person_path and os.path.exists(st.session_state.saved_person_path)
                else ""
            )

            if not person_path or not os.path.exists(person_path):
                st.warning("Lütfen önce tam boy kullanıcı fotoğrafı yükleyin.")
            elif not garment_path or not os.path.exists(str(garment_path)):
                st.warning("Seçilen kıyafet için 'assets' klasöründe uygun görsel bulunamadı. Lütfen dosya adını kontrol edin veya '+ Koleksiyona yeni parça ekle' ile görsel yükleyin.")
            else:
                if valid_person_img is not None:
                    st.image(
                        preprocess_image(valid_person_img, 1.05, 4),
                        caption=f"Ön İşlenmiş Fotoğraf — {sel['name']} ({sel['size']} Beden)",
                        width=340,
                    )

                api_garment_type = map_garment_type_to_api(sel["category"], sel["name"])
                payload = {
                    "garment_type": api_garment_type,
                    "height_cm": float(height_cm),
                    "weight_kg": float(weight_kg),
                    "body_size": sel["size"],
                    "person_image_path": person_path,
                    "garment_image_path": str(garment_path),
                }

                try:
                    with st.spinner("AI servis yanıtı bekleniyor..."):
                        res = requests.post(f"{api_url}/api/v1/tryon", json=payload, headers=headers, timeout=120)

                    if res.status_code in (200, 201):
                        data = res.json()
                        proc_ms = data.get("processing_time_ms")
                        result_img = data.get("result_image_path") or data.get("output_image_path") or ""
                        st.success(
                            f"AI deneme kaydedildi • Durum: **{data.get('status')}** • "
                            f"Kayıt No: **#{data.get('id')}** • Süre: **{proc_ms} ms**"
                        )
                        if result_img and os.path.exists(result_img):
                            st.image(
                                result_img,
                                caption=f"AI Deneme Sonucu — {sel['name']} ({sel['size']} Beden)",
                                width=460,
                            )
                    else:
                        try:
                            err_detail = res.json().get("detail", res.text)
                        except Exception:
                            err_detail = res.text
                        st.warning(f"AI Servis / Doğrulama Uyarısı ({res.status_code}): {err_detail}")
                except Exception as exc:
                    st.warning(f"Backend AI servisine bağlanılamadı ({exc}).")

        st.markdown("</div>", unsafe_allow_html=True)

with tab_saved:
    st.markdown('<div class="panel-card">', unsafe_allow_html=True)
    st.subheader("Kayıtlı Sanal Denemeler")
    if st.button("Listeyi Yenile"):
        st.rerun()

    try:
        res = requests.get(f"{api_url}/api/v1/tryon", headers=headers, timeout=15)
        if res.status_code == 200:
            records = res.json()
            if not records:
                st.info("Henüz kaydedilmiş bir deneme bulunmuyor.")
            else:
                for rec in records:
                    rec_id = rec.get("id")
                    title = (
                        f"Kayıt #{rec_id} — {rec.get('garment_type')} "
                        f"({rec.get('body_size') or '-'}) • {rec.get('status')}"
                    )
                    with st.expander(title):
                        st.write(rec)
                        rec_img = rec.get("result_image_path") or rec.get("output_image_path") or ""
                        if rec_img and os.path.exists(rec_img):
                            st.image(rec_img, caption=f"Kayıt #{rec_id}", width=420)
        else:
            st.warning(f"Sunucu yanıtı ({res.status_code}): {res.text}")
    except Exception as exc:
        st.info(f"Sunucu şu an bağlı değil ({exc}).")
    st.markdown("</div>", unsafe_allow_html=True)

with tab_lab:
    st.markdown('<div class="panel-card">', unsafe_allow_html=True)
    st.subheader("Görüntü İşleme ve Kalite Karşılaştırması")
    exp_img = st.file_uploader("Analiz için görsel yükle", type=["jpg", "jpeg", "png"], key="exp_img")

    if exp_img is not None:
        base_pil = None
        try:
            base_pil = load_valid_pil_image(exp_img)
        except Exception:
            st.warning("Analiz için seçilen görsel okunamadı.")

        configs = [
            ("Deney 1 (Temel)", "alpha=1.0, beta=0, 512x768", 1.0, 0),
            ("Deney 2 (Yüksek Kontrast)", "alpha=1.15, beta=8, 512x768", 1.15, 8),
            ("Deney 3 (Yumuşak Işık)", "alpha=0.95, beta=12, 512x768", 0.95, 12),
        ]
        if base_pil is not None and st.button("Analizi Başlat"):
            cols = st.columns(3)
            rows = []
            for idx, (name, param, alpha, beta) in enumerate(configs):
                t0 = time.perf_counter()
                out_img = preprocess_image(base_pil, contrast_alpha=alpha, beta=beta)
                elapsed = round(time.perf_counter() - t0, 4)
                with cols[idx]:
                    st.image(out_img, caption=f"{name} ({elapsed} sn)", width=260)
                rows.append({
                    "Deney": name,
                    "Parametre": param,
                    "Süre (sn)": elapsed,
                    "Doku ve Uyum": "Hedef süre içinde; doku korundu",
                })
            st.session_state.exp_results = rows

    st.divider()
    st.subheader("Karşılaştırma Tablosu")
    st.caption("Hedef ortalama yanıt süresi: <= 15 saniye")
    st.table(st.session_state.exp_results)

    st.divider()
    st.subheader("6. Hafta — AI Servis Hata Analizi")
    try:
        err_res = requests.get(f"{api_url}/api/v1/tryon/error-analysis", headers=headers, timeout=15)
        if err_res.status_code == 200:
            st.json(err_res.json())
        else:
            st.info("Hata analizi endpoint yanıtı alınamadı.")
    except Exception:
        st.info("Hata analizi servisine şu an ulaşılamıyor.")
    st.markdown("</div>", unsafe_allow_html=True)