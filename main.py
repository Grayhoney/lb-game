import asyncio
import random
import sqlite3
import time
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
DB_PATH = BASE_DIR / "records.db"

# ==================== 角色数据（v3.1） ====================
CHARACTERS = {
    "来谷唯湖":          {"atk": 15, "def": 6,  "spd": 9,  "eva": 2, "crit": 4, "q": "lai_q.jpg",      "full": "lai_full.jpg"},
    "枣铃":              {"atk": 13, "def": 7,  "spd": 10, "eva": 4, "crit": 2, "q": "rin_q.jpg",      "full": "rin_full.jpg"},
    "能美·库特莉亚芙卡": {"atk": 8,  "def": 5,  "spd": 9,  "eva": 3, "crit": 2, "q": "kud_q.jpg",      "full": "kud_full.jpg"},
    "神北小毬":          {"atk": 8,  "def": 7,  "spd": 6,  "eva": 3, "crit": 2, "q": "komari_q.jpg",   "full": "komari_full.jpg"},
    "三枝叶留佳":        {"atk": 10, "def": 6,  "spd": 8,  "eva": 3, "crit": 2, "q": "futaki_q.jpg",   "full": "futaki_full.jpg"},
    "西园美鱼":          {"atk": 9,  "def": 4,  "spd": 7,  "eva": 3, "crit": 3, "q": "mio_q.jpg",      "full": "mio_full.jpg"},
    "笹濑川佐佐美":      {"atk": 14, "def": 8,  "spd": 7,  "eva": 2, "crit": 3, "q": "sasami_q.jpg",   "full": "sasami_full.jpg"},
    "二木佳奈多":        {"atk": 9,  "def": 10, "spd": 6,  "eva": 1, "crit": 2, "q": "kanata_q.jpg",   "full": "kanata_full.jpg"},
    "朱鹭户沙耶":        {"atk": 15, "def": 5,  "spd": 9,  "eva": 3, "crit": 4, "q": "saya_q.jpg",     "full": "saya_full.jpg"},
    "直枝理树":          {"atk": 9,  "def": 7,  "spd": 7,  "eva": 2, "crit": 2, "q": "riki_q.jpg",     "full": "riki_full.jpg"},
    "枣恭介":            {"atk": 12, "def": 9,  "spd": 8,  "eva": 2, "crit": 3, "q": "kyousuke_q.jpg", "full": "kyousuke_full.jpg"},
    "井之原真人":        {"atk": 13, "def": 12, "spd": 6,  "eva": 0, "crit": 1, "q": "masato_q.jpg",   "full": "masato_full.jpg"},
    "宫泽谦吾":          {"atk": 14, "def": 10, "spd": 7,  "eva": 1, "crit": 2, "q": "kengo_q.jpg",    "full": "kengo_full.jpg"},
}

