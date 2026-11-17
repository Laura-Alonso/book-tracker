#!/usr/bin/env python3
"""Build static/world.json, the outlines for the dashboard's country map.

The source is Natural Earth's 1:110m countries, which are public domain
(https://www.naturalearthdata.com/about/terms-of-use/). The release is pinned so
the map only changes when this script is edited and run again.

  python3 -B scripts/build_world_map.py

Shapes are projected once here, with the Equal Earth projection, so that the
browser only draws ready-made SVG paths. Antarctica and open-ocean territories
are left out because no author's country can be there.
"""
import json
import math
import sys
import unicodedata
import urllib.request
from pathlib import Path

SOURCE = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
    "v5.1.2/geojson/ne_110m_admin_0_countries.geojson"
)
OUTPUT = Path(__file__).resolve().parent.parent / "static" / "world.json"
WIDTH = 1000
CONTINENTS = ("Africa", "Asia", "Europe", "North America", "Oceania", "South America")
NAME_FIELDS = ("NAME", "NAME_LONG", "ADMIN", "GEOUNIT", "BRK_NAME", "NAME_SORT", "FORMAL_EN", "NAME_EN", "NAME_ES")

# Names that Wikidata or people commonly use but Natural Earth doesn't list.
EXTRA_NAMES = {
    "CHN": ["People's Republic of China"],
    "NLD": ["Kingdom of the Netherlands", "Holland"],
    "DNK": ["Kingdom of Denmark"],
    "GBR": ["UK", "Great Britain", "England", "Scotland", "Wales", "Northern Ireland",
            "Inglaterra", "Escocia", "Gales", "Gran Bretaña"],
    "USA": ["USA", "US", "United States of America", "EEUU", "EE. UU."],
    "CIV": ["Ivory Coast", "Côte d'Ivoire"],
    "CZE": ["Czech Republic", "Czechia", "República Checa", "Chequia"],
    "TLS": ["East Timor", "Timor-Leste"],
    "IRL": ["Republic of Ireland"],
    "PSE": ["State of Palestine", "Palestine"],
    "GMB": ["The Gambia", "Gambia"],
    "BHS": ["The Bahamas", "Bahamas"],
    "RUS": ["Russian Federation"],
    "TWN": ["Republic of China"],
    "MKD": ["North Macedonia", "Macedonia"],
    "SWZ": ["Eswatini", "Swaziland"],
    "COD": ["Democratic Republic of the Congo", "DR Congo"],
    "COG": ["Republic of the Congo"],
}

# Countries too small to have an outline at this scale still belong to a continent.
OFF_MAP = {
    "Europe": ["Andorra", "Liechtenstein", "Malta", "Monaco", "San Marino", "Vatican City", "Holy See"],
    "Asia": ["Bahrain", "Hong Kong", "Macau", "Maldives", "Singapore"],
    "Africa": ["Cape Verde", "Comoros", "Mauritius", "São Tomé and Príncipe", "Seychelles"],
    "North America": ["Antigua and Barbuda", "Barbados", "Dominica", "Grenada", "Saint Kitts and Nevis",
                      "Saint Lucia", "Saint Vincent and the Grenadines"],
    "Oceania": ["Kiribati", "Marshall Islands", "Micronesia", "Nauru", "Palau", "Samoa", "Tonga", "Tuvalu"],
}

# Overseas parts left off a country's outline, so it shades only where readers
# expect it. France's outline includes French Guiana, in South America.
OVERSEAS = {
    "FRA": lambda lon, lat: lon < -20,
}

# Equal Earth projection (Šavrič, Patterson and Jenny, 2018).
A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
M = math.sqrt(3) / 2
X_LIMIT = math.pi / (M * A1)


def name_key(name):
    """Must match nameKey in static/app.js and places.name_key."""
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().split())


def project(lon, lat):
    lam, phi = math.radians(lon), math.radians(lat)
    theta = math.asin(M * math.sin(phi))
    t2, t6 = theta * theta, theta ** 6
    x = lam * math.cos(theta) / (M * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2)))
    y = theta * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


def rings(geometry):
    if geometry["type"] == "Polygon":
        return geometry["coordinates"]
    return [ring for polygon in geometry["coordinates"] for ring in polygon]


def main():
    request = urllib.request.Request(SOURCE, headers={"User-Agent": "BookTracker map builder"})
    with urllib.request.urlopen(request, timeout=60) as response:
        source = json.load(response)

    scale = WIDTH / (2 * X_LIMIT)
    kept = [f for f in source["features"] if f["properties"]["CONTINENT"] in CONTINENTS]
    projected = []
    for feature in kept:
        overseas = OVERSEAS.get(feature["properties"]["ADM0_A3"])
        kept_rings = [
            ring for ring in rings(feature["geometry"])
            if not (overseas and overseas(*ring[0]))
        ]
        shapes = [[project(lon, lat) for lon, lat in ring] for ring in kept_rings]
        projected.append((feature["properties"], shapes))
    top = max(y for _, shapes in projected for ring in shapes for _, y in ring)
    bottom = min(y for _, shapes in projected for ring in shapes for _, y in ring)

    features, aliases, clashes = [], {}, []
    for props, shapes in projected:
        code = props["ADM0_A3"]
        parts = []
        for ring in shapes:
            points = []
            for x, y in ring:
                point = "{:.1f} {:.1f}".format((x + X_LIMIT) * scale, (top - y) * scale)
                if not points or points[-1] != point:
                    points.append(point)
            if len(points) > 2:
                parts.append("M" + " ".join(points) + "Z")
        features.append({"id": code, "name": props["NAME"], "continent": props["CONTINENT"], "d": "".join(parts)})
        names = [props.get(field) for field in NAME_FIELDS] + EXTRA_NAMES.get(code, [])
        for name in names:
            if not name:
                continue
            key = name_key(name)
            if aliases.setdefault(key, code) != code:
                clashes.append((key, aliases[key], code))

    world = {
        "source": "Natural Earth 1:110m countries v5.1.2, public domain",
        "width": WIDTH,
        "height": round((top - bottom) * scale, 1),
        "features": sorted(features, key=lambda feature: feature["name"]),
        "aliases": dict(sorted(aliases.items())),
        "off_map": {name_key(name): continent for continent, names in OFF_MAP.items() for name in names},
    }
    OUTPUT.write_text(json.dumps(world, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print("Wrote {} countries and {} names to {} ({} KB)".format(
        len(features), len(aliases), OUTPUT.name, OUTPUT.stat().st_size // 1024))
    for key, first, second in clashes:
        print("Name {!r} kept for {}, also used by {}".format(key, first, second), file=sys.stderr)


if __name__ == "__main__":
    main()
