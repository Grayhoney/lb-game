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

# ==================== 数据表 ====================
CHARACTERS = {
    "来谷唯湖":          {"atk": 15, "def": 6,  "spd": 9},
    "枣铃":              {"atk": 13, "def": 8,  "spd": 10},
    "能美·库特莉亚芙卡": {"atk": 8,  "def": 5,  "spd": 9},
    "神北小毬":          {"atk": 7,  "def": 7,  "spd": 6},
    "三枝叶留佳":        {"atk": 10, "def": 6,  "spd": 8},
    "西园美鱼":          {"atk": 9,  "def": 4,  "spd": 7},
    "笹濑川佐佐美":      {"atk": 14, "def": 8,  "spd": 7},
    "二木佳奈多":        {"atk": 9,  "def": 10, "spd": 6},
    "朱鹭户沙耶":        {"atk": 15, "def": 5,  "spd": 9},
    "直枝理树":          {"atk": 8,  "def": 7,  "spd": 7},
    "枣恭介":            {"atk": 12, "def": 9,  "spd": 8},
    "井之原真人":        {"atk": 13, "def": 12, "spd": 6},
    "宫泽谦吾":          {"atk": 14, "def": 10, "spd": 7},
}

ITEMS = [
    {"name": "Pocky 饼干",   "atk": 14, "counter": "粉笔",       "spd": 7},
    {"name": "饭团",         "atk": 16, "counter": "便签纸",     "spd": 6},
    {"name": "甜甜圈",       "atk": 13, "counter": "玻璃弹珠",   "spd": 6},
    {"name": "棒棒糖",       "atk": 12, "counter": "橡皮",       "spd": 7},
    {"name": "鼓",           "atk": 18, "counter": "直尺",       "spd": 4},
    {"name": "剑道护手",     "atk": 20, "counter": "铅笔",       "spd": 3},
    {"name": "旧硬币",       "atk": 15, "counter": "折纸",       "spd": 9},
    {"name": "海带小零食",   "atk": 11, "counter": "书签",       "spd": 7},
    {"name": "可颂",         "atk": 17, "counter": "粉笔",       "spd": 6},
    {"name": "情书",         "atk": 9,  "counter": "鼓",         "spd": 10, "effect": "love_letter"},
    {"name": "直尺",         "atk": 16, "counter": "折纸",       "spd": 5},
    {"name": "橡皮",         "atk": 13, "counter": "铅笔",       "spd": 8},
    {"name": "粉笔",         "atk": 15, "counter": "书签",       "spd": 7},
    {"name": "铅笔",         "atk": 14, "counter": "便签纸",     "spd": 8},
    {"name": "玻璃弹珠",     "atk": 17, "counter": "海带小零食", "spd": 9},
    {"name": "折纸",         "atk": 12, "counter": "棒棒糖",     "spd": 8},
    {"name": "便签纸",       "atk": 10, "counter": "鼓",         "spd": 10},
    {"name": "书签",         "atk": 11, "counter": "旧硬币",     "spd": 9},
    {"name": "刺绣徽章",     "atk": 18, "counter": "玻璃弹珠",   "spd": 7},
    {"name": "模拟木刀",     "atk": 21, "counter": "刺绣徽章",   "spd": 2},
    {"name": "棒球",         "atk": 19, "counter": "剑道护手",   "spd": 6},
    {"name": "棒球手套",     "atk": 18, "counter": "棒球",       "spd": 4},
    {"name": "食堂咖喱饭",   "atk": 17, "counter": "饭团",       "spd": 5},
    {"name": "美鱼的漫画书", "atk": 13, "counter": "情书",       "spd": 5},
    {"name": "剑道竹刀",     "atk": 20, "counter": "模拟木刀",   "spd": 3},
    {"name": "宿舍枕头",     "atk": 14, "counter": "便签纸",     "spd": 4},
    {"name": "来谷的小提琴", "atk": 18, "counter": "鼓",         "spd": 2},
    {"name": "黑板擦",       "atk": 15, "counter": "粉笔",       "spd": 5},
    {"name": "猫粮",         "atk": 12, "counter": "海带小零食", "spd": 7},
    {"name": "猫铃铛",       "atk": 13, "counter": "玻璃弹珠",   "spd": 10},
]
ITEM_MAP = {it["name"]: it for it in ITEMS}

INITIAL_HP = 500
LOVE_LETTER_DEBUFF = 0.8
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
    rows = conn.execute("SELECT player_id, name, wins FROM players ORDER BY wins DESC, rowid ASC").fetchall()
    conn.close()
    return [{"player_id": r[0], "name": r[1], "wins": r[2]} for r in rows]

