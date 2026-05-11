# pip install requests osmnx geopandas matplotlib astral shapely

import argparse
import csv
import math
import re
import webbrowser
from datetime import date, timedelta
from pathlib import Path

import osmnx as ox
import geopandas as gpd
import matplotlib.pyplot as plt

from astral import LocationInfo
from astral.sun import sun, azimuth


COORD_CSV = "eircode_coords.csv"

ox.settings.use_cache = False
ox.settings.log_console = False


def normalize_eircode(eircode: str) -> str:
    e = eircode.upper().replace(" ", "").strip()
    if len(e) != 7:
        raise ValueError(f"Eircode 格式不正确: {eircode}")
    return f"{e[:3]} {e[3:]}"


def compact_eircode(eircode: str) -> str:
    return normalize_eircode(eircode).replace(" ", "")


def ensure_csv_exists(csv_path=COORD_CSV):
    path = Path(csv_path)

    if not path.exists():
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["eircode", "lat", "lon", "address", "score"],
            )
            writer.writeheader()

        print(f"Created new coordinate CSV: {csv_path}")


def read_coord_from_csv(eircode: str, csv_path=COORD_CSV):
    ensure_csv_exists(csv_path)

    path = Path(csv_path)
    target = compact_eircode(eircode)

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            if not row.get("eircode"):
                continue

            if compact_eircode(row["eircode"]) == target:
                return {
                    "source": "local_csv",
                    "eircode": normalize_eircode(row["eircode"]),
                    "lat": float(row["lat"]),
                    "lon": float(row["lon"]),
                    "address": row.get("address", ""),
                    "score": row.get("score", "100"),
                }

    return None


def save_coord_to_csv(
    eircode,
    lat,
    lon,
    address="",
    score=100,
    csv_path=COORD_CSV,
):
    ensure_csv_exists(csv_path)

    path = Path(csv_path)
    target = compact_eircode(eircode)

    rows = []

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    updated = False

    for row in rows:
        if not row.get("eircode"):
            continue

        if compact_eircode(row["eircode"]) == target:
            row["eircode"] = normalize_eircode(eircode)
            row["lat"] = lat
            row["lon"] = lon
            row["address"] = address
            row["score"] = score
            updated = True

    if not updated:
        rows.append({
            "eircode": normalize_eircode(eircode),
            "lat": lat,
            "lon": lon,
            "address": address,
            "score": score,
        })

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["eircode", "lat", "lon", "address", "score"],
        )
        writer.writeheader()
        writer.writerows(rows)

    if updated:
        print("Updated existing Eircode coordinate.")
    else:
        print("Added new Eircode coordinate.")


def extract_lat_lon_from_google_maps_url(url: str):
    m = re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", url)
    if m:
        return float(m.group(1)), float(m.group(2))

    m = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url)
    if m:
        return float(m.group(1)), float(m.group(2))

    raise ValueError("无法从 Google Maps URL 中提取经纬度")


def browser_calibrate_eircode(eircode: str):
    eircode = normalize_eircode(eircode)
    url = f"https://www.google.com/maps/search/{eircode.replace(' ', '+')}+Ireland"

    print("\n本地坐标库中没有该 Eircode，开始手动校准。")
    print("浏览器会打开 Google Maps。")
    print("请等地图定位完成后，复制浏览器地址栏 URL 粘贴回来。")
    print("打开:", url)

    webbrowser.open(url)

    pasted_url = input("\n请粘贴 Google Maps 地址栏 URL: ").strip()

    lat, lon = extract_lat_lon_from_google_maps_url(pasted_url)

    print("提取到坐标:")
    print("Lat:", lat)
    print("Lon:", lon)

    confirm = input("是否保存/更新到 eircode_coords.csv？ y/n: ").strip().lower()

    if confirm == "y":
        save_coord_to_csv(
            eircode=eircode,
            lat=lat,
            lon=lon,
            address="Google Maps manual calibrated",
            score=100,
        )

    return {
        "source": "google_maps_manual_url",
        "eircode": eircode,
        "lat": lat,
        "lon": lon,
        "address": "Google Maps manual calibrated",
        "score": 100,
    }


def geocode_eircode(eircode: str, recalibrate=False):
    ensure_csv_exists()

    if not recalibrate:
        local = read_coord_from_csv(eircode)
        if local:
            print("Using local calibrated coordinate.")
            return local

    return browser_calibrate_eircode(eircode)


def get_sun_angles(lat, lon, eircode, month, year):
    place = LocationInfo(
        name=eircode,
        region="Ireland",
        timezone="Europe/Dublin",
        latitude=lat,
        longitude=lon,
    )

    d = date(year, month, 15)
    s = sun(place.observer, date=d, tzinfo=place.timezone)

    t = s["sunrise"].replace(minute=0, second=0, microsecond=0)
    if t < s["sunrise"]:
        t += timedelta(hours=1)

    result = []

    while t <= s["sunset"]:
        bearing = azimuth(place.observer, t)
        result.append((t, bearing))
        t += timedelta(hours=1)

    return d, s["sunrise"], s["sunset"], result


def load_buildings_and_roads(lat, lon, view_m):
    search_dist = max(view_m * 3, 250)

    buildings = ox.features_from_point(
        (lat, lon),
        tags={"building": True},
        dist=search_dist,
    ).to_crs("EPSG:3857")

    buildings = buildings[
        buildings.geometry.type.isin(["Polygon", "MultiPolygon"])
    ].copy()

    graph = ox.graph_from_point(
        (lat, lon),
        dist=search_dist,
        network_type="drive",
        simplify=True,
    )

    _, roads = ox.graph_to_gdfs(graph)
    roads = roads.to_crs("EPSG:3857")

    return buildings, roads


