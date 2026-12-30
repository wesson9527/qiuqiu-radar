"""Look up your private chat or explicitly send a test. No secrets in argv."""
import argparse
import getpass
import json
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument("--test", action="store_true", help="Send a test to the selected private chat")
args = parser.parse_args()
token = getpass.getpass("Bot token (hidden): ").strip()
if not token or any(x in token for x in "/?#"):
    raise SystemExit("Invalid token")


def call(method, **body):
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/" + method,
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as f:
            return json.load(f)["result"]
    except Exception:
        raise SystemExit("Telegram request failed. Check token, network, webhook and chat ID.") from None


if args.test:
    chat = input("Private chat ID: ").strip()
    if not chat.isdigit() or call("getChat", chat_id=chat)["type"] != "private":
        raise SystemExit("Private chats only")
    if input("Send one test? [y/N] ").lower() == "y":
        call("sendMessage", chat_id=chat, text="球球雷达 · Telegram 测试成功")
        print("OK")
else:
    chats = {}
    for update in call("getUpdates", timeout=0):
        chat = update.get("message", {}).get("chat", {})
        if chat.get("type") == "private":
            chats[chat["id"]] = chat.get("username") or chat.get("first_name")
    print(chats or "Send /start to your bot and retry.")
