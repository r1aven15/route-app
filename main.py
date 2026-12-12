import requests
import re
import math
import sys
import os

YANDEX_API_KEY = os.environ.get("YANDEX_API_KEY")
if not YANDEX_API_KEY:
    raise SystemExit("Set YANDEX_API_KEY in environment")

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

def greedy_route_optimizer(locations):
    if len(locations) < 2: return list(range(len(locations)))
    unvisited = list(range(len(locations)))
    current = 0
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
    return route

print("=== ГЕНЕРАТОР КАРТЫ МАРШРУТА ===")
print("Вставьте адреса (каждый с новой строки).")
print("Когда закончите, нажмите Enter, введите слово END и нажмите Enter.\n")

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
        locations.append({'formatted': formatted, 'lat': lat, 'lon': lon})
        print(f"[{i+1}/{len(lines)}] Найдено: {formatted}")
    else:
        print(f"[{i+1}/{len(lines)}] ОШИБКА: Не найден {addr}")

if len(locations) < 2:
    print("\nМало точек для маршрута.")
    sys.exit()

print("\nОптимизация порядка...")
route_indices = greedy_route_optimizer(locations)

# Формируем данные для карты
points_js = []
for step, idx in enumerate(route_indices):
    loc = locations[idx]
    points_js.append(f"{{ coords: [{loc['lat']}, {loc['lon']}], name: '{step+1}. {loc['formatted']}' }}")

html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Маршрут</title>
    <script src="https://api-maps.yandex.ru/2.1/?apikey={YANDEX_API_KEY}&lang=ru_RU" type="text/javascript"></script>
    <style>
        html, body, #map {{ width: 100%; height: 100%; padding: 0; margin: 0; }}
        .info-panel {{ position: absolute; top: 10px; left: 10px; z-index: 100; background: white; padding: 10px; border-radius: 8px; font-family: sans-serif; box-shadow: 0 2px 6px rgba(0,0,0,0.3); max-height: 80vh; overflow-y: auto; }}
        .info-panel h3 {{ margin-top: 0; font-size: 16px; }}
        .info-panel p {{ margin: 5px 0; font-size: 14px; }}
    </style>
</head>
<body>
    <div id="map"></div>
    <div class="info-panel">
        <h3>Порядок объезда:</h3>
        {''.join([f"<p><b>{i+1}.</b> {locations[idx]['formatted']}</p>" for i, idx in enumerate(route_indices)])}
    </div>
    <script type="text/javascript">
        ymaps.ready(init);
        function init() {{
            var myMap = new ymaps.Map("map", {{
                center: [{locations[0]['lat']}, {locations[0]['lon']}],
                zoom: 11,
                controls: ['zoomControl', 'fullscreenControl']
            }});

            var points = [{','.join(points_js)}];
            var myRoute = new ymaps.multiRouter.MultiRoute({{
                referencePoints: points.map(p => p.coords),
                params: {{
                    routingMode: "auto"
                }}
            }}, {{
                boundsAutoApply: true,
                wayPointVisible: true,
                routeActiveStrokeWidth: 6,
                routeActiveStrokeColor: "#2c6bfa"
            }});

            myMap.geoObjects.add(myRoute);

            // Добавляем метки с номерами
            points.forEach(function(p, i) {{
                var placemark = new ymaps.Placemark(p.coords, {{
                    iconContent: i + 1,
                    balloonContent: p.name
                }}, {{
                    preset: 'islands#blueStretchyIcon'
                }});
                myMap.geoObjects.add(placemark);
            }});
        }}
    </script>
</body>
</html>
"""

with open("map.html", "w", encoding="utf-8") as f:
    f.write(html_content)

print("\n=== ГОТОВО! ===")
print("Карта создана. Файл map.html лежит в папке 'логист'.")
print("Открой файл map.html через любой браузер на телефоне (или на компьютере).")
