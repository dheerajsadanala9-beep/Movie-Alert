from poller import is_available_venue_any_date

cfg = {
    "booking_movie_id": "ET00526402",
    "venue_code": "ALUC"
}

tests = [
    (
        "Dune 3 at Allu Cinemas",
        "/movies/hyderabad/seat-layout/ET00526402/ALUC/7518/20261218",
        True
    ),
    (
        "Different movie at Allu Cinemas",
        "/movies/hyderabad/seat-layout/ET00526371/ALUC/7518/20261218",
        False
    ),
    (
        "Dune 3 at another theatre",
        "/movies/hyderabad/seat-layout/ET00526402/OTHER/7518/20261218",
        False
    ),
    (
        "Allu Cinemas cookie preference",
        '{"mrs":["ALUC"]}',
        False
    ),
    (
        "General theatre booking link",
        "/cinemas/hyderabad/allu-cinemas-kokapet/buytickets/ALUC/20261218",
        False
    )
]

for name, html, expected in tests:
    actual = is_available_venue_any_date(html, cfg)
    assert actual == expected, f"{name}: expected {expected}, got {actual}"
    print(f"PASS: {name}")

print("All detector tests passed")
