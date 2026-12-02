#!/usr/bin/env python3
"""Regression tests for scripts/build_data.py: geocoding, place splitting, time zones, dates,
and the copy of ccf-deadlines' license.

Run: python scripts/test_build.py   (exits 1 on any failure; CI runs it before every build)

Each geocoding case is a place string that has appeared in ccfddl/ccf-deadlines or in our
own data. Expected None means the place must be left unresolved (and reported) rather than
put on the map in the wrong city.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_data as B  # noqa: E402

PLACES = {
    # country beats region, the last country wins, Georgia, China, Puerto Rico
    "Victoria, Canada": ("Victoria", "CA"),
    "Victoria, BC, Canada": ("Victoria", "CA"),
    "Tbilisi, Georgia": ("Tbilisi", "GE"),
    "Atlanta, Georgia, USA": ("Atlanta", "US"),
    "Atlanta, Georgia": ("Atlanta", "US"),
    "Lebanon, NH, USA": ("Lebanon", "US"),
    "Taipei, China": ("Taipei", "TW"),
    "Hong Kong, China": ("Hong Kong", "HK"),
    "Macau SAR, China": ("Macau", "MO"),
    "Puerto Rico Convention Center, San Juan, Puerto Rico, USA": ("San Juan", "PR"),
    "San Juan, Puerto Rico": ("San Juan", "PR"),
    "Singapore": ("Singapore", "SG"),
    "Seattle, Washington, USA": ("Seattle", "US"),
    "Walter E. Washington Convention Center, Washington, DC, USA": ("Washington DC", "US"),
    "Washington, D.C., USA": ("Washington DC", "US"),
    "Washington DC, USA": ("Washington DC", "US"),
    # country or state written without a comma
    "St. Petersburg, Florida USA": ("St. Petersburg", "US"),
    "Bedford, PA USA": ("Bedford", "US"),
    "Greenville, South Carolina USA": ("Greenville", "US"),
    "Cambridge, MA USA": ("Cambridge", "US"),
    "Portland, Maine USA": ("Portland", "US"),
    "Radisson Grenada Beach Resort Grenada": ("Saint George's", "GD"),
    # a city inside a longer phrase
    "Omni La Costa Resort & Spa in Carlsbad, CA, USA": ("Carlsbad", "US"),
    "Conference center of the School of Psychology, University of Padua, Italy": ("Padua", "IT"),
    "Jeju Island, South Korea": ("Jeju", "KR"),
    "Westin Philadelphia": ("Philadelphia", "US"),
    "Vancouver": ("Vancouver", "CA"),
    # unclear: leave unresolved
    "Australia": None,
    "Greece": None,
    "EPFL, Switzerland": None,
    "Lake Tahoe, USA": None,
    "Porto de Galinhas, Brazil": None,
    "Oakland Center, Michigan, USA": None,
    "Cambridge": None,
}

SPLITS = {
    "Atlanta, USA and Cambridge, UK": ["Atlanta, USA", "Cambridge, UK"],
    "Sydney, Australia; Atlanta, USA": ["Sydney, Australia", "Atlanta, USA"],
    "St. John's, Newfoundland and Labrador, Canada": ["St. John's, Newfoundland and Labrador, Canada"],
    "Port of Spain, Trinidad and Tobago": ["Port of Spain, Trinidad and Tobago"],
}

OFFSETS_MIN = {  # UTC offset in minutes on 2026-01-15 (winter)
    "AoE": -720, "AoE (UTC-12)": -720, "UTC": 0, "UTC+8": 480, "UTC+5:30": 330, "UTC-0:30": -30,
    "UTC−7": -420, "GMT+8": 480, "PST": -480, "ET": -300, "CET": 60, "Asia/Beijing": 480, "UTC+8 (Beijing)": 480,
}

LOCAL = {
    "2026-10-20": (23, 59, 59),
    "2026-10-20 23:59:59": (23, 59, 59),
    "2026-10-20 23:59:59 AoE": (23, 59, 59),
    "2026-10-20 12:00": (12, 0, 0),
    "2026-10-20T12:00:00": (12, 0, 0),
    "2026-10-20 11:59 PM": (23, 59, 0),
    "2026-10-20 12:00 AM": (0, 0, 0),
}

DATES = {
    ("June 29-July 1, 2026", 2026): ("2026-06-29", "2026-07-01"),
    ("March 15-20, 2026", 2026): ("2026-03-15", "2026-03-20"),
    ("December 28 - January 3, 2027", 2027): ("2026-12-28", "2027-01-03"),
    ("December 28, 2026 - January 3, 2027", 2027): ("2026-12-28", "2027-01-03"),
    ("TBD", 2027): (None, None),
}


def main():
    fails = []
    geo = B.Geocoder({})
    for place, want in PLACES.items():
        r = geo.locate(place)
        got = r and (r["city"], r["cc"])
        if got != want:
            fails.append(f"locate({place!r}) = {got}, expected {want}")
    for place, want in SPLITS.items():
        got = B.split_place(place, geo.names_country)[0]
        if got != want:
            fails.append(f"split_place({place!r}) = {got}, expected {want}")
    B.WARNINGS.clear()
    for name, want in OFFSETS_MIN.items():
        off = dt.datetime(2026, 1, 15, 12, tzinfo=B.tz_of(name)).utcoffset()
        if off != dt.timedelta(minutes=want):
            fails.append(f"tz_of({name!r}) offset {off}, expected {want} min")
    if B.WARNINGS:
        fails.append(f"known time zones raised warnings: {B.WARNINGS}")
    B.tz_of("Mars/Olympus")
    if not B.WARNINGS:
        fails.append("an unknown time zone raised no warning")
    for raw, want in LOCAL.items():
        got = B.parse_local(raw)
        if not got or (got.hour, got.minute, got.second) != want:
            fails.append(f"parse_local({raw!r}) = {got}, expected {want}")
    for (text, year), want in DATES.items():
        got = B.parse_event_dates(text, year)
        if got != want:
            fails.append(f"parse_event_dates({text!r}, {year}) = {got}, expected {want}")
    with tempfile.TemporaryDirectory() as tmp:
        src, out = os.path.join(tmp, "src"), os.path.join(tmp, "out")
        os.makedirs(src)
        lic = os.path.join(src, "LICENSE")
        with open(lic, "w", encoding="utf-8") as fh:  # wrapped mid-sentence on purpose
            fh.write("MIT License\n\nCopyright (c) 2021 CCFDDL\n\nPermission is hereby granted, free\n"
                     "of charge, to any person obtaining a copy of this software\n")
        B.copy_cs_license(src, out)
        if "Copyright (c) 2021 CCFDDL" not in open(os.path.join(out, B.CS_LICENSE), encoding="utf-8").read():
            fails.append("copy_cs_license did not ship the upstream copyright notice")
        with open(lic, "w", encoding="utf-8") as fh:
            fh.write("Copyright (c) 2030 CCFDDL. All rights reserved.\n")
        try:
            B.copy_cs_license(src, out)
            fails.append("copy_cs_license accepted a license that is not MIT")
        except SystemExit:
            pass
    total = len(PLACES) + len(SPLITS) + len(OFFSETS_MIN) + 2 + len(LOCAL) + len(DATES) + 2
    for f in fails:
        print("FAIL", f)
    print(f"{total - len(fails)}/{total} checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
