import logging
import os
from pathlib import Path

from flask import Flask, jsonify, request


BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "alice_skill.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Для каждой пользовательской сессии храним оставшиеся подсказки.
session_storage = {}

AGREE_PHRASES = {
    "ладно",
    "куплю",
    "покупаю",
    "хорошо",
}


@app.get("/")
def healthcheck():
    return {
        "status": "ok",
        "message": "Alice skill webhook is running. Use POST /post",
    }


@app.post("/post")
def main():
    req = request.get_json(force=True, silent=True)
    logger.info("Request: %r", req)

    if not isinstance(req, dict):
        logger.error(
            "Invalid request body: expected JSON object. Headers=%r Raw=%r",
            dict(request.headers),
            request.get_data(as_text=True),
        )
        return jsonify(
            {
                "response": {
                    "text": "Ожидался JSON-запрос.",
                    "end_session": True,
                },
                "version": "1.0",
            }
        ), 400

    response = {
        "session": req["session"],
        "version": req["version"],
        "response": {
            "end_session": False,
        },
    }

    handle_dialog(req, response)
    logger.info("Response: %r", response)
    return jsonify(response)


def handle_dialog(req, res):
    user_id = req["session"]["user_id"]

    if req["session"]["new"]:
        session_storage[user_id] = {
            "suggests": [
                "Не хочу.",
                "Не буду.",
                "Отстань!",
            ]
        }
        res["response"]["text"] = "Привет! Купи слона!"
        res["response"]["buttons"] = get_suggests(user_id)
        return

    utterance = req["request"]["original_utterance"].strip().lower()

    if utterance in AGREE_PHRASES:
        res["response"]["text"] = "Слона можно найти на Яндекс.Маркете!"
        res["response"]["end_session"] = True
        return

    res["response"]["text"] = (
        f"Все говорят '{req['request']['original_utterance']}', а ты купи слона!"
    )
    res["response"]["buttons"] = get_suggests(user_id)


def get_suggests(user_id):
    session = session_storage.setdefault(
        user_id,
        {"suggests": ["Не хочу.", "Не буду.", "Отстань!"]},
    )

    suggests = [
        {"title": suggest, "hide": True}
        for suggest in session["suggests"][:2]
    ]

    session["suggests"] = session["suggests"][1:]
    session_storage[user_id] = session

    if len(suggests) < 2:
        suggests.append(
            {
                "title": "Ладно",
                "url": "https://market.yandex.ru/search?text=слон",
                "hide": True,
            }
        )

    return suggests


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
