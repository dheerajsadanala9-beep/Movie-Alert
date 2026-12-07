from poller import is_available_venue_any_date

cfg = {"venue_code": "ALUC"}

tests = [
    (
        "Target venue present",
        '/cinemas/hyderabad/allu-cinemas-kokapet/buytickets/ALUC/20261219',
        True
    ),
    (
        "Different venue",
        '/cinemas/hyderabad/other-cinema/buytickets/OTHER/20261219',
        False
    ),
    (
        "Target venue without booking link",
        'ALLU Cinemas: Kokapet - Coming Soon',
        False
    ),
]

for name, html, expected in tests:
    actual = is_available_venue_any_date(html, cfg)
    assert actual == expected, f"{name}: expected {expected}, got {actual}"
    print(f"PASS: {name}")

print("All detector tests passed")
