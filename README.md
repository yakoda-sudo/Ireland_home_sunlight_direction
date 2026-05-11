# Ireland_home_sunlight_direction
🌞 SunnyDays

Solar arc maps for Irish homes using only an Eircode.

SunnyDays overlays hourly sun directions on top of real building footprints and roads, making it easy to see how sunlight interacts with a property throughout the day.

Built with:

* OpenStreetMap
* OSMnx
* GeoPandas
* Astral

No Google Maps API required.

⸻

Features

* ☀️ Sunrise → sunset solar arcs
* 🏠 Real building outlines
* 🛣️ Road geometry
* 📍 Eircode-based lookup
* 🎯 Auto snap to nearest building
* 💾 Local coordinate cache
* 🖼️ Optional PNG export

⸻

Install

pip install requests osmnx geopandas matplotlib astral shapely

⸻

Run

python sunnyday_on_map.py

Example:

Eircode: A96 T927
Month 1-12: 5

⸻

Save PNG

python sunnyday_on_map.py --eircode "A96 T927" --month 5 --save

⸻

Recalibrate Coordinates

python sunnyday_on_map.py --eircode "A96 T927" --month 5 --recalibrate

⸻
<img width="960" height="1020" alt="image" src="https://github.com/user-attachments/assets/066f76de-555b-4f25-a662-0401b2d6bc01" />


First-Time Calibration

On first use:

1. Google Maps opens
2. Search the Eircode
3. Copy the browser URL
4. Paste it into the terminal

Coordinates are then stored locally in:

eircode_coords.csv

⸻

Example Output

* hourly sunlight rays
* seasonal solar arc
* building alignment
* nearby roads
* building footprint highlight

Useful for:

* daylight analysis
* balconies
* gardens
* solar panels
* property orientation

⸻

Project Structure

SunnyDays/
├── sunnyday_on_map.py
├── eircode_coords.csv
├── README.md
└── examples/

⸻

Notes

* Building coverage depends on OpenStreetMap data quality.
* No paid APIs or Google billing needed.
* Coordinates are stored locally after calibration.

⸻

License

MIT
