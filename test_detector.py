from poller import is_available_venue_any_date

cfg = {"venue_code": "ALUC"}

# Shapes copied from the real page structure (IDs shortened).
CARD_WITH_SHOWS = (
    '{"type":"venue-card","additionalData":{"venueCode":"ALUC","seatLegendIds":["4"]},'
    '"analytics":{"event_name":"showtime_card_viewed","event_type":"impression",'
    '"venue_code":"ALUC"},"styleId":"venue-card-style","id":"ALUC"},'
    '{"type":"venue-card","additionalData":{"venueCode":"ACEV"}}'
)
CARD_NO_SHOWS = (
    '{"type":"venue-card","additionalData":{"venueCode":"ALUC"},"id":"ALUC"},'
    '{"type":"venue-card","additionalData":{"venueCode":"ACEV"},'
    '"analytics":{"event_name":"showtime_card_viewed"},"id":"ACEV"}'
)
OTHER_VENUE_ONLY = (
    '{"type":"venue-card","additionalData":{"venueCode":"ACEV"},'
    '"analytics":{"event_name":"showtime_card_viewed"},"id":"ACEV"}'
)

tests = [
    ("ALUC card with showtimes", CARD_WITH_SHOWS, True),
    ("ALUC card without showtimes (next card has them)", CARD_NO_SHOWS, False),
    ("Only another venue has showtimes", OTHER_VENUE_ONLY, False),
    ("Cookie preference only", '{"mrs":["ALUC"]}', False),
    ("Header theatre link only",
     '<a href="/cinemas/hyderabad/allu-cinemas-kokapet/buytickets/ALUC/20261217">', False),
    ("Empty page", "", False),
]

for name, html, expected in tests:
    actual = is_available_venue_any_date(html, cfg)
    assert actual == expected, f"{name}: expected {expected}, got {actual}"
    print(f"PASS: {name}")

print("All detector tests passed")