# ==================== 道具数据（v3.1对称克制） ====================
ITEMS = [
    {"name": "Pocky 饼干",           "atk": 14, "counter": "佐佐美吃剩的可颂", "spd": 7,  "eva": 1, "crit": 2},
    {"name": "饭团",                 "atk": 16, "counter": "宿舍枕头",       "spd": 6,  "eva": 0, "crit": 1},
    {"name": "甜甜圈",               "atk": 13, "counter": "棒球手套",       "spd": 6,  "eva": 1, "crit": 2},
    {"name": "棒棒糖",               "atk": 12, "counter": "橡皮",           "spd": 7,  "eva": 1, "crit": 3},
    {"name": "鼓（叶留佳的铃鼓）",     "atk": 18, "counter": "直尺",           "spd": 4,  "eva": 0, "crit": 2},
    {"name": "剑道护手",             "atk": 20, "counter": "铅笔",           "spd": 3,  "eva": 0, "crit": 4},
    {"name": "旧硬币",               "atk": 15, "counter": "折纸",           "spd": 9,  "eva": 2, "crit": 2},
    {"name": "海带小零食",           "atk": 11, "counter": "便签纸",         "spd": 7,  "eva": 1, "crit": 1},
    {"name": "佐佐美吃剩的可颂",     "atk": 17, "counter": "黑板擦",         "spd": 6,  "eva": 1, "crit": 2},
    {"name": "情书",                 "atk": 9,  "counter": "鼓（叶留佳的铃鼓）", "spd": 10, "eva": 2, "crit": 3, "effect": "love_letter"},
    {"name": "直尺",                 "atk": 16, "counter": "剑道竹刀",       "spd": 5,  "eva": 0, "crit": 2},
    {"name": "橡皮",                 "atk": 13, "counter": "美鱼的漫画书",   "spd": 8,  "eva": 2, "crit": 2},
    {"name": "粉笔",                 "atk": 15, "counter": "书签",           "spd": 7,  "eva": 1, "crit": 2},
    {"name": "铅笔",                 "atk": 14, "counter": "甜甜圈",         "spd": 8,  "eva": 1, "crit": 3},
    {"name": "玻璃弹珠",             "atk": 17, "counter": "Pocky 饼干",     "spd": 9,  "eva": 3, "crit": 2},
    {"name": "折纸",                 "atk": 12, "counter": "棒棒糖",         "spd": 8,  "eva": 2, "crit": 1},
    {"name": "便签纸",               "atk": 10, "counter": "猫铃铛",         "spd": 10, "eva": 3, "crit": 1},
    {"name": "书签",                 "atk": 11, "counter": "旧硬币",         "spd": 9,  "eva": 2, "crit": 1},
    {"name": "刺绣徽章",             "atk": 18, "counter": "食堂咖喱饭",     "spd": 7,  "eva": 1, "crit": 3},
    {"name": "模拟木刀",             "atk": 21, "counter": "刺绣徽章",       "spd": 2,  "eva": 0, "crit": 4},
    {"name": "棒球",                 "atk": 19, "counter": "剑道护手",       "spd": 6,  "eva": 1, "crit": 3},
    {"name": "棒球手套",             "atk": 18, "counter": "棒球",           "spd": 4,  "eva": 0, "crit": 2},
    {"name": "食堂咖喱饭",           "atk": 17, "counter": "饭团",           "spd": 5,  "eva": 0, "crit": 1},
    {"name": "美鱼的漫画书",         "atk": 13, "counter": "情书",           "spd": 5,  "eva": 1, "crit": 2},
    {"name": "剑道竹刀",             "atk": 20, "counter": "模拟木刀",       "spd": 3,  "eva": 0, "crit": 4},
    {"name": "宿舍枕头",             "atk": 14, "counter": "来谷的小提琴",   "spd": 4,  "eva": 1, "crit": 1},
    {"name": "来谷的小提琴",         "atk": 18, "counter": "猫粮",           "spd": 2,  "eva": 0, "crit": 4},
    {"name": "黑板擦",               "atk": 15, "counter": "粉笔",           "spd": 5,  "eva": 1, "crit": 2},
    {"name": "猫粮",                 "atk": 12, "counter": "海带小零食",     "spd": 7,  "eva": 1, "crit": 1},
    {"name": "猫铃铛",               "atk": 13, "counter": "玻璃弹珠",       "spd": 10, "eva": 3, "crit": 2},
]
ITEM_MAP = {it["name"]: it for it in ITEMS}

