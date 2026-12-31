"""Eine zufällige Stadt, ihre Bearbeitung in OSM und der Inhalt ihrer Kartenkacheln."""

LAYERS = (
    "api.segment",
    "api.space",
    "api.kerb_line",
    "api.parking_area",
    "api.parking_lot",
    "api.parking_entrance",
    "api.cutout",
    "api.tag_issue",
    "processing.parking_segments",
    "processing.parking_segments_label",
    "processing.parking_spaces",
    "processing.parking_poly",
)


def build_town(osm, rng):
    """Straßenraster über mehrere Kacheln mit allem, was sich gegenseitig beeinflusst."""
    streets, areas = [], []
    for row in range(5):
        points = [(x * 150, row * 300) for x in range(11)]
        # Jede Straße besteht aus zwei Ways, damit Flächen über Grenzen reichen.
        streets += [osm.way(*points[:6], width="10"), osm.way(*points[5:], width="10")]
    for column in range(0, 11, 2):
        streets.append(osm.way(*[(column * 150, y * 300) for y in range(5)], width="8"))
    for street in streets:
        osm.tag(street, **parking(rng))
    # Ein durchgehender Streifen aus vielen Ways, abwechselnd gegeneinander gezeichnet.
    for x in range(0, 1500, 150):
        ends = [(x, 1500), (x + 150, 1500)]
        side = "right" if x % 300 else "left"
        street = osm.way(*(ends[::-1] if x % 300 else ends), width="10")
        osm.tag(street, **{f"parking:{side}": "lane", f"parking:{side}:orientation": "parallel"})
    for row in range(5):
        for x in (100, 700, 1100):
            areas.append(
                osm.area(
                    x,
                    row * 300 + 5,
                    90,
                    2,
                    capacity="9",
                    parking=("lane", "street_side")[row % 2],
                    **{"street:name": ("A-Straße", "B-Straße", "C-Straße")[row % 3]},
                )
            )
        add_diagonal_areas(osm, row * 300 - 5)
        osm.way((450, row * 300), (450, row * 300 + 40), highway="service")
        # Parkfläche an einer Zufahrt, weit genug von jeder Straße
        osm.way((450, row * 300 + 40), (450, row * 300 + 120), highway="service")
        osm.area(453, row * 300 + 60, 2, 30)
        osm.way((600, row * 300), (600, row * 300 + 40), highway="track")
        add_space(osm, 400, row * 300 + rng.choice([-5, 5]), disabled="designated")
        add_space(osm, 150, row * 300 + 6, capacity="2")
        osm.node((450, row * 300 + 6), amenity="car_sharing")
        for x in (330, 745, 1210):  # auch an der Grenze zweier Ways und mit Parkfläche
            add_station(osm, x, row * 300 + rng.choice([-6, 6]))
        osm.node((1050, row * 300), highway="crossing", crossing="marked")
        osm.node((300, row * 300), highway="bus_stop")
        osm.node((1500, row * 300), highway=rng.choice(["turning_circle", "turning_loop"]))
        add_platform(osm, 290, row * 300 + rng.choice([-8, 8]))
        osm.node((740, row * 300 - 8), highway="bus_stop")
        for x in (60, 760, 1150):
            add_tree(osm, x, row * 300 + rng.choice([-7, 7]))
        # Eine Parkfläche über Kachelgrenzen, einzeln und als Ganzes erfasst.
        whole = osm.area(400, row * 300 + 5, 300, 2, parking="lane")
        parts = [osm.area(x, row * 300 + 5, 99, 2, parking="lane") for x in (400, 500, 600)]
        areas += [whole, *parts]
        # Parkplätze: an der Straße, über Kachelgrenzen, mit Stellplätzen und doppelt erfasst.
        add_lot(osm, 200 + row * 40, row * 300 + 6, 60, 30)
        add_lot(osm, 1180, row * 300 - 12, 90, 24)
        add_lot(osm, 1185, row * 300 - 10, 80, 20)
        osm.node((900, row * 300 + 50), amenity="parking_entrance", parking="underground")
        for x in range(205, 260, 3):
            add_lot(osm, x, row * 300 + 14, 2.5, 5, amenity="parking_space")
    return streets, areas


def add_diagonal_areas(osm, y):
    """Zwei Parallelogramme nebeneinander, das erste über die Grenze zweier Ways hinweg."""
    for x in (735, 767):
        corners = (x, y), (x + 32, y), (x + 35, y - 4.5), (x + 3, y - 4.5)
        osm.polygon(*corners, orientation="diagonal")


