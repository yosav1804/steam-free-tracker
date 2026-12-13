import html
import json
import os
import sys
import time
import urllib.request

SEEN_FILE = 'seen_games.json'
API_URL = 'https://www.gamerpower.com/api/giveaways?platform=steam&type=game'


def get_config():
    token = os.environ.get('BOT_TOKEN', '').strip()
    chat_id_raw = os.environ.get('CHAT_ID', '').strip()
    if not token or not chat_id_raw:
        raise RuntimeError("Не заданы переменные окружения BOT_TOKEN и/или CHAT_ID")
    return token, int(chat_id_raw), f"https://api.telegram.org/bot{token}"


def http_get_json(url: str, timeout: int = 20):
    req = urllib.request.Request(
        url,
        headers={'User-Agent': 'Mozilla/5.0 (SteamFreeTracker/1.0)'}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def http_post_json(url: str, payload: dict, timeout: int = 20):
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            'Content-Type': 'application/json',
            'User-Agent': 'Mozilla/5.0 (SteamFreeTracker/1.0)',
        },
        method='POST'
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def load_seen():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    return set(data)
        except Exception:
            return set()
    return set()


def save_seen(seen_set):
    with open(SEEN_FILE, 'w', encoding='utf-8') as f:
        json.dump(sorted(seen_set, key=str), f, ensure_ascii=False, indent=2)


def fetch_giveaways():
    try:
        data = http_get_json(API_URL)
        return data if isinstance(data, list) else []
    except Exception as e:
        print(f"Ошибка запроса к API: {e}")
        return []


def tg_send_message(tg_api: str, chat_id: int, text: str, reply_markup: dict | None = None):
    payload = {
        'chat_id': chat_id,
        'text': text,
        'parse_mode': 'HTML',
        'disable_web_page_preview': False,
    }
    if reply_markup:
        payload['reply_markup'] = reply_markup
    try:
        http_post_json(f"{tg_api}/sendMessage", payload)
    except Exception as e:
        print(f"Ошибка sendMessage: {e}")


def tg_send_photo(tg_api: str, chat_id: int, photo: str, caption: str, reply_markup: dict | None = None):
    payload = {
        'chat_id': chat_id,
        'photo': photo,
        'caption': caption,
        'parse_mode': 'HTML',
    }
    if reply_markup:
        payload['reply_markup'] = reply_markup
    try:
        http_post_json(f"{tg_api}/sendPhoto", payload)
    except Exception:
        tg_send_message(tg_api, chat_id, caption, reply_markup)


def send_game_card(tg_api: str, chat_id: int, game: dict, is_new: bool = True):
    title = html.escape(str(game.get('title', 'Без названия')))
    worth = html.escape(str(game.get('worth', 'N/A')))
    raw_desc = str(game.get('description', ''))
    desc = html.escape(raw_desc[:200] + ('...' if len(raw_desc) > 200 else ''))
    url = str(game.get('open_giveaway_url', '') or '')
    image = str(game.get('image', '') or '')
    end_date = html.escape(str(game.get('end_date', 'Не указано')))

    badge = "🔥 <b>НОВАЯ РАЗДАЧА В STEAM!</b>\n\n" if is_new else "🎁 <b>Актуальная раздача:</b>\n\n"
    caption = (
        f"{badge}"
        f"🎮 <b>{title}</b>\n"
        f"💰 Обычная цена: <s>{worth}</s> -> <b>БЕСПЛАТНО</b>\n"
        f"⏳ До: <code>{end_date}</code>\n\n"
        f"<i>{desc}</i>"
    )

    kb = {'inline_keyboard': [[{'text': '🔗 Забрать в Steam', 'url': url}]]} if url.startswith('http') else None

    if image.startswith('http'):
        tg_send_photo(tg_api, chat_id, image, caption, kb)
    else:
        tg_send_message(tg_api, chat_id, caption, kb)


def run_once(show_all: bool = False):
    _, chat_id, tg_api = get_config()
    seen = set() if show_all else load_seen()
    games = fetch_giveaways()
    sent_count = 0

    for game in games:
        gid = game.get('id')
        if not gid:
            continue
        if show_all or gid not in seen:
            send_game_card(tg_api, chat_id, game, is_new=not show_all)
            sent_count += 1
            time.sleep(1.5)
            if not show_all:
                seen.add(gid)

    if not show_all:
        save_seen(seen)

    print(f"✅ Готово. Отправлено карточек: {sent_count}")
    if sent_count == 0:
        tg_send_message(tg_api, chat_id, 'Steam Free Tracker: новых бесплатных раздач пока нет.', None)


if __name__ == '__main__':
    all_flag = '--all' in sys.argv
    run_once(show_all=all_flag)
