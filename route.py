import streamlit as st
import requests
import re
import math
from PIL import Image
import pytesseract
import os

# --- НАСТРОЙКИ ---
YANDEX_API_KEY = "e60a6693-9447-4ce2-9bde-548cbbe0a23d"

if os.name == 'nt': 
    tesseract_path = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
    if os.path.exists(tesseract_path):
        pytesseract.pytesseract.tesseract_cmd = tesseract_path

st.set_page_config(page_title="Маршрутизатор Красноярск", layout="wide")
st.title("🚚 Оптимизатор маршрутов: Красноярск")

def clean_address_ru(text_line):
    if not isinstance(text_line, str): return ""
    text_line = re.sub(r'[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.\s*ИП', '', text_line)
    text_line = re.sub(r'ИП\s*[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.', '', text_line)
    text_line = re.sub(r'\b(склад|скл|бокс|стр|строение|пав|зд)\b\s*[\d/А-Яа-я]+', '', text_line, flags=re.IGNORECASE)
    text_line = re.sub(r'[^\w\s,./-]', ' ', text_line)
    cleaned = ' '.join(text_line.split()).strip()
    if cleaned and "красноярск" not in cleaned.lower() and "край" not in cleaned.lower():
        cleaned = "г. Красноярск, " + cleaned
    return cleaned

def geocode_yandex(address):
    url = "https://geocode-maps.yandex.ru/1.x/"
    params = {"apikey": YANDEX_API_KEY, "geocode": address, "format": "json", "results": 1, "lang": "ru_RU"}
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        feature_member = data['response']['GeoObjectCollection']['featureMember']
        if feature_member:
            pos = feature_member[0]['GeoObject']['Point']['pos']
            lon, lat = map(float, pos.split())
            formatted = feature_member[0]['GeoObject']['metaDataProperty']['GeocoderMetaData']['text']
            return lat, lon, formatted
        return None, None, "Не найдено"
    except Exception as e:
        return None, None, f"Ошибка: {e}"

def haversine_distance(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def greedy_route_optimizer(locations, start_index=0):
    if len(locations) < 2: return [0, 0]
    unvisited = list(range(len(locations)))
    current = start_index
    route = [current]
    unvisited.remove(current)
    while unvisited:
        nearest = None
        min_dist = float('inf')
        for next_idx in unvisited:
            dist = haversine_distance(locations[current]['lat'], locations[current]['lon'], locations[next_idx]['lat'], locations[next_idx]['lon'])
            if dist < min_dist:
                min_dist = dist
                nearest = next_idx
        route.append(nearest)
        unvisited.remove(nearest)
        current = nearest
    route.append(start_index)
    return route

tab1, tab2 = st.tabs(["📝 Вставить текст", "📷 Загрузить фото"])
raw_text = ""
with tab1:
    text_input = st.text_area("Вставьте адреса (каждый с новой строки):", height=250)
    if text_input: raw_text = text_input

with tab2:
    uploaded_file = st.file_uploader("Фото списка (PNG/JPG)", type=["png", "jpg", "jpeg"])
    if uploaded_file is not None:
        image = Image.open(uploaded_file)
        st.image(image, caption='Фото', use_column_width=True)
        if st.button("Распознать фото (OCR)"):
            with st.spinner("Читаем текст..."):
                try:
                    ocr_text = pytesseract.image_to_string(image, lang='rus')
                    st.success("Готово! Проверь текст ниже.")
                    raw_text = st.text_area("Отредактируй при необходимости:", value=ocr_text, height=250)
                except Exception as e:
                    st.error(f"Ошибка OCR: {e}.")

if st.button("🚀 Построить маршрут", type="primary"):
    if not raw_text.strip():
        st.warning("Введи адреса!")
    else:
        lines = [line for line in raw_text.split('\n') if line.strip()]
        cleaned_addresses = [clean_address_ru(line) for line in lines]
        
        st.info(f"Обрабатываю {len(cleaned_addresses)} строк...")
        locations = []
        progress_bar = st.progress(0)
        
        for i, addr in enumerate(cleaned_addresses):
            lat, lon, formatted = geocode_yandex(addr)
            if lat is not None:
                locations.append({'original': lines[i], 'formatted': formatted, 'lat': lat, 'lon': lon})
            else:
                st.warning(f"⚠️ Не найден адрес: {addr}")
            progress_bar.progress((i + 1) / len(cleaned_addresses))
        
        if len(locations) < 2:
            st.error("Нужно минимум 2 валидных адреса.")
        else:
            st.success(f"Найдено {len(locations)} точек. Оптимизирую...")
            route_indices = greedy_route_optimizer(locations, start_index=0)
            
            # ВЫВОД БЕЗ PANDAS
            yandex_url_parts = []
            start_loc = locations[0]
            
            st.markdown("### 📋 Ваш маршрут:")
            st.write(f"**Старт/Финиш (База):** {start_loc['formatted']}")
            st.caption(f"*Исходная строка: {start_loc['original']}*")
            yandex_url_parts.append(f"{start_loc['lon']},{start_loc['lat']}")
            
            for step, idx in enumerate(route_indices[1:-1], start=1):
                loc = locations[idx]
                st.write(f"**Точка {step}:** {loc['formatted']}")
                st.caption(f"*Исходная строка: {loc['original']}*")
                yandex_url_parts.append(f"{loc['lon']},{loc['lat']}")
            
            yandex_url_parts.append(f"{start_loc['lon']},{start_loc['lat']}")
            
            route_str = "~".join(yandex_url_parts)
            yandex_map_url = f"https://yandex.ru/maps/?rtext={route_str}&rtt=auto"
            
            st.markdown("---")
            st.link_button("🗺️ Открыть маршрут в Яндекс.Картах", yandex_map_url, type="primary")