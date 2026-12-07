import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import poller

SHOWS_PAGE = (
    '{"type":"venue-card","additionalData":{"venueCode":"ALUC"},'
    '"analytics":{"event_name":"showtime_card_viewed"},"id":"ALUC"}'
)


def run():
    with tempfile.TemporaryDirectory() as directory:
        state_path = Path(directory) / "state.json"
        cfg = {
            "detector": "venue_any_date",
            "movie": "Dune: Part Three",
            "venue_code": "ALUC",
            "venue_label": "ALLU Cinemas: Kokapet",
            "days_ahead": 2,
            "url_template": "https://example.com/{date}",
            "telegram_bot_token": "TEST_ONLY",
            "telegram_chat_id": "TEST_ONLY",
        }

        dates = poller.generate_booking_dates(cfg)
        assert len(dates) == 2

        sent = []
        page = {"html": "No shows yet"}

        def fake_fetch(date_cfg):
            return page["html"]

        def fake_send(token, chat_id, message):
            sent.append(message)

        with patch.object(poller, "load_config", return_value=cfg), \
             patch.object(poller, "STATE_PATH", state_path), \
             patch.object(poller, "fetch", side_effect=fake_fetch), \
             patch.object(poller, "send_telegram", side_effect=fake_send):

            # 1. Not available: no alert
            assert poller.main() == 0
            assert len(sent) == 0

            # 2. Becomes available: exactly one alert
            page["html"] = SHOWS_PAGE
            assert poller.main() == 0
            assert len(sent) == 1
            assert "Dune: Part Three" in sent[0]
            assert "ALLU Cinemas" in sent[0]

            # 3. Still available: no duplicate
            assert poller.main() == 0
            assert len(sent) == 1

        state = json.loads(state_path.read_text(encoding="utf-8"))
        assert state["available"] is True

    print("PASS: Rolling dates")
    print("PASS: No alert while unavailable")
    print("PASS: One alert on transition")
    print("PASS: No duplicate alerts")
    print("PASS: State persistence")
    print("All integration tests passed")


if __name__ == "__main__":
    run()