def add_lot(osm, x, y, length, depth, **tags):
    return osm.area(x, y, length, depth, **{"parking": "surface", **tags})


def add_space(osm, x, y, **tags):
    osm.node((x, y), amenity="parking", parking="lane", **tags)


def add_platform(osm, x, y):
    return osm.way((x, y), (x + 20, y), highway="footway", public_transport="platform")


def add_station(osm, x, y, **tags):
    osm.node((x, y), amenity="charging_station", **{"capacity": "2", **tags})


def add_tree(osm, x, y):
    osm.node((x, y), natural="tree", **{"obstacle:parking": "yes"})


def parking(rng):
    return {
        "parking:left": rng.choice(["lane", "separate", "no"]),
        "parking:right": rng.choice(["lane", "half_on_kerb"]),
        "parking:both:staggered": rng.choice(["yes", "no"]),
        "parking:right:orientation": rng.choice(["parallel", "diagonal", "perpendicular"]),
        "name": rng.choice(["A-Straße", "B-Straße"]),
        "cycleway:both": rng.choice(["track", "lane"]),
        "parking:right:fee": rng.choice(["yes", "no"]),
        "parking:right:restriction:conditional": rng.choice(["", "no_parking @ (Sa)"]),
    }


def edit_town(osm, rng, streets, areas):
    osm.tag(rng.choice(streets), **parking(rng))
    osm.tag(rng.choice(streets), width=rng.choice(["6", "12"]))
    add_tree(osm, rng.randrange(1500), 1500 + rng.choice([-5, 5]))
    osm.tag(rng.choice(areas), capacity=rng.choice(["4", "17"]))
    osm.delete(areas.pop(rng.randrange(len(areas))))
    osm.delete(streets.pop(rng.randrange(len(streets))))
    areas.append(osm.area(rng.randrange(1400), rng.randrange(5) * 300 + 5, 40, 2, parking="lane"))
    osm.node((rng.randrange(1, 10) * 150, 600), highway="crossing", crossing="zebra")
    x, y = rng.randrange(1, 10) * 150, rng.randrange(5) * 300
    osm.node((x, y), highway="bus_stop")
    add_platform(osm, x - 5, y + rng.choice([-7, 7]))
    add_tree(osm, x + 50, y + rng.choice([-6, 6]))
    add_space(osm, x + 70, y + rng.choice([-5, 5]))
    osm.node((x + 80, y + 6), amenity="car_sharing")
    if rng.random() < 0.5:
        add_space(osm, x + 85, y + 6, access="no", car_sharing="designated")
    add_station(osm, x + 100, y + rng.choice([-6, 6]), capacity="3")
    add_station(osm, x + 106, y + rng.choice([-6, 6]))
    if rng.random() < 0.5:
        add_space(osm, x + 95, y + 6, restriction="charging_only")
    add_lot(osm, x + 20, y - rng.choice([2, 20]), 70, 20)
    add_lot(osm, x + 30, y - 15, 2.5, 5, amenity="parking_space")
    osm.node((x + 30, y + 60), amenity="parking_entrance")
    osm.way((x, y), (x + 20, y + 40), highway="path", emergency="yes")


def contents(query, zooms=(11, 13, 14, 15)):
    """Inhalt aller Kacheln samt Rand, wie ihn der Kachelserver ausliefert."""
    found = {}
    for layer in LAYERS:
        for z, x, y, content in query(f"""
            with extent as (
                select st_transform(st_setsrid(st_extent(geom), 4326), 3857) as geom
                from core.kerb_line
            ), tile as (
                select z.z, x.x, y.y, st_transform(
                    st_tileenvelope(z.z, x.x, y.y, margin => 256 / 4096.0), 4326) as geom
                from unnest(array{list(zooms)}) as z (z)
                cross join extent as e
                cross join lateral (select 40075016.68557849 / 2 ^ z.z as size) as s
                cross join generate_series(
                    floor((st_xmin(e.geom) + 20037508.342789244) / s.size)::integer - 1,
                    floor((st_xmax(e.geom) + 20037508.342789244) / s.size)::integer + 1) as x (x)
                cross join generate_series(
                    floor((20037508.342789244 - st_ymax(e.geom)) / s.size)::integer - 1,
                    floor((20037508.342789244 - st_ymin(e.geom)) / s.size)::integer + 1) as y (y)
            )
            select t.z, t.x, t.y, md5(string_agg(l::text, '|' order by l::text))
            from tile as t inner join {layer} as l on l.geom && t.geom group by 1, 2, 3
        """):
            found[layer, z, x, y] = content
    return found
