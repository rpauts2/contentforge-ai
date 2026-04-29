"""One-time browser login helper for browser-automation publishers.

Usage:
    python -m app.scripts.browser_login <platform>

Where ``<platform>`` is one of: ``boosty``, ``kwork``, ``advego_store``.

The script opens a real Chromium window, navigates to the platform's
login page, and waits for you to log in interactively (including 2FA /
CAPTCHA if any). Once you're logged in, press Enter in the terminal to
save the browser storage state to disk — subsequent publishes reuse it
without seeing a login form.

Sessions typically survive anywhere from a week to a few months before
the site forces a re-login. Run this script again when a publisher
starts returning auth errors.
"""

from __future__ import annotations

import sys
from pathlib import Path

from app.core.config import settings

_LOGIN_URLS: dict[str, str] = {
    "boosty": "https://boosty.to/",
    "kwork": "https://kwork.ru/login",
    "advego_store": "https://advego.com/do/login.php",
    "etxt_store": "https://www.etxt.ru/Autorize/",
    "textbroker": "https://www.textbroker.com/authors",
    "iwriter": "https://www.iwriter.com/writer-login",
    "flru": "https://www.fl.ru/users/login.xml",
    "creativemarket": "https://creativemarket.com/users/sign_in",
}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in _LOGIN_URLS:
        print(
            f"Usage: python -m app.scripts.browser_login <platform>\n"
            f"  platform is one of: {', '.join(sorted(_LOGIN_URLS))}"
        )
        return 2

    platform = sys.argv[1]
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "playwright not installed. Install extras:\n"
            "  pip install -e '.[browser]'\n"
            "  playwright install chromium"
        )
        return 3

    state_dir = Path(settings.browser_state_dir).expanduser()
    state_dir.mkdir(parents=True, exist_ok=True)
    state_path = state_dir / f"{platform}.json"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # always headed for manual login
        ctx = browser.new_context(locale="ru-RU")
        page = ctx.new_page()
        page.goto(_LOGIN_URLS[platform])
        print(f"\n===> Log into {platform} in the opened window.")
        print("===> When you're done, come back here and press Enter.\n")
        input()
        ctx.storage_state(path=str(state_path))
        print(f"Saved session to {state_path}")
        browser.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
