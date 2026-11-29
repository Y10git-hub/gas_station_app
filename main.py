from fastapi import FastAPI
from fastapi.responses import FileResponse
import requests
from math import radians, sin, cos, sqrt, atan2
import time

app = FastAPI()

@app.get("/")
def index():
	return FileResponse("index.html")

@app.get("/manifest.json")
def manifest():
	return FileResponse("manifest.json")

@app.get("/sw.js")
def service_worker():
	return FileResponse("sw.js")

@app.get("/search")
def search(
	address: str = "",
	latitude: float | None = None,
	longitude: float | None = None
	):
	headers = {
		"User-Agent": "GasStationSearchApp/1.0"
	}
	# 住所から緯度・経度を取得
	if latitude is None or longitude is None:
		url = "https://nominatim.openstreetmap.org/search"
		params = {
			"q": address,
			"format": "jsonv2",
			"limit": 1
		}
		
		
		response = requests.get(url, params=params, headers=headers)
		data = response.json()

		if len(data) == 0:
			return {"message": "住所が見つかりませんでした"}

		latitude = float(data[0]["lat"])
		longitude = float(data[0]["lon"])

	# Overpass APIで周辺のガソリンスタンドを検索
	overpass_url = "https://overpass.kumi.systems/api/interpreter"
	query = f"""
	[out:json];
	(
		node["amenity"="fuel"](around:1500,{latitude},{longitude});
		way["amenity"="fuel"](around:1500,{latitude},{longitude});
	);
	out center;
	"""

	for i in range(3):
		response = requests.post(
			overpass_url,
			data={"data": query},
			headers=headers,
			timeout=1800
		)
		if response.status_code == 200:
			break
		if response.status_code == 502 or response.status_code == 504:
			wait_time = 2 ** (i + 1)
			print(wait_time, "秒後に再試行します")
			time.sleep(wait_time)
		else:
			break
	if response.status_code != 200:
		return {"message": "現在サーバーが混雑しています。時間をおいて再検索してください"}

	
	print("ステータスコード:", response.status_code)
	print("Content-Type:", response.headers.get("Content-Type"))
	print("レスポンス内容:", response.text[:1000])

	overpass_data = response.json()

	results = []

	for station in overpass_data.get("elements", []):
		tags = station.get("tags", {})
		name = tags.get("name", "名称不明")
		opening_hours = tags.get("opening_hours", "営業時間不明")
		self_service = tags.get("self_service", "情報なし")
		car_wash = tags.get("car_wash", "情報なし")
		cash = tags.get("payment:cash", "情報なし")
		visa = tags.get("payment:visa", "情報なし")
		mastercard = tags.get("payment:mastercard", "情報なし")
		jcb = tags.get("payment:jcb", "情報なし")
		amex = tags.get("payment:amex", "情報なし")
		paypay = tags.get("payment:paypay", "情報なし")
		suica = tags.get("payment:suica", "情報なし")
		rakuten_pay = tags.get("payment:rakuten_pay", "情報なし")
		
		if "lat" in station:
			station_lat = station["lat"]
			station_lon = station["lon"]
		else:
			station_lat = station["center"]["lat"]
			station_lon = station["center"]["lon"]

		# 距離を計算
		lat1 = radians(latitude)
		lon1 = radians(longitude)
		lat2 = radians(station_lat)
		lon2 = radians(station_lon)

		dlat = lat2 - lat1
		dlon = lon2 - lon1

		a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
		c = 2 * atan2(sqrt(a), sqrt(1 - a))

		distance = 6371000 * c

		results.append({
			"name": name,
			"latitude": station_lat,
			"longitude": station_lon,
			"distance": round(distance),
			"opening_hours": opening_hours,
			"self_service": self_service,
			"car_wash": car_wash,
			"cash": cash,
			"visa": visa,
			"mastercard": mastercard,
			"jcb": jcb,
			"amex": amex,
			"paypay": paypay,
			"suica": suica,
			"rakuten_pay": rakuten_pay,
			"regular": None,
			"high_octane": None,
			"diesel": None
		})

	results.sort(key=lambda station: station["distance"])

	return {
		"latitude": latitude,
		"longitude": longitude,
		"stations": results
	}
