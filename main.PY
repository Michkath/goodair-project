import os
import requests
from dotenv import load_dotenv


load_dotenv()
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
AQICN_API_KEY = os.getenv("AQICN_API_KEY")


cities = ["Paris", "Lyon", "Marseille", "Toulouse", "Lille"]

results = []

for city in cities:
    
    geo_url = f"http://api.openweathermap.org/geo/1.0/direct?q={city}&limit=1&appid={OPENWEATHER_API_KEY}"
    geo_data = requests.get(geo_url).json()
    
    if not geo_data:
        print(f"Ville non trouvée : {city}")
        continue

    lat = geo_data[0]['lat']
    lon = geo_data[0]['lon']

    
    onecall_url = f"https://api.openweathermap.org/data/3.0/onecall?lat={lat}&lon={lon}&exclude=minutely,hourly,daily,alerts&appid={OPENWEATHER_API_KEY}&units=metric"
    weather_data = requests.get(onecall_url).json()
    
    
    air_url = f"https://api.waqi.info/feed/{city}/?token={AQICN_API_KEY}"
    air_data = requests.get(air_url).json()
    
    
    current = weather_data['current']
    iaqi = air_data["data"].get("iaqi", {})

    result = {
        "city": city,
        "timestamp": current["dt"],

        # météo
        "temp": current.get("temp"),
        "feels_like": current.get("feels_like"),
        "humidity": current.get("humidity"),
        "pressure": current.get("pressure"),
        "wind_speed": current.get("wind_speed"),
        "wind_deg": current.get("wind_deg"),
        "clouds": current.get("clouds"),
        "uvi": current.get("uvi"),

        # air
        "aqi": air_data["data"].get("aqi"),
        "pm25": iaqi.get("pm25", {}).get("v"),
        "pm10": iaqi.get("pm10", {}).get("v"),
        "no2": iaqi.get("no2", {}).get("v"),
        "o3": iaqi.get("o3", {}).get("v"),
    }

    results.append(result)

# 5️⃣ Affichage
for r in results:
    print(r)