# ==================== 角色对位（单向15组） ====================
COUNTER_EFFECTS = {
    "来谷唯湖": {
        "能美·库特莉亚芙卡": {"msg": "来谷：库特真是太可爱了……", "atk_pct": 10, "crit_pp": 3},
        "神北小毬": {"msg": "来谷：小毬也很可爱呢。", "crit_pp": 3, "eva_pp": 2},
    },
    "枣铃": {
        "笹濑川佐佐美": {"msg": "铃：这只猫，我来对付！", "spd": 2, "eva_pp": 3},
    },
    "能美·库特莉亚芙卡": {
        "神北小毬": {"msg": "库特：小毬，俄国数学不是这样用的……", "atk_pct": 8, "crit_pp": 2},
    },
    "神北小毬": {
        "三枝叶留佳": {"msg": "小毬：诶嘿嘿，叶留佳又在恶作剧～", "eva_pp": 4, "def": 1},
    },
    "三枝叶留佳": {
        "二木佳奈多": {"msg": "叶留佳：姐姐大人，今天闹个痛快！", "atk_pct": 10, "spd": 1},
    },
    "西园美鱼": {
        "直枝理树": {"msg": "美鱼：理树君的行动，我已记录完毕。", "crit_pp": 4, "eva_pp": 2},
    },
    "笹濑川佐佐美": {
        "枣铃": {"msg": "佐佐美：枣铃！今天一定打趴你！", "atk_pct": 10, "crit_pp": 2},
    },
    "二木佳奈多": {
        "三枝叶留佳": {"msg": "佳奈多：违反风纪要受罚。", "def": 2, "atk_pct": 8},
    },
    "朱鹭户沙耶": {
        "直枝理树": {"msg": "沙耶：任务开始，目标直枝理树。", "atk_pct": 10, "crit_pp": 3},
    },
    "直枝理树": {
        "枣恭介": {"msg": "理树：恭介哥，我也能战斗的！", "eva_pp": 3, "atk_pct": 8},
    },
    "枣恭介": {
        "井之原真人": {"msg": "恭介：真人，按计划冲上去！", "atk_pct": 8, "def": 2},
        "直枝理树": {"msg": "恭介：理树，交给我吧。", "def": 2, "eva_pp": 2},
    },
    "井之原真人": {
        "宫泽谦吾": {"msg": "真人：谦吾！来比谁的力气大！", "atk_pct": 8, "def": 2},
    },
    "宫泽谦吾": {
        "井之原真人": {"msg": "谦吾：真人，接我一刀。", "crit_pp": 3, "atk_pct": 10},
    },
}

# ==================== 道具专属（13组） ====================
ITEM_EFFECTS = {
    "宫泽谦吾": (["模拟木刀", "剑道竹刀", "剑道护手"], {"msg": "谦吾：剑道之魂，燃起来了。", "atk_pct": 12, "crit_pp": 4}),
    "神北小毬": (["Pocky 饼干", "甜甜圈", "棒棒糖"], {"msg": "小毬：甜食就是动力！", "eva_pp": 4, "crit_pp": 2}),
    "西园美鱼": (["美鱼的漫画书", "情书"], {"msg": "美鱼：书中的知识会化为力量。", "atk_pct": 8, "eva_pp": 2, "mio_love": True}),
    "枣铃": (["猫粮", "猫铃铛"], {"msg": "铃：猫的东西……才不是给我的呢。", "spd": 2, "eva_pp": 3}),
    "笹濑川佐佐美": (["猫粮", "猫铃铛"], {"msg": "佐佐美：哼，本小姐才不需要……不过收下了。", "atk_pct": 10, "crit_pp": 2}),
    "来谷唯湖": (["来谷的小提琴"], {"msg": "来谷：就让我用小提琴伴奏吧。", "atk_pct": 10, "crit_pp": 4}),
    "三枝叶留佳": (["鼓（叶留佳的铃鼓）", "便签纸"], {"msg": "叶留佳：铃鼓可是拿手好戏！", "spd": 2, "eva_pp": 3}),
    "井之原真人": (["食堂咖喱饭", "宿舍枕头"], {"msg": "真人：吃饱了才有力气！", "def": 3}),
    "二木佳奈多": (["直尺", "粉笔", "黑板擦"], {"msg": "佳奈多：违规者，接受处罚。", "def": 2, "atk_pct": 8}),
    "朱鹭户沙耶": (["情书", "旧硬币", "剑道护手"], {"msg": "沙耶：暗杀准备完成。", "atk_pct": 10, "crit_pp": 4}),
    "枣恭介": (["棒球", "棒球手套"], {"msg": "恭介：Little Busters 的棒球魂！", "atk_pct": 10, "def": 1}),
    "直枝理树": (["棒球", "棒球手套"], {"msg": "理树：我也能投出好球！", "atk_pct": 8, "eva_pp": 3}),
    "能美·库特莉亚芙卡": (["铅笔", "直尺"], {"msg": "库特：根据计算，此武器胜率最高。", "atk_pct": 8, "crit_pp": 3}),
}

