import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import poller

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
        "telegram_chat_id": "TEST_ONLY"
    }

    dates = poller.generate_booking_dates(cfg)
    assert len(dates) == 2

    sent = []

    def fake_fetch(date_cfg):
        if date_cfg["target_url"].endswith(dates[0]):
            return (
                '/cinemas/hyderabad/allu-cinemas-kokapet/'
                f'buytickets/ALUC/{dates[0]}'
            )
        return "No booking available"

    def fake_send(token, chat_id, message):
        sent.append(message)

    with patch.object(poller, "load_config", return_value=cfg), \
         patch.object(poller, "STATE_PATH", state_path), \
         patch.object(poller, "fetch", side_effect=fake_fetch), \
         patch.object(poller, "send_telegram", side_effect=fake_send):

        assert poller.main() == 0
        assert len(sent) == 1

        assert poller.main() == 0
        assert len(sent) == 1

    state = json.loads(state_path.read_text())
    assert state["available"] is True

print("PASS: Rolling dates")
print("PASS: Venue detection")
print("PASS: Telegram notification")
print("PASS: Duplicate prevention")
print("PASS: State persistence")
