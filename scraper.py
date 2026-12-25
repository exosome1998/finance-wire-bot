import os
import re
import json
import time
import requests

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK"]
STATE_FILE = "state.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
}

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"sina": 0, "eastmoney": ""}

def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)

def send_discord(source, timestamp_str, text):
    clean_text = re.sub(r"<[^>]+>", "", text).strip()
    if not clean_text:
        return
    message = f"**[{source} | {timestamp_str}]** {clean_text}"[:1990]
    requests.post(WEBHOOK_URL, json={"content": message}, timeout=10)
    time.sleep(1.2)

def fetch_sina():
    host = ".".join(["zhibo", "sina", "com", "cn"])
    url = f"https://{host}/api/zhibo/feed"
    params = {
        "page": "1",
        "page_size": "15",
        "zhibo_id": "152",
        "tag_id": "0",
        "dire": "f",
        "dpc": "1"
    }
    headers = {**HEADERS, "Referer": f"https://{host}/7x24/"}
    try:
        res = requests.get(url, params=params, headers=headers, timeout=10)
        data = res.json()
        return data.get("result", {}).get("data", {}).get("feed", {}).get("list", [])
    except Exception as e:
        print(f"Sina fetch error: {e}")
        return []

def fetch_eastmoney():
    host = ".".join(["np-weblist", "eastmoney", "com"])
    url = f"https://{host}/comm/web/getFastNewsList"
    referer_host = ".".join(["kuaixun", "eastmoney", "com"])
    params = {
        "client": "web",
        "biz": "web_724",
        "fastColumn": "102",
        "sortEnd": "",
        "pageSize": "15",
        "req_trace": str(int(time.time() * 1000))
    }
    headers = {**HEADERS, "Referer": f"https://{referer_host}/"}
    try:
        res = requests.get(url, params=params, headers=headers, timeout=10)
        raw = res.text.strip()
        if "(" in raw and raw.endswith(")"):
            raw = raw[raw.find("(") + 1 : -1]
        data = json.loads(raw)
        return data.get("data", {}).get("fastNewsList", [])
    except Exception as e:
        print(f"Eastmoney fetch error: {e}")
        return []

def main():
    state = load_state()

    # --- 1. Sina Finance (新浪财经) ---
    sina_items = fetch_sina()
    if sina_items:
        last_sina = int(state.get("sina", 0))
        if last_sina == 0:
            latest = sina_items[0]
            send_discord("新浪财经", latest.get("update_time", ""), latest.get("rich_text", ""))
            state["sina"] = int(latest["id"])
        else:
            new_sina = [i for i in sina_items if int(i["id"]) > last_sina]
            for item in reversed(new_sina):
                send_discord("新浪财经", item.get("update_time", ""), item.get("rich_text", ""))
                state["sina"] = int(item["id"])

    # --- 2. Eastmoney (东方财富) ---
    em_items = fetch_eastmoney()
    if em_items:
        last_em = str(state.get("eastmoney", ""))
        if not last_em:
            latest = em_items[0]
            content = f"【{latest.get('title', '')}】{latest.get('summary', '')}" if latest.get("title") else latest.get("summary", "")
            send_discord("东方财富", latest.get("showTime", ""), content)
            state["eastmoney"] = str(latest.get("code", ""))
        else:
            new_em = []
            for item in em_items:
                if str(item.get("code", "")) == last_em:
                    break
                new_em.append(item)
            for item in reversed(new_em):
                content = f"【{item.get('title', '')}】{item.get('summary', '')}" if item.get("title") else item.get("summary", "")
                send_discord("东方财富", item.get("showTime", ""), content)
                state["eastmoney"] = str(item.get("code", ""))

    save_state(state)

if __name__ == "__main__":
    main()
