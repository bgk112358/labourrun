"""内置天文算法排盘（不依赖外部星历库）。

行星位置使用 Paul Schlyter 公开算法并加入木星/土星/天王星及月球主要摄动项；
宫位支持 Placidus（普拉西度）与 Whole Sign（整宫制）；精度满足星座、宫位与相位解读。
"""

import math
from datetime import datetime
from zoneinfo import ZoneInfo

PI = math.pi

SIGNS = [
    ("aries", "白羊座", "火象", "基本宫"),
    ("taurus", "金牛座", "土象", "固定宫"),
    ("gemini", "双子座", "风象", "变动宫"),
    ("cancer", "巨蟹座", "水象", "基本宫"),
    ("leo", "狮子座", "火象", "固定宫"),
    ("virgo", "处女座", "土象", "变动宫"),
    ("libra", "天秤座", "风象", "基本宫"),
    ("scorpio", "天蝎座", "水象", "固定宫"),
    ("sagittarius", "射手座", "火象", "变动宫"),
    ("capricorn", "摩羯座", "土象", "基本宫"),
    ("aquarius", "水瓶座", "风象", "固定宫"),
    ("pisces", "双鱼座", "水象", "变动宫"),
]
SIGN_NAMES = {code: name for code, name, _, _ in SIGNS}
SIGN_ELEMENTS = {code: element for code, _, element, _ in SIGNS}
SIGN_MODALITIES = {code: modality for code, _, _, modality in SIGNS}

PLANET_ORDER = [
    "sun",
    "moon",
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "pluto",
    "north_node",
]
PLANET_NAMES = {
    "sun": "太阳",
    "moon": "月亮",
    "mercury": "水星",
    "venus": "金星",
    "mars": "火星",
    "jupiter": "木星",
    "saturn": "土星",
    "uranus": "天王星",
    "neptune": "海王星",
    "pluto": "冥王星",
    "north_node": "北交点",
}


def _rad(deg: float) -> float:
    return deg * PI / 180.0


def _deg(rad: float) -> float:
    return rad * 180.0 / PI


def _norm360(deg: float) -> float:
    return deg % 360.0


def _sin(deg: float) -> float:
    return math.sin(_rad(deg))


def _cos(deg: float) -> float:
    return math.cos(_rad(deg))


def _tan(deg: float) -> float:
    return math.tan(_rad(deg))


def _atan2(y: float, x: float) -> float:
    return _deg(math.atan2(y, x))


def _asin(x: float) -> float:
    x = max(-1.0, min(1.0, x))
    return _deg(math.asin(x))


def _acos(x: float) -> float:
    x = max(-1.0, min(1.0, x))
    return _deg(math.acos(x))


def julian_day(dt_utc: datetime) -> float:
    y = dt_utc.year
    m = dt_utc.month
    day = dt_utc.day + (
        dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    ) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + day + b - 1524.5


