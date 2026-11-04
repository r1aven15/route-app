import requests
import re
import math
import sys

YANDEX_API_KEY = "e60a6693-9447-4ce2-9bde-548cbbe0a23d"

def clean_address_ru(text_line):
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

print("=== ОПТИМИЗАТОР МАРШРУТОВ КРАСНОЯРСК ===")
print("Вставьте адреса (каждый с новой строки).")
print("Когда закончите, нажмите Enter, введите слово END и нажмите Enter еще раз.\n")

lines = []
while True:
    line = input()
    if line.strip().upper() == 'END':
        break
    if line.strip():
        lines.append(line)

print("\nОбработка адресов...")
locations = []
for i, line in enumerate(lines):
    addr = clean_address_ru(line)
    lat, lon, formatted = geocode_yandex(addr)
    if lat:
        locations.append({'original': line, 'formatted': formatted, 'lat': lat, 'lon': lon})
        print(f"[{i+1}/{len(lines)}] Найдено: {formatted}")
    else:
        print(f"[{i+1}/{len(lines)}] ОШИБКА: Не найден {addr}")

if len(locations) < 2:
    print("\nМало точек для маршрута.")
    sys.exit()

print("\nСтроим маршрут...")
route_indices = greedy_route_optimizer(locations)
yandex_url_parts = [f"{locations[0]['lon']},{locations[0]['lat']}"]

print("\n--- ВАШ МАРШРУТ ---")
print(f"Старт/Финиш: {locations[0]['formatted']}")

for step, idx in enumerate(route_indices[1:-1], start=1):
    loc = locations[idx]
    print(f"{step}. {loc['formatted']}")
    yandex_url_parts.append(f"{loc['lon']},{loc['lat']}")

yandex_url_parts.append(f"{locations[0]['lon']},{locations[0]['lat']}")
route_str = "~".join(yandex_url_parts)
url = f"https://yandex.ru/maps/?rtext={route_str}&rtt=auto"

print("\n=== ССЫЛКА НА КАРТУ ===")
print(url)
print("Скопируйте ссылку выше и откройте в браузере!")
