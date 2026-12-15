"""Try the ImmD session for real, from this machine: ticket -> captcha -> application number (HK-A3).

    python scripts/hk_probe.py [--image captcha.jpg]

Opens the captcha image (also saved to --image), asks for the code, validates it, takes
trn / altTrn, then releases the ticket. Uploads nothing and saves no application.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hk.immd_client import ImmdClient, ImmdError  # noqa: E402


def step(name: str, fn):
    t0 = time.time()
    result = fn()
    print(f"  ok  {name:<16} {time.time() - t0:5.2f}s")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", type=Path, default=Path(tempfile.gettempdir()) / "hk_captcha.jpg")
    parser.add_argument("--tries", type=int, default=3)
    args = parser.parse_args(argv)

    client = ImmdClient()
    try:
        ticket = step("ticket", client.open_ticket)
        print(f"      ticketId = {ticket[:12]}…")
        step("renewTicket", client.renew_ticket)
        captcha_id = step("captcha", client.new_captcha)
        image = step("captchaImage", lambda: client.captcha_image(captcha_id))
        for attempt in range(1, args.tries + 1):
            args.image.write_bytes(image)
            print(f"      captcha image: {args.image}")
            if hasattr(os, "startfile"):
                os.startfile(args.image)  # noqa: S606 - local file the script just wrote
            code = input("      Gõ mã captcha: ").strip()
            if step("captchaValidate", lambda: client.validate_captcha(captcha_id, code)):
                break
            print(f"      sai mã ({attempt}/{args.tries})")
            if attempt == args.tries:
                return 1
            image = step("captchaImage", lambda: client.captcha_image(captcha_id, reload=True))
        trn, alt_trn = step("trn", client.new_trn)
        print(f"      trn = {trn}, altTrn = {alt_trn}")
        print("KẾT QUẢ: mở phiên khai được từ máy này.")
        return 0
    except ImmdError as exc:
        print(f"LỖI ở bước {exc.step}: {exc.message}")
        return 2
    finally:
        try:
            client.release_ticket()
            print("  ok  releaseTicket")
        except ImmdError as exc:
            print(f"  (không trả được ticket: {exc.message})")


if __name__ == "__main__":
    sys.exit(main())