def make_sun_map(
    eircode,
    month,
    year=2025,
    radius_m=48,
    view_m=55,
    save=False,
    snap=True,
    snap_max_distance=80,
    recalibrate=False,
):
    geo = geocode_eircode(eircode, recalibrate=recalibrate)

    eircode = geo["eircode"]
    lat = geo["lat"]
    lon = geo["lon"]

    print("Geocode source:", geo["source"])
    print("Address:", geo.get("address", ""))
    print("Score:", geo.get("score", ""))
    print("Lat/Lon:", lat, lon)

    center_gdf = gpd.GeoDataFrame(
        geometry=gpd.points_from_xy([lon], [lat]),
        crs="EPSG:4326",
    ).to_crs("EPSG:3857")

    original_center = center_gdf.geometry.iloc[0]
    cx, cy = original_center.x, original_center.y

    buildings, roads = load_buildings_and_roads(lat, lon, view_m)

    print("Buildings found:", len(buildings))
    print("Road edges found:", len(roads))

    nearest_building = None

    if len(buildings) > 0:
        buildings["dist_to_center"] = buildings.geometry.distance(original_center)
        nearest_building = buildings.sort_values("dist_to_center").head(1)
        nearest_dist = float(nearest_building["dist_to_center"].iloc[0])

        print("Nearest building distance:", round(nearest_dist, 2), "m")

        if snap and nearest_dist <= snap_max_distance:
            snap_point = nearest_building.geometry.iloc[0].representative_point()
            cx, cy = snap_point.x, snap_point.y
            print("Snapped sun center to nearest building.")
            print("Snap distance:", round(nearest_dist, 2), "m")
        elif snap:
            print("Nearest building too far, not snapping.")
    else:
        print("No building polygon found near this Eircode.")

    d, sunrise, sunset, angles = get_sun_angles(lat, lon, eircode, month, year)

    fig, ax = plt.subplots(figsize=(10, 10))

    if len(roads) > 0:
        roads.plot(
            ax=ax,
            linewidth=2.5,
            color="#9fb0bd",
            alpha=0.95,
            zorder=1,
        )

    if len(buildings) > 0:
        buildings.plot(
            ax=ax,
            facecolor="#dfe5ec",
            edgecolor="#2f3b46",
            linewidth=1.4,
            alpha=1.0,
            zorder=2,
        )

    if nearest_building is not None:
        nearest_building.plot(
            ax=ax,
            facecolor="#ffcc66",
            edgecolor="#cc6600",
            linewidth=2.5,
            alpha=0.95,
            zorder=3,
        )

    ax.scatter(
        [original_center.x],
        [original_center.y],
        s=45,
        color="red",
        edgecolor="white",
        linewidth=1,
        zorder=9,
    )

    arc_x = []
    arc_y = []

    for t, bearing in angles:
        rad = math.radians(bearing)

        x = cx + radius_m * math.sin(rad)
        y = cy + radius_m * math.cos(rad)

        arc_x.append(x)
        arc_y.append(y)

        ax.plot(
            [cx, x],
            [cy, y],
            linewidth=1.2,
            alpha=0.6,
            zorder=4,
        )

        ax.text(
            x,
            y,
            t.strftime("%H:%M"),
            fontsize=9,
            ha="center",
            va="center",
            zorder=6,
        )

    if len(arc_x) >= 2:
        ax.plot(
            arc_x,
            arc_y,
            linewidth=4.8,
            color="#6b3a2f",
            alpha=0.92,
            zorder=5,
        )

    ax.scatter(
        [cx],
        [cy],
        s=95,
        color="blue",
        edgecolor="white",
        linewidth=1.5,
        zorder=10,
    )

    ax.text(
        cx,
        cy - 4,
        eircode,
        fontsize=11,
        ha="center",
        va="top",
        zorder=11,
    )

    ax.set_xlim(cx - view_m, cx + view_m)
    ax.set_ylim(cy - view_m, cy + view_m)
    ax.set_aspect("equal")
    ax.axis("off")

    ax.set_title(
        f"Sun Arc - {eircode} - {d}\n"
        f"Sunrise {sunrise.strftime('%H:%M')} | Sunset {sunset.strftime('%H:%M')}"
    )

    if save:
        filename = f"sun_arc_{eircode.replace(' ', '')}_{year}_{month:02d}.png"
        plt.savefig(filename, dpi=260, bbox_inches="tight", pad_inches=0.05)
        print("Saved:", filename)

    plt.show()
    plt.close(fig)


if __name__ == "__main__":
    ensure_csv_exists()

    parser = argparse.ArgumentParser()

    parser.add_argument("--eircode", type=str)
    parser.add_argument("--month", type=int)
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--radius", type=float, default=48)
    parser.add_argument("--view", type=float, default=55)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--recalibrate", action="store_true")

    parser.add_argument(
        "--no-snap",
        action="store_true",
        help="不要把日照圆心吸附到最近建筑",
    )

    parser.add_argument(
        "--snap-max",
        type=float,
        default=80,
        help="允许吸附到最近建筑的最大距离，单位米",
    )

    args = parser.parse_args()

    eircode = args.eircode or input("Eircode: ").strip()
    month = args.month or int(input("Month 1-12: ").strip())

    make_sun_map(
        eircode=eircode,
        month=month,
        year=args.year,
        radius_m=args.radius,
        view_m=args.view,
        save=args.save,
        snap=not args.no_snap,
        snap_max_distance=args.snap_max,
        recalibrate=args.recalibrate,
    )