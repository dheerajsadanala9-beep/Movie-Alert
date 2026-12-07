import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import poller


def test_complete_watcher():
    with tempfile.TemporaryDirectory() as directory:
        state_path = Path(directory) / "state.json"

        cfg = {
            "detector": "venue_any_date",
            "movie": "Dune: Part Three",
            "booking_movie_id": "ET00526402",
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
            date = date_cfg["target_url"].rsplit("/", 1)[-1]

            if date == datesreturn (
                    "/movies/hyderabad/seat-layout/"
                    f"ET00526402/ALUC/7518/{date}"
                )

            return "No booking available"

        def fake_send(token, chat_id, message):
            sent.append(message)

        with (
            patch.object(poller, "load_config", return_value=cfg),
            patch.object(poller, "STATE_PATH", state_path),
            patch.object(poller, "fetch", side_effect=fake_fetch),
            patch.object(poller, "send_telegram", side_effect=fake_send)
        ):
            # First execution: availability detected
            assert poller.main() == 0
            assert len(sent) == 1

            # Verify notification contents
            assert "Dune: Part Three" in sent[0]
            assert "ALLU Cinemas" in sent[0]
            assert dates[0] in sent[0]

            # Second execution: no duplicate notification
            assert poller.main() == 0
            assert len(sent) == 1

        # Verify saved availability state
        state = json.loads(
            state_path.read_text(encoding="utf-8")
        )

        assert state["available"] is True

    print("PASS: Rolling dates")
    print("PASS: Movie-specific venue detection")
    print("PASS: Telegram notification formatting")
    print("PASS: Duplicate prevention")
    print("PASS: State persistence")
    print("All integration tests passed")


if __name__ == "__main__":
    test_complete_watcher()