INITIAL_HP = 100
ATTACK_INTERVAL = 1.5
VOTE_SECONDS = 15
PLAYER_TIMEOUT = 12
FINISHED_RESET_SECONDS = 8

# ==================== 数据库 ====================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS players (
            player_id TEXT PRIMARY KEY,
            name TEXT,
            wins INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def add_win(player_id: str, name: str):
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT wins FROM players WHERE player_id=?", (player_id,)).fetchone()
    if row is None:
        conn.execute("INSERT INTO players(player_id, name, wins) VALUES (?,?,1)", (player_id, name))
    else:
        conn.execute("UPDATE players SET wins=wins+1, name=? WHERE player_id=?", (name, player_id))
    conn.commit()
    conn.close()

def get_ranking():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT name, SUM(wins) AS total_wins FROM players GROUP BY name ORDER BY total_wins DESC, MIN(rowid) ASC"
    ).fetchall()
    conn.close()
    return [{"name": r[0], "wins": r[1]} for r in rows]

# ==================== 房间状态 ====================
room = {
    "phase": "idle",
    "fighters": [],
    "spectators": {},
    "votes": {},
    "vote_end": 0,
    "battle": None,
    "log": [],
    "next_attack_time": 0,
    "finished_at": 0,
    "winner": None,
}

def start_voting():
    room["phase"] = "voting"
    room["votes"] = {}
    room["vote_end"] = time.time() + VOTE_SECONDS
    room["log"] = ["🗳️ 观众投票选武器开始！15秒倒计时..."]

def pick_top_two_items(votes):
    if not votes:
        return random.sample(ITEMS, 2)
    counts = Counter(votes.values())
    tiers = defaultdict(list)
    for name, cnt in counts.items():
        tiers[cnt].append(name)
    chosen = []
    for cnt in sorted(tiers.keys(), reverse=True):
        candidates = tiers[cnt][:]
        random.shuffle(candidates)
        for c in candidates:
            if len(chosen) < 2:
                chosen.append(ITEM_MAP[c])
        if len(chosen) >= 2:
            break
    if len(chosen) < 2:
        remaining = [it for it in ITEMS if it["name"] not in {x["name"] for x in chosen}]
        random.shuffle(remaining)
        while len(chosen) < 2 and remaining:
            chosen.append(remaining.pop())
    return chosen[:2]

def get_counter_multiplier(attacker_item, defender_item):
    if attacker_item["counter"] == defender_item["name"]:
        return 1.5
    if defender_item["counter"] == attacker_item["name"]:
        return 0.75
    return 1.0

def calc_mods(char_name, item_name, opp_char_name):
    mods = {"atk_pct": 0, "crit_pp": 0, "eva_pp": 0, "def": 0, "spd": 0, "msgs": [], "mio_love": False}
    ce = COUNTER_EFFECTS.get(char_name, {}).get(opp_char_name)
    if ce:
        mods["atk_pct"] += ce.get("atk_pct", 0)
        mods["crit_pp"] += ce.get("crit_pp", 0)
        mods["eva_pp"] += ce.get("eva_pp", 0)
        mods["def"] += ce.get("def", 0)
        mods["spd"] += ce.get("spd", 0)
        mods["msgs"].append(ce["msg"])
    ie = ITEM_EFFECTS.get(char_name)
    if ie and item_name in ie[0]:
        eff = ie[1]
        mods["atk_pct"] += eff.get("atk_pct", 0)
        mods["crit_pp"] += eff.get("crit_pp", 0)
        mods["eva_pp"] += eff.get("eva_pp", 0)
        mods["def"] += eff.get("def", 0)
        mods["spd"] += eff.get("spd", 0)
        if eff.get("mio_love"):
            mods["mio_love"] = True
        mods["msgs"].append(eff["msg"])
    mods["atk_pct"] = min(20, mods["atk_pct"])
    mods["crit_pp"] = min(6, mods["crit_pp"])
    mods["eva_pp"] = min(6, mods["eva_pp"])
    mods["def"] = min(3, mods["def"])
    mods["spd"] = min(3, mods["spd"])
    return mods

