"""Pure 16x2 LCD page formatting (ASCII only, portable CPython + MicroPython).

Five rotating pages:
  0  System:   mode + alarm summary
  1  Soil:     Z1..Z4 relative moisture % (or -- when invalid)
  2  Air/water AIR temp + RH ; Tank temp + Rain float + Sump float
  3  Zones:    on/off + source (AUT/MAN) for Z1..Z4
  4  Life:     Mist, return pump, aerator (ON / PAUSED with remaining s)

Every render_page() result is exactly two 16-character ASCII strings.
"""
COLS = 16
PAGE_COUNT = 5

ALARM_SHORT = {
    "LOW_RAIN_WATER": "RAIN LOW",
    "SUMP_LOW": "SUMP LOW",
    "E_STOP_ENGAGED": "E-STOP",
    "IO_EXPANDER_FAULT": "EXP FAULT",
    "DHT_FAULT": "DHT FAULT",
    "SOIL_SENSOR_FAULT": "SOIL FLT",
    "TANK_TEMP_HIGH": "TANK HOT",
    "TANK_TEMP_LOW": "TANK COLD",
    "TANK_TEMP_SENSOR_FAULT": "TANK FLT",
    "CLOCK_UNSYNCED": "NO CLOCK",
}

ALARM_ORDER = [
    "IO_EXPANDER_FAULT", "E_STOP_ENGAGED", "LOW_RAIN_WATER", "SUMP_LOW",
    "DHT_FAULT", "SOIL_SENSOR_FAULT", "TANK_TEMP_SENSOR_FAULT",
    "TANK_TEMP_HIGH", "TANK_TEMP_LOW", "CLOCK_UNSYNCED",
]

MODE_SHORT = {
    "MANUAL": "MANUAL",
    "AUTO": "AUTO  ",
    "MAINTENANCE": "MAINT ",
}


def _fit(text):
    out = []
    for ch in text:
        code = ord(ch)
        out.append(ch if 32 <= code <= 126 else "?")
    s = "".join(out)
    if len(s) > COLS:
        s = s[:COLS]
    # MicroPython's str does not implement ljust(); pad explicitly.
    while len(s) < COLS:
        s += " "
    return s


def alarm_line(alarms):
    """One-line alarm summary, e.g. 'ALM: EXP FAULT+2' or 'ALM: none'."""
    active = list(alarms) if alarms else []
    if not active:
        return _fit("ALM: none")
    ordered = [c for c in ALARM_ORDER if c in active]
    ordered += sorted(c for c in active if c not in ALARM_ORDER)
    name = ALARM_SHORT.get(ordered[0], ordered[0][:9])
    more = len(ordered) - 1
    text = "ALM: " + name
    if more > 0:
        text += "+%d" % more
    return _fit(text)


def _zone_pct(rec):
    if rec["valid"]:
        pct = int(round(rec["pct"]))
        if pct < 0:
            pct = 0
        elif pct > 100:
            pct = 100
        return "%3d%%" % pct
    return " --%"


def _soil_page(state):
    soil = state["sensors"]["soil"]
    if not (soil[0]["valid"] or soil[1]["valid"]
            or soil[2]["valid"] or soil[3]["valid"]):
        return _fit("SOIL: NO SENSOR"), _fit("CHECK SOIL PROBE")
    l1 = "Z1:" + _zone_pct(soil[0]) + " Z2:" + _zone_pct(soil[1])
    l2 = "Z3:" + _zone_pct(soil[2]) + " Z4:" + _zone_pct(soil[3])
    return _fit(l1), _fit(l2)


def _air_water_page(state):
    s = state["sensors"]
    air = s["air"]
    if air["valid"] and air["temp_c"] is not None and air["rh_pct"] is not None:
        l1 = "AIR %4.1fC %3d%%" % (float(air["temp_c"]), int(round(air["rh_pct"])))
    else:
        l1 = "AIR: NO SENSOR"
    tank = s["tank_water"]
    if tank["valid"] and tank["temp_c"] is not None:
        t_s = "%.1f" % float(tank["temp_c"])
    else:
        t_s = "NONE"
    if s["rain_tank"]["valid"]:
        rain = "LO" if s["rain_tank"]["low"] else "OK"
    else:
        rain = "NO"
    if s["sump"]["valid"]:
        sump = "LO" if s["sump"]["low"] else "OK"
    else:
        sump = "NO"
    l2 = "T:%4s R:%s S:%s" % (t_s, rain, sump)
    return _fit(l1), _fit(l2)


def _zone_state(z):
    if not z["on"]:
        return "OFF"
    if z["source"] == "auto":
        return "AUT"
    if z["source"] == "manual":
        return "MAN"
    return "ON "


def _zone_page(state):
    z = state["actuators"]["irrigation"]
    l1 = "Z1:%s Z2:%s" % (_zone_state(z[0]), _zone_state(z[1]))
    l2 = "Z3:%s Z4:%s" % (_zone_state(z[2]), _zone_state(z[3]))
    return _fit(l1), _fit(l2)


def _bin(on):
    return "ON " if on else "OFF"


def _life_page(state):
    a = state["actuators"]
    m = a["mist"]
    rp = a["return_pump"]
    aer = a["aerator"]
    l1 = "MIST:" + _bin(m["on"]) + " RET:" + _bin(rp["on"])
    if aer["paused"]:
        l2 = "AER:PAUSED %ds" % int(aer["remaining_s"])
    else:
        l2 = "AER:ON"
    return _fit(l1), _fit(l2)


def render_page(state, page):
    """Return (line1, line2), each exactly COLS characters of ASCII."""
    page = int(page) % PAGE_COUNT
    if page == 0:
        mode = MODE_SHORT.get(state["mode"], "??????")
        return _fit("FARM LOOP " + mode), alarm_line(state["alarms"])
    if page == 1:
        return _soil_page(state)
    if page == 2:
        return _air_water_page(state)
    if page == 3:
        return _zone_page(state)
    return _life_page(state)


def render_message(line1, line2=""):
    """Return a fixed two-line message padded to 16 characters per line."""
    return _fit(line1 or ""), _fit(line2 or "")


def pages(state):
    return [render_page(state, i) for i in range(PAGE_COUNT)]