def days_since_2000(dt_utc: datetime) -> float:
    d = (
        367 * dt_utc.year
        - 7 * (dt_utc.year + (dt_utc.month + 9) // 12) // 4
        + 275 * dt_utc.month // 9
        + dt_utc.day
        - 730530
    )
    ut = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    return d + ut / 24.0


def _sun_vector(d: float):
    w = 282.9404 + 4.70935e-5 * d
    e = 0.016709 - 1.151e-9 * d
    m = _norm360(356.0470 + 0.9856002585 * d)
    e_anom = m + _deg(e) * _sin(m) * (1 + e * _cos(m))
    x = _cos(e_anom) - e
    y = math.sqrt(1 - e * e) * _sin(e_anom)
    r = math.hypot(x, y)
    v = _atan2(y, x)
    lon = _norm360(v + w)
    return {
        "lon": lon,
        "r": r,
        "w": w,
        "e": e,
        "m": m,
        "xs": r * _cos(lon),
        "ys": r * _sin(lon),
    }


def _moon_longitude(d: float, sun) -> float:
    n = 125.1228 - 0.0529538083 * d
    inc = 5.1454
    w = 318.0634 + 0.1643573223 * d
    a = 60.2666
    e = 0.054900
    m = _norm360(115.3654 + 13.0649929509 * d)
    e_anom = m + _deg(e) * _sin(m) * (1 + e * _cos(m))
    xv = a * (_cos(e_anom) - e)
    yv = a * math.sqrt(1 - e * e) * _sin(e_anom)
    v = _atan2(yv, xv)
    r = math.hypot(xv, yv)
    vw = v + w
    x = r * (_cos(n) * _cos(vw) - _sin(n) * _sin(vw) * _cos(inc))
    y = r * (_sin(n) * _cos(vw) + _cos(n) * _sin(vw) * _cos(inc))
    lon = _atan2(y, x)
    lm = _norm360(sun["m"] + sun["w"])
    mm = m
    ms = sun["m"]
    nm = _norm360(n)
    l_moon = _norm360(mm + w + nm)
    dd = _norm360(l_moon - lm)
    f = _norm360(l_moon - nm)
    lon += (
        -1.274 * _sin(mm - 2 * dd)
        + 0.658 * _sin(2 * dd)
        - 0.186 * _sin(ms)
        - 0.059 * _sin(2 * mm - 2 * dd)
        - 0.057 * _sin(mm - 2 * dd + ms)
        + 0.053 * _sin(mm + 2 * dd)
        + 0.046 * _sin(2 * dd - ms)
        + 0.041 * _sin(mm - ms)
        - 0.035 * _sin(dd)
        - 0.031 * _sin(mm + ms)
        - 0.015 * _sin(2 * f - 2 * dd)
        + 0.011 * _sin(mm - 4 * dd)
    )
    return _norm360(lon)


ELEMENTS = {
    "mercury": (
        48.3313, 3.24587e-5, 7.0047, 5.00e-8, 29.1241,
        1.01444e-5, 0.387098, 0.205635, 5.59e-10, 168.6562, 4.0923344368,
    ),
    "venus": (
        76.6799, 2.46590e-5, 3.3946, 2.75e-8, 54.8910,
        1.38374e-5, 0.723330, 0.006773, -1.302e-9, 48.0052, 1.6021302244,
    ),
    "mars": (
        49.5574, 2.11081e-5, 1.8497, -1.78e-8, 286.5016,
        2.92961e-5, 1.523688, 0.093405, 2.516e-9, 18.6021, 0.5240207766,
    ),
    "jupiter": (
        100.4542, 2.76854e-5, 1.3030, -1.557e-7, 273.8777,
        1.64505e-5, 5.20256, 0.048498, 4.469e-9, 19.8950, 0.0830853001,
    ),
    "saturn": (
        113.6634, 2.38980e-5, 2.4886, -1.081e-7, 339.3939,
        2.97661e-5, 9.55475, 0.055546, -9.499e-9, 316.9670, 0.0334442282,
    ),
    "uranus": (
        74.0005, 1.3978e-5, 0.7733, 1.9e-8, 96.6612,
        3.0565e-5, 19.18171, 0.047318, 7.45e-9, 142.5905, 0.011725806,
    ),
    "neptune": (
        131.7806, 3.0173e-5, 1.7700, -2.55e-7, 272.8461,
        -6.027e-6, 30.05826, 0.008606, 2.15e-9, 260.2471, 0.005995147,
    ),
}


def _heliocentric_planet(code: str, d: float):
    if code == "pluto":
        s = 50.03 + 0.033459652 * d
        p = 238.95 + 0.003968789 * d
        lon = (
            238.9508
            + 0.00400703 * d
            - 19.799 * _sin(p)
            + 19.848 * _cos(p)
            + 0.897 * _sin(2 * p)
            - 4.956 * _cos(2 * p)
            + 0.610 * _sin(3 * p)
            + 1.211 * _cos(3 * p)
            - 0.341 * _sin(4 * p)
            - 0.190 * _cos(4 * p)
            + 0.128 * _sin(5 * p)
            - 0.034 * _cos(5 * p)
            - 0.038 * _sin(6 * p)
            + 0.031 * _cos(6 * p)
            + 0.020 * _sin(s - p)
            - 0.010 * _cos(s - p)
        )
        lat = (
            -3.9082
            - 5.453 * _sin(p)
            - 14.975 * _cos(p)
            + 3.527 * _sin(2 * p)
            + 1.673 * _cos(2 * p)
            - 1.051 * _sin(3 * p)
            + 0.328 * _cos(3 * p)
            + 0.179 * _sin(4 * p)
            - 0.292 * _cos(4 * p)
            + 0.019 * _sin(5 * p)
            + 0.100 * _cos(5 * p)
            - 0.031 * _sin(6 * p)
            - 0.026 * _cos(6 * p)
        )
        r = (
            40.72
            + 6.68 * _sin(p)
            + 6.90 * _cos(p)
            - 1.18 * _sin(2 * p)
            - 0.03 * _cos(2 * p)
            + 0.15 * _sin(3 * p)
            - 0.14 * _cos(3 * p)
        )
        x = r * _cos(lon) * _cos(lat)
        y = r * _sin(lon) * _cos(lat)
        z = r * _sin(lat)
        # 冥王星坐标相对地球轨道面需加 12° 的节点倾角修正近似（Schlyter 原公式用 lon/lat 直接）
        return x, y, z, lon, lat, r

    n0, n1, i0, i1, w0, w1, a0, e0, e1, m0, m1 = ELEMENTS[code]
    n = n0 + n1 * d
    inc = i0 + i1 * d
    w = w0 + w1 * d
    a = a0
    e = e0 + e1 * d
    m = _norm360(m0 + m1 * d)
    e_anom = m + _deg(e) * _sin(m) * (1 + e * _cos(m))
    xv = a * (_cos(e_anom) - e)
    yv = a * math.sqrt(1 - e * e) * _sin(e_anom)
    v = _atan2(yv, xv)
    r = math.hypot(xv, yv)
    vw = v + w
    xh = r * (_cos(n) * _cos(vw) - _sin(n) * _sin(vw) * _cos(inc))
    yh = r * (_sin(n) * _cos(vw) + _cos(n) * _sin(vw) * _cos(inc))
    zh = r * _sin(vw) * _sin(inc)
    lon = _atan2(yh, xh)
    lat = _atan2(zh, math.hypot(xh, yh))

    # 木星、土星、天王星主要摄动
    if code in {"jupiter", "saturn", "uranus"}:
        mj = _norm360(19.8950 + 0.0830853001 * d)
        ms = _norm360(316.9670 + 0.0334442282 * d)
        mu = _norm360(142.5905 + 0.011725806 * d)
        if code == "jupiter":
            lon += (
                -0.332 * _sin(2 * mj - 5 * ms - 67.6)
                - 0.056 * _sin(2 * mj - 2 * ms + 21)
                + 0.042 * _sin(3 * mj - 5 * ms + 21)
                - 0.036 * _sin(mj - 2 * ms)
                + 0.022 * _cos(mj - ms)
                + 0.023 * _sin(2 * mj - 3 * ms + 52)
                - 0.016 * _sin(mj - 5 * ms - 69)
            )
        elif code == "saturn":
            lon += (
                0.812 * _sin(2 * mj - 5 * ms - 67.6)
                - 0.229 * _cos(2 * mj - 4 * ms - 2)
                + 0.119 * _sin(mj - 2 * ms - 3)
                + 0.046 * _sin(2 * mj - 6 * ms - 69)
                + 0.014 * _sin(mj - 3 * ms + 32)
            )
            lat += -0.020 * _cos(2 * mj - 4 * ms - 2) + 0.018 * _sin(
                2 * mj - 6 * ms - 49
            )
        else:
            lon += (
                0.040 * _sin(ms - 2 * mu + 6)
                + 0.035 * _sin(ms - 3 * mu + 33)
                - 0.015 * _sin(mj - mu + 20)
            )
        xh = r * _cos(lon) * _cos(lat)
        yh = r * _sin(lon) * _cos(lat)
        zh = r * _sin(lat)
    return xh, yh, zh, lon, lat, r


def _geocentric_longitudes(d: float) -> dict[str, float]:
    sun = _sun_vector(d)
    result: dict[str, float] = {"sun": sun["lon"]}
    result["moon"] = _moon_longitude(d, sun)
    for code in ["mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]:
        xh, yh, zh, _, _, _ = _heliocentric_planet(code, d)
        xg = xh + sun["xs"]
        yg = yh + sun["ys"]
        result[code] = _atan2(yg, xg) % 360.0
    # 平北交点（Meeus）
    t = d / 36525.0
    node = 125.04452 - 1934.136261 * t + 0.0020708 * t * t + t * t * t / 450000.0
    result["north_node"] = _norm360(node)
    return result


def _obliquity(d: float) -> float:
    return 23.4393 - 3.563e-7 * d


def _placidus_cusps(ramc: float, lat: float, eps: float) -> list[float]:
    mc = _norm360(_atan2(_sin(ramc), _cos(ramc) * _cos(eps)))
    asc = _norm360(
        _atan2(
            _cos(ramc),
            -(_sin(ramc) * _cos(eps) + _tan(lat) * _sin(eps)),
        )
    )

    def solve(kind: int, guess: float) -> float:
        lon = _norm360(guess)
        for _ in range(40):
            decl = _asin(_sin(eps) * _sin(lon))
            x = -_tan(lat) * _tan(decl)
            sd = _acos(x)
            sn = 180.0 - sd
            if kind == 11:
                h = -sd / 3.0
            elif kind == 12:
                h = -2.0 * sd / 3.0
            elif kind == 2:
                h = -(sd + sn / 3.0)
            else:
                h = -(sd + 2.0 * sn / 3.0)
            ra = _norm360(ramc - h)
            new_lon = _norm360(_atan2(_sin(ra), _cos(ra) * _cos(eps)))
            if abs((new_lon - lon + 180.0) % 360.0 - 180.0) < 1e-6:
                lon = new_lon
                break
            lon = new_lon
        return lon

    c11 = solve(11, mc + 25.0)
    c12 = solve(12, mc + 50.0)
    c2 = solve(2, asc + 25.0)
    c3 = solve(3, asc + 50.0)
    cusps = [
        asc,
        c2,
        c3,
        _norm360(mc + 180.0),
        _norm360(c11 + 180.0),
        _norm360(c12 + 180.0),
        _norm360(asc + 180.0),
        _norm360(c2 + 180.0),
        _norm360(c3 + 180.0),
        mc,
        c11,
        c12,
    ]
    return cusps


def _whole_sign_cusps(asc: float) -> list[float]:
    start = int(asc // 30.0) * 30.0
    return [_norm360(start + 30.0 * i) for i in range(12)]


def _house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        a = cusps[i]
        b = cusps[(i + 1) % 12]
        if a <= b:
            if a <= lon < b:
                return i + 1
        else:
            if lon >= a or lon < b:
                return i + 1
    return 1


def sign_of(lon: float) -> dict:
    idx = int(_norm360(lon) // 30.0) % 12
    code, name, element, modality = SIGNS[idx]
    in_sign = _norm360(lon) - idx * 30.0
    deg = int(in_sign)
    minute = int(round((in_sign - deg) * 60.0))
    if minute >= 60:
        minute = 0
        deg += 1
    return {
        "code": code,
        "name": name,
        "element": element,
        "modality": modality,
        "degree": round(in_sign, 2),
        "degreeText": f"{deg}°{minute:02d}′",
    }


def calculate_chart(
    birth_local: datetime,
    lat: float,
    lng: float,
    timezone_name: str,
    house_system: str = "placidus",
) -> dict:
    tz = ZoneInfo(timezone_name)
    local_aware = birth_local.replace(tzinfo=tz)
    utc = local_aware.astimezone(ZoneInfo("UTC"))
    d = days_since_2000(utc)
    jd = julian_day(utc)
    eps = _obliquity(d)
    t = (jd - 2451545.0) / 36525.0
    gmst = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * t * t
        - t * t * t / 38710000.0
    )
    ramc = _norm360(gmst + lng)

    mc = _norm360(_atan2(_sin(ramc), _cos(ramc) * _cos(eps)))
    asc = _norm360(
        _atan2(
            _cos(ramc),
            -(_sin(ramc) * _cos(eps) + _tan(lat) * _sin(eps)),
        )
    )
    if house_system == "whole":
        cusps = _whole_sign_cusps(asc)
    else:
        cusps = _placidus_cusps(ramc, lat, eps)

    lons = _geocentric_longitudes(d)
    prev = _geocentric_longitudes(d - 1.0)
    planets = []
    for code in PLANET_ORDER:
        lon = lons[code]
        sign = sign_of(lon)
        house = _house_of(lon, cusps)
        if code in {"sun", "moon", "north_node"}:
            retrograde = False
        else:
            diff = (lon - prev[code] + 180.0) % 360.0 - 180.0
            retrograde = diff < 0
        planets.append(
            {
                "code": code,
                "name": PLANET_NAMES[code],
                "longitude": round(lon, 4),
                "sign": sign,
                "house": house,
                "retrograde": retrograde,
            }
        )

    houses = []
    for i, cusp in enumerate(cusps):
        sign = sign_of(cusp)
        houses.append(
            {
                "house": i + 1,
                "cusp": round(cusp, 4),
                "sign": sign["code"],
                "signName": sign["name"],
                "degree": round(_norm360(cusp) - int(cusp // 30) * 30, 2),
            }
        )

    asc_sign = sign_of(asc)
    mc_sign = sign_of(mc)
    element_counts: dict[str, int] = {"火象": 0, "土象": 0, "风象": 0, "水象": 0}
    modality_counts: dict[str, int] = {"基本宫": 0, "固定宫": 0, "变动宫": 0}
    for item in planets:
        if item["code"] == "north_node":
            continue
        element_counts[item["sign"]["element"]] += 1
        modality_counts[item["sign"]["modality"]] += 1
    return {
        "utc": utc.isoformat(),
        "jd": round(jd, 5),
        "houseSystem": house_system,
        "planets": planets,
        "houses": houses,
        "angles": {
            "asc": {"longitude": round(asc, 4), **asc_sign, "house": 1},
            "mc": {"longitude": round(mc, 4), **mc_sign, "house": 10},
        },
        "elements": element_counts,
        "modalities": modality_counts,
    }


def compute_aspects(
    planets: list[dict],
    angles: dict,
    aspect_rules: list[dict],
) -> list[dict]:
    points: list[dict] = [
        {
            "code": item["code"],
            "name": item["name"],
            "longitude": item["longitude"],
        }
        for item in planets
        if item["code"] != "north_node"
    ]
    points.append(
        {
            "code": "asc",
            "name": "上升",
            "longitude": angles["asc"]["longitude"],
        }
    )
    points.append(
        {
            "code": "mc",
            "name": "天顶",
            "longitude": angles["mc"]["longitude"],
        }
    )
    found: list[dict] = []
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            a = points[i]
            b = points[j]
            delta = abs(a["longitude"] - b["longitude"]) % 360.0
            if delta > 180.0:
                delta = 360.0 - delta
            for rule in aspect_rules:
                orb = abs(delta - rule["angle"])
                if orb <= rule["orb"]:
                    found.append(
                        {
                            "point1": a["code"],
                            "point1Name": a["name"],
                            "point2": b["code"],
                            "point2Name": b["name"],
                            "aspect": rule["code"],
                            "aspectName": rule["name_cn"],
                            "symbol": rule.get("symbol") or "",
                            "nature": rule.get("nature") or "",
                            "orb": round(orb, 2),
                            "description": rule.get("description") or "",
                        }
                    )
                    break
    found.sort(key=lambda item: item["orb"])
    return found


def compute_synastry_aspects(
    planets_a: list[dict],
    planets_b: list[dict],
    aspect_rules: list[dict],
) -> list[dict]:
    points_a = [
        {"code": item["code"], "name": item["name"], "longitude": item["longitude"]}
        for item in planets_a
        if item["code"] != "north_node"
    ]
    points_b = [
        {"code": item["code"], "name": item["name"], "longitude": item["longitude"]}
        for item in planets_b
        if item["code"] != "north_node"
    ]
    found: list[dict] = []
    for a in points_a:
        for b in points_b:
            delta = abs(a["longitude"] - b["longitude"]) % 360.0
            if delta > 180.0:
                delta = 360.0 - delta
            for rule in aspect_rules:
                orb = abs(delta - rule["angle"])
                if orb <= rule["orb"]:
                    found.append(
                        {
                            "point1": "a_" + a["code"],
                            "point1Name": "A·" + a["name"],
                            "point2": "b_" + b["code"],
                            "point2Name": "B·" + b["name"],
                            "aspect": rule["code"],
                            "aspectName": rule["name_cn"],
                            "symbol": rule.get("symbol") or "",
                            "nature": rule.get("nature") or "",
                            "orb": round(orb, 2),
                            "description": rule.get("description") or "",
                        }
                    )
                    break
    found.sort(key=lambda item: item["orb"])
    return found