# ==================== 房间状态 ====================
# phase: idle / choosing / voting / fighting / finished
room = {
    "phase": "idle",
    "fighters": [],          # [{"id","name","char","ready","last_seen"}]
    "spectators": {},        # {id: {"name":..., "last_seen":...}}
    "votes": {},             # {player_id: item_name}
    "vote_end": 0,
    "battle": None,          # 战斗运行时数据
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
    # 立刻算一次，防止无人投票超时
    # 实际在 tick 里处理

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

def calc_damage(atk_char, atk_item, dfd_char, dfd_item, debuffed):
    base = atk_char["atk"] + atk_item["atk"]
    if debuffed:
        base *= LOVE_LETTER_DEBUFF
    mult = get_counter_multiplier(atk_item, dfd_item)
    factor = 1 - dfd_char["def"] / 30
    return max(1, round(base * mult * factor))

def decide_first(p0, p1):
    s0 = CHARACTERS[p0["char"]]["spd"] + ITEM_MAP[p0["item"]]["spd"]
    s1 = CHARACTERS[p1["char"]]["spd"] + ITEM_MAP[p1["item"]]["spd"]
    if s0 != s1:
        return 0 if s0 > s1 else 1
    c0 = CHARACTERS[p0["char"]]["spd"]
    c1 = CHARACTERS[p1["char"]]["spd"]
    if c0 != c1:
        return 0 if c0 > c1 else 1
    return random.choice([0, 1])

def begin_battle():
    chosen_items = pick_top_two_items(room["votes"])
    random.shuffle(chosen_items)
    f0, f1 = room["fighters"][0], room["fighters"][1]
    item0, item1 = chosen_items[0]["name"], chosen_items[1]["name"]

    p0 = {
        "id": f0["id"], "name": f0["name"], "char": f0["char"], "item": item0,
        "hp": INITIAL_HP, "debuffed": False
    }
    p1 = {
        "id": f1["id"], "name": f1["name"], "char": f1["char"], "item": item1,
        "hp": INITIAL_HP, "debuffed": False
    }
    first = decide_first(p0, p1)
    room["battle"] = {
        "players": [p0, p1],
        "first": first,
        "turn_step": 0,      # 0 = 先手打, 1 = 后手打
        "round": 1,
    }
    room["phase"] = "fighting"
    room["next_attack_time"] = time.time() + 1.0

    f_names = [p0["name"], p1["name"]]
    room["log"] = [
        f"⚔️ 对战开始：{p0['name']}({p0['char']})【{item0}】 VS {p1['name']}({p1['char']})【{item1}】",
        f"⚡ 先手：{room['battle']['players'][first]['name']}"
    ]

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

    dmg = calc_damage(atk_char, atk_item, dfd_char, dfd_item, atk["debuffed"])
    dfd["hp"] = max(0, dfd["hp"] - dmg)

    mult = get_counter_multiplier(atk_item, dfd_item)
    extra = ""
    if mult == 1.5:
        extra += " 🔥克制×1.5"
    elif mult == 0.75:
        extra += " 😖被克制×0.75"
    if atk["debuffed"]:
        extra += " 💔攻-20%"

    room["log"].append(
        f"第{b['round']}回合：{atk['name']}({atk['char']})用【{atk_item['name']}】"
        f"打 {dfd['name']}({dfd['char']})：{dmg}伤害{extra}，剩余HP {dfd['hp']}"
    )

    if atk_item.get("effect") == "love_letter" and dfd["hp"] > 0 and not dfd["debuffed"]:
        dfd["debuffed"] = True
        room["log"].append(f"💌 {dfd['name']} 被情书扰乱，攻击力永久-20%")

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

        # 清理超时观战者
        for sid in list(room["spectators"].keys()):
            if now - room["spectators"][sid]["last_seen"] > PLAYER_TIMEOUT:
                del room["spectators"][sid]

        # 非战斗阶段清理超时战斗者
        if room["phase"] in ("idle", "choosing", "voting"):
            alive = []
            for f in room["fighters"]:
                if now - f["last_seen"] <= PLAYER_TIMEOUT:
                    alive.append(f)
            if len(alive) != len(room["fighters"]):
                room["fighters"] = alive
                if len(room["fighters"]) < 2 and room["phase"] in ("voting",):
                    room["phase"] = "choosing" if room["fighters"] else "idle"
                    room["votes"] = {}
                    room["log"] = []
                elif len(room["fighters"]) == 0:
                    room["phase"] = "idle"

        if len(room["fighters"]) == 2 and room["phase"] in ("idle", "choosing"):
            if all(f["char"] for f in room["fighters"]):
                if all(f["ready"] for f in room["fighters"]):
                    start_voting()
                else:
                    room["phase"] = "choosing"
            else:
                room["phase"] = "choosing"
        elif len(room["fighters"]) == 1 and room["phase"] == "idle":
            room["phase"] = "choosing"

        # 投票倒计时结束
        if room["phase"] == "voting" and now >= room["vote_end"]:
            begin_battle()

        # 战斗推进
        if room["phase"] == "fighting" and now >= room["next_attack_time"]:
            do_one_attack()

        # 结算后自动重置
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
    char: str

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
    room["fighters"].append({
        "id": req.player_id, "name": name, "char": "", "ready": False, "last_seen": now
    })
    room["phase"] = "choosing"
    return {"ok": True}

@app.post("/api/leave_battle")
def leave_battle(req: PlayerReq):
    room["fighters"] = [f for f in room["fighters"] if f["id"] != req.player_id]
    if room["phase"] in ("choosing", "voting"):
        if len(room["fighters"]) < 2:
            room["phase"] = "choosing" if room["fighters"] else "idle"
            room["votes"] = {}
            room["log"] = []
    return {"ok": True}

@app.post("/api/choose_char")
def choose_char(req: CharReq):
    if req.char not in CHARACTERS:
        return {"ok": False, "msg": "角色不存在"}
    for f in room["fighters"]:
        if f["id"] == req.player_id:
            if room["phase"] not in ("choosing", "idle"):
                return {"ok": False, "msg": "当前不能改角色"}
            f["char"] = req.char
            f["ready"] = False
            f["last_seen"] = time.time()
            return {"ok": True}
    return {"ok": False, "msg": "你不在战斗席"}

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
    now = time.time()
    room["spectators"][req.player_id] = {
        "name": req.name or "观众",
        "last_seen": now
    }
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
        "fighters": [
            {"id": f["id"], "name": f["name"], "char": f["char"], "ready": f["ready"]}
            for f in room["fighters"]
        ],
        "spectator_count": len(room["spectators"]),
        "votes": vote_counts,
        "my_vote": room["votes"].get(player_id),
        "vote_remaining": remaining,
        "battle": room["battle"],
        "log": room["log"][-100:],
        "winner": room["winner"],
        "server_time": now,
    })