def decide_first(p0, p1):
    c0, i0, m0 = CHARACTERS[p0["char"]], ITEM_MAP[p0["item"]], p0["mods"]
    c1, i1, m1 = CHARACTERS[p1["char"]], ITEM_MAP[p1["item"]], p1["mods"]
    s0 = c0["spd"] + i0["spd"] + m0["spd"]
    s1 = c1["spd"] + i1["spd"] + m1["spd"]
    if s0 != s1:
        return 0 if s0 > s1 else 1
    cs0 = c0["spd"] + m0["spd"]
    cs1 = c1["spd"] + m1["spd"]
    if cs0 != cs1:
        return 0 if cs0 > cs1 else 1
    return random.choice([0, 1])

def begin_battle():
    chosen_items = pick_top_two_items(room["votes"])
    random.shuffle(chosen_items)
    f0, f1 = room["fighters"][0], room["fighters"][1]
    item0, item1 = chosen_items[0]["name"], chosen_items[1]["name"]

    p0 = {"id": f0["id"], "name": f0["name"], "char": f0["char"], "item": item0, "hp": INITIAL_HP, "debuffed": False, "debuff_25": False}
    p1 = {"id": f1["id"], "name": f1["name"], "char": f1["char"], "item": item1, "hp": INITIAL_HP, "debuffed": False, "debuff_25": False}

    p0["mods"] = calc_mods(p0["char"], p0["item"], p1["char"])
    p1["mods"] = calc_mods(p1["char"], p1["item"], p0["char"])

    first = decide_first(p0, p1)
    room["battle"] = {"players": [p0, p1], "first": first, "turn_step": 0, "round": 1}
    room["phase"] = "fighting"
    room["next_attack_time"] = time.time() + 1.0

    logs = [f"⚔️ 对战开始：{p0['name']}({p0['char']})【{item0}】 VS {p1['name']}({p1['char']})【{item1}】"]
    for p in (p0, p1):
        for m in p["mods"]["msgs"]:
            logs.append(f"✨ {p['name']}触发：{m}")
    logs.append(f"⚡ 先手：{room['battle']['players'][first]['name']}")
    room["log"] = logs

