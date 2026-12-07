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
# Negative test: Allu Cinemas showing a different movie
other_movie_page = """
<h1>Another Movie</h1>
<a href="/cinemas/hyderabad/allu-cinemas-kokapet/buytickets/ALUC/20261219">
Book Tickets
</a>
"""

result = is_available_venue_any_date(other_movie_page, cfg)

assert result is False, (
    "FALSE POSITIVE: Detector accepted an unrelated movie"
)

print("PASS: Unrelated movie ignored")
print("All detector tests passed")
