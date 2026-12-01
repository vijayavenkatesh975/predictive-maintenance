"""Cross-platform launcher using Waitress, with --lan mode and terminal QR code."""
import argparse
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))


def get_lan_ip() -> str:
    """Detect this computer's local WiFi/LAN IP address without sending network traffic."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def print_qr(url: str) -> None:
    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.make(fit=True)
        print("\nScan this QR code with your phone camera:")
        qr.print_ascii(invert=True)
    except Exception as exc:
        print(f"(Could not display QR code: {exc})")


def main():
    parser = argparse.ArgumentParser(description="Start Machine Health Check server.")
    parser.add_argument("--lan", action="store_true", help="Allow phones/tablets on the same WiFi to connect (0.0.0.0).")
    parser.add_argument("--host", default=None, help="Override HOST environment variable.")
    parser.add_argument("--port", type=int, default=None, help="Override PORT environment variable.")
    args = parser.parse_args()

    host = args.host or ("0.0.0.0" if args.lan else os.environ.get("HOST", "127.0.0.1"))
    port = args.port or int(os.environ.get("PORT", "5000"))

    print("Starting Machine Health Check...")
    from app import app
    from waitress import serve

    local_url = f"http://localhost:{port}"
    print(f"\n  Open on this computer : {local_url}")

    if host == "0.0.0.0":
        lan_ip = get_lan_ip()
        phone_url = f"http://{lan_ip}:{port}"
        print(f"  Open on your phone    : {phone_url}")
        print("  (Make sure your phone is on the same WiFi and allow Python in any firewall prompt.)")
        print_qr(phone_url)

    print("\nKeep this window open while using the app. Press Ctrl+C to stop.\n")
    serve(app, host=host, port=port, threads=4)


if __name__ == "__main__":
    main()