def do_one_attack():
    b = room["battle"]
    if not b:
        return
    first = b["first"]
    step = b["turn_step"]
    attacker_idx = first if step == 0 else 1 - first
    defender_idx = 1 - attacker_idx
    atk = b["players"][attacker_idx]
    dfd = b["players"][defender_idx]

    atk_char = CHARACTERS[atk["char"]]
    dfd_char = CHARACTERS[dfd["char"]]
    atk_item = ITEM_MAP[atk["item"]]
    dfd_item = ITEM_MAP[dfd["item"]]

    eva_rate = dfd_char["eva"] + dfd_item["eva"] + dfd["mods"]["eva_pp"]
    if random.random() * 100 < eva_rate:
        room["log"].append(
            f"第{b['round']}回合：{atk['name']}({atk['char']})用【{atk_item['name']}】攻击 "
            f"{dfd['name']}({dfd['char']}) —— 💨 被闪避了！"
        )
        if step == 0:
            b["turn_step"] = 1
        else:
            b["turn_step"] = 0
            b["round"] += 1
        room["next_attack_time"] = time.time() + ATTACK_INTERVAL
        return

    crit_rate = atk_char["crit"] + atk_item["crit"] + atk["mods"]["crit_pp"]
    is_crit = random.random() * 100 < crit_rate

    base = (atk_char["atk"] + atk_item["atk"]) * (1 + atk["mods"]["atk_pct"] / 100)
    if atk["debuffed"]:
        base *= 0.75 if atk["debuff_25"] else 0.80

    crit_mult = 1.5 if is_crit else 1.0
    counter_mult = get_counter_multiplier(atk_item, dfd_item)
    def_val = dfd_char["def"] + dfd["mods"]["def"]
    def_factor = 1 - def_val / 30
    dmg = max(1, round(base * crit_mult * counter_mult * def_factor))
    dfd["hp"] = max(0, dfd["hp"] - dmg)

    extra = ""
    if counter_mult == 1.5:
        extra += " 🔥克制×1.5"
    elif counter_mult == 0.75:
        extra += " 😖被克制×0.75"
    if is_crit:
        extra += " 💥暴击×1.5"
    if atk["debuffed"]:
        extra += " 💔攻-25%" if atk["debuff_25"] else " 💔攻-20%"

    room["log"].append(
        f"第{b['round']}回合：{atk['name']}({atk['char']})用【{atk_item['name']}】"
        f"打 {dfd['name']}({dfd['char']})：{dmg}伤害{extra}，剩余HP {dfd['hp']}"
    )

    if atk_item.get("effect") == "love_letter" and dfd["hp"] > 0 and not dfd["debuffed"]:
        dfd["debuffed"] = True
        dfd["debuff_25"] = bool(atk["mods"].get("mio_love"))
        pct = 25 if dfd["debuff_25"] else 20
        room["log"].append(f"💌 情书效果！{dfd['name']} 被扰乱，攻击力永久-{pct}%")

    if dfd["hp"] <= 0:
        room["log"].append(f"🏆 {atk['name']}({atk['char']}) 获胜！")
        room["phase"] = "finished"
        room["winner"] = {"id": atk["id"], "name": atk["name"]}
        room["finished_at"] = time.time()
        add_win(atk["id"], atk["name"])
        return

    if step == 0:
        b["turn_step"] = 1
    else:
        b["turn_step"] = 0
        b["round"] += 1
    room["next_attack_time"] = time.time() + ATTACK_INTERVAL

def reset_room():
    room["phase"] = "idle"
    room["fighters"] = []
    room["spectators"] = {}
    room["votes"] = {}
    room["vote_end"] = 0
    room["battle"] = None
    room["log"] = []
    room["next_attack_time"] = 0
    room["finished_at"] = 0
    room["winner"] = None

async def tick_loop():
    while True:
        await asyncio.sleep(0.3)
        now = time.time()

        for sid in list(room["spectators"].keys()):
            if now - room["spectators"][sid]["last_seen"] > PLAYER_TIMEOUT:
                del room["spectators"][sid]

        if room["phase"] in ("idle", "choosing", "voting"):
            alive = [f for f in room["fighters"] if now - f["last_seen"] <= PLAYER_TIMEOUT]
            if len(alive) != len(room["fighters"]):
                room["fighters"] = alive
                if room["phase"] == "voting" and len(room["fighters"]) < 2:
                    room["phase"] = "choosing" if room["fighters"] else "idle"
                    room["votes"] = {}
                    room["log"] = []
                elif len(room["fighters"]) == 0:
                    room["phase"] = "idle"

        if len(room["fighters"]) == 2 and room["phase"] in ("idle", "choosing"):
            if all(f["char"] for f in room["fighters"]) and all(f["ready"] for f in room["fighters"]):
                start_voting()
            else:
                room["phase"] = "choosing"
        elif len(room["fighters"]) == 1 and room["phase"] == "idle":
            room["phase"] = "choosing"

        if room["phase"] == "voting" and now >= room["vote_end"]:
            begin_battle()

        if room["phase"] == "fighting" and now >= room["next_attack_time"]:
            do_one_attack()

        if room["phase"] == "finished" and now - room["finished_at"] >= FINISHED_RESET_SECONDS:
            reset_room()

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(tick_loop())
    yield
    task.cancel()

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def index():
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))

# ==================== API ====================
class PlayerReq(BaseModel):
    player_id: str
    name: str = ""

class CharReq(BaseModel):
    player_id: str
    char: str = ""
    name: str = ""

class ReadyReq(BaseModel):
    player_id: str
    ready: bool

class VoteReq(BaseModel):
    player_id: str
    item: str

@app.get("/api/ranking")
def ranking():
    return {"ranking": get_ranking()}

@app.post("/api/join_battle")
def join_battle(req: PlayerReq):
    now = time.time()
    for f in room["fighters"]:
        if f["id"] == req.player_id:
            f["last_seen"] = now
            if req.name:
                f["name"] = req.name
            return {"ok": True}
    if room["phase"] in ("voting", "fighting", "finished") or len(room["fighters"]) >= 2:
        return {"ok": False, "msg": "当前房间正在对战/已满，请先观战或稍后再来"}
    name = req.name.strip() or "无名玩家"
    room["fighters"].append({"id": req.player_id, "name": name, "char": "", "ready": False, "last_seen": now})
    room["phase"] = "choosing"
    return {"ok": True}

@app.post("/api/leave_battle")
def leave_battle(req: PlayerReq):
    room["fighters"] = [f for f in room["fighters"] if f["id"] != req.player_id]
    if room["phase"] in ("choosing", "voting") and len(room["fighters"]) < 2:
        room["phase"] = "choosing" if room["fighters"] else "idle"
        room["votes"] = {}
        room["log"] = []
    return {"ok": True}

@app.post("/api/choose_char")
def choose_char(req: CharReq):
    target_char = (req.char or req.name or "").strip()
    if target_char not in CHARACTERS:
        return {"ok": False, "msg": "角色不存在：" + target_char}
    now = time.time()
    for f in room["fighters"]:
        if f["id"] == req.player_id:
            if room["phase"] not in ("choosing", "idle"):
                return {"ok": False, "msg": "当前不能改角色，phase=" + str(room["phase"])}
            f["char"] = target_char
            f["ready"] = False
            f["last_seen"] = now
            return {"ok": True}
    return {"ok": False, "msg": "你不在战斗席，player_id=" + req.player_id}

@app.post("/api/ready")
def ready(req: ReadyReq):
    for f in room["fighters"]:
        if f["id"] == req.player_id:
            if not f["char"]:
                return {"ok": False, "msg": "请先选择角色"}
            f["ready"] = req.ready
            f["last_seen"] = time.time()
            return {"ok": True}
    return {"ok": False, "msg": "你不在战斗席"}

@app.post("/api/watch")
def watch(req: PlayerReq):
    room["spectators"][req.player_id] = {"name": req.name or "观众", "last_seen": time.time()}
    return {"ok": True}

@app.post("/api/vote")
def vote(req: VoteReq):
    now = time.time()
    if req.player_id in room["spectators"]:
        room["spectators"][req.player_id]["last_seen"] = now
    if room["phase"] != "voting":
        return {"ok": False, "msg": "不在投票阶段"}
    if any(f["id"] == req.player_id for f in room["fighters"]):
        return {"ok": False, "msg": "战斗者不能投票"}
    if req.item not in ITEM_MAP:
        return {"ok": False, "msg": "道具不存在"}
    room["votes"][req.player_id] = req.item
    return {"ok": True}

@app.get("/api/room_state")
def room_state(player_id: str = ""):
    now = time.time()
    role = "none"
    for f in room["fighters"]:
        if f["id"] == player_id:
            f["last_seen"] = now
            role = "fighter"
            break
    if role == "none" and player_id in room["spectators"]:
        room["spectators"][player_id]["last_seen"] = now
        role = "spectator"

    vote_counts = Counter(room["votes"].values())
    remaining = max(0, round(room["vote_end"] - now, 1)) if room["phase"] == "voting" else 0

    return JSONResponse({
        "phase": room["phase"],
        "role": role,
        "fighters": [{"id": f["id"], "name": f["name"], "char": f["char"], "ready": f["ready"]} for f in room["fighters"]],
        "spectator_count": len(room["spectators"]),
        "votes": vote_counts,
        "my_vote": room["votes"].get(player_id),
        "vote_remaining": remaining,
        "battle": room["battle"],
        "log": room["log"][-100:],
        "winner": room["winner"],
        "server_time": now,
    })
