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

CHARACTERS = {
    "来谷唯湖":          {"atk": 15, "def": 6,  "spd": 9,  "eva": 2, "crit": 4, "q": "lai_q.jpg",      "full": "lai_full.jpg"},
    "枣铃":              {"atk": 13, "def": 7,  "spd": 10, "eva": 4, "crit": 2, "q": "rin_q.jpg",      "full": "rin_full.jpg"},
    "能美·库特莉亚芙卡": {"atk": 8,  "def": 5,  "spd": 9,  "eva": 3, "crit": 2, "q": "kud_q.jpg",      "full": "kud_full.jpg"},
    "神北小毬":          {"atk": 8,  "def": 7,  "spd": 6,  "eva": 3, "crit": 2, "q": "komari_q.jpg",   "full": "komari_full.jpg"},
    "三枝叶留佳":        {"atk": 10, "def": 6,  "spd": 8,  "eva": 3, "crit": 2, "q": "futaki_q.jpg",   "full": "futaki_full.jpg"},
    "西园美鱼":          {"atk": 9,  "def": 4,  "spd": 7,  "eva": 3, "crit": 3, "q": "mio_q.jpg",      "full": "mio_full.jpg"},
    "笹濑川佐佐美":      {"atk": 15, "def": 8,  "spd": 8,  "eva": 3, "crit": 3, "q": "sasami_q.jpg",   "full": "sasami_full.jpg"},
    "二木佳奈多":        {"atk": 9,  "def": 10, "spd": 6,  "eva": 1, "crit": 2, "q": "kanata_q.jpg",   "full": "kanata_full.jpg"},
    "朱鹭户沙耶":        {"atk": 15, "def": 5,  "spd": 9,  "eva": 3, "crit": 4, "q": "saya_q.jpg",     "full": "saya_full.jpg"},
    "直枝理树":          {"atk": 9,  "def": 7,  "spd": 7,  "eva": 2, "crit": 2, "q": "riki_q.jpg",     "full": "riki_full.jpg"},
    "枣恭介":            {"atk": 12, "def": 9,  "spd": 8,  "eva": 2, "crit": 3, "q": "kyousuke_q.jpg", "full": "kyousuke_full.jpg"},
    "井之原真人":        {"atk": 13, "def": 12, "spd": 6,  "eva": 0, "crit": 1, "q": "masato_q.jpg",   "full": "masato_full.jpg"},
    "宫泽谦吾":          {"atk": 14, "def": 10, "spd": 7,  "eva": 1, "crit": 2, "q": "kengo_q.jpg",    "full": "kengo_full.jpg"},
}

ITEMS = [
    {"name": "Pocky 饼干",           "atk": 14, "counter": "甜甜圈",             "spd": 7,  "eva": 1, "crit": 2},
    {"name": "饭团",                 "atk": 16, "counter": "食堂咖喱饭",         "spd": 6,  "eva": 0, "crit": 1},
    {"name": "甜甜圈",               "atk": 13, "counter": "棒棒糖",             "spd": 6,  "eva": 1, "crit": 2},
    {"name": "棒棒糖",               "atk": 12, "counter": "橡皮",               "spd": 7,  "eva": 1, "crit": 3},
    {"name": "鼓（叶留佳的铃鼓）",     "atk": 18, "counter": "直尺",               "spd": 4,  "eva": 0, "crit": 2},
    {"name": "剑道护手",             "atk": 20, "counter": "铅笔",               "spd": 3,  "eva": 0, "crit": 4},
    {"name": "旧硬币",               "atk": 15, "counter": "折纸",               "spd": 9,  "eva": 2, "crit": 2},
    {"name": "海带小零食",           "atk": 11, "counter": "便签纸",             "spd": 7,  "eva": 1, "crit": 1},
    {"name": "佐佐美吃剩的可颂",     "atk": 17, "counter": "黑板擦",             "spd": 6,  "eva": 1, "crit": 2},
    {"name": "情书",                 "atk": 9,  "counter": "鼓（叶留佳的铃鼓）", "spd": 10, "eva": 2, "crit": 3, "effect": "love_letter"},
    {"name": "直尺",                 "atk": 16, "counter": "剑道竹刀",           "spd": 5,  "eva": 0, "crit": 2},
    {"name": "橡皮",                 "atk": 13, "counter": "美鱼的漫画书",       "spd": 8,  "eva": 2, "crit": 2},
    {"name": "粉笔",                 "atk": 15, "counter": "书签",               "spd": 7,  "eva": 1, "crit": 2},
    {"name": "铅笔",                 "atk": 14, "counter": "甜甜圈",             "spd": 8,  "eva": 1, "crit": 3},
    {"name": "玻璃弹珠",             "atk": 17, "counter": "Pocky 饼干",         "spd": 9,  "eva": 3, "crit": 2},
    {"name": "折纸",                 "atk": 12, "counter": "棒棒糖",             "spd": 8,  "eva": 2, "crit": 1},
    {"name": "便签纸",               "atk": 10, "counter": "猫铃铛",             "spd": 10, "eva": 3, "crit": 1},
    {"name": "书签",                 "atk": 11, "counter": "旧硬币",             "spd": 9,  "eva": 2, "crit": 1},
    {"name": "刺绣徽章",             "atk": 18, "counter": "食堂咖喱饭",         "spd": 7,  "eva": 1, "crit": 3},
    {"name": "模拟木刀",             "atk": 21, "counter": "刺绣徽章",           "spd": 2,  "eva": 0, "crit": 4},
    {"name": "棒球",                 "atk": 19, "counter": "剑道护手",           "spd": 6,  "eva": 1, "crit": 3},
    {"name": "棒球手套",             "atk": 18, "counter": "棒球",               "spd": 4,  "eva": 0, "crit": 2},
    {"name": "食堂咖喱饭",           "atk": 17, "counter": "饭团",               "spd": 5,  "eva": 0, "crit": 1},
    {"name": "美鱼的漫画书",         "atk": 13, "counter": "情书",               "spd": 5,  "eva": 1, "crit": 2},
    {"name": "剑道竹刀",             "atk": 20, "counter": "模拟木刀",           "spd": 3,  "eva": 0, "crit": 4},
    {"name": "宿舍枕头",             "atk": 14, "counter": "来谷的小提琴",       "spd": 4,  "eva": 1, "crit": 1},
    {"name": "来谷的小提琴",         "atk": 18, "counter": "猫粮",               "spd": 2,  "eva": 0, "crit": 4},
    {"name": "黑板擦",               "atk": 15, "counter": "粉笔",               "spd": 5,  "eva": 1, "crit": 2},
    {"name": "猫粮",                 "atk": 12, "counter": "海带小零食",         "spd": 7,  "eva": 1, "crit": 1},
    {"name": "猫铃铛",               "atk": 13, "counter": "玻璃弹珠",           "spd": 10, "eva": 3, "crit": 2},
]
ITEM_MAP = {it["name"]: it for it in ITEMS}

RELATION_EFFECTS = {
    ("来谷唯湖", "直枝理树"): {"msg": "来谷：理树君，来陪姐姐玩会儿吧～", "atk_pct": 5, "crit_pp": 3},
    ("来谷唯湖", "能美·库特莉亚芙卡"): {"msg": "来谷：库特真是太可爱了……", "atk_pct": -8, "crit_pp": 3},
    ("来谷唯湖", "神北小毬"): {"msg": "来谷：小毬也很可爱呢。", "atk_pct": -5, "eva_pp": 2},
    ("来谷唯湖", "枣铃"): {"msg": "来谷：小猫，别跑哦～", "spd": 2},
    ("来谷唯湖", "西园美鱼"): {"msg": "来谷：美鱼的想法真有意思。", "crit_pp": 3},
    ("来谷唯湖", "三枝叶留佳"): {"msg": "来谷：叶留佳，今天也一起闹吧。", "spd": 2},
    ("来谷唯湖", "笹濑川佐佐美"): {"msg": "来谷：这只傲娇小猫真有趣。", "eva_pp": 2},
    ("来谷唯湖", "二木佳奈多"): {"msg": "来谷：佳奈多还是这么认真。", "def": 1},
    ("来谷唯湖", "朱鹭户沙耶"): {"msg": "来谷：沙耶，强者之间惺惺相惜。", "atk_pct": 6},
    ("来谷唯湖", "枣恭介"): {"msg": "来谷：恭介，来一场高手过招吧。", "atk_pct": 8},
    ("来谷唯湖", "井之原真人"): {"msg": "来谷：真人，安静一点啦。", "atk_pct": 5, "def": 1},
    ("来谷唯湖", "宫泽谦吾"): {"msg": "来谷：谦吾的剑道，值得认可。", "crit_pp": 3},

    ("枣铃", "直枝理树"): {"msg": "铃：理树……我们一起上吧。", "atk_pct": 6, "eva_pp": 2},
    ("枣铃", "枣恭介"): {"msg": "铃：哥哥……别老看透我。", "def": -1, "spd": 2},
    ("枣铃", "笹濑川佐佐美"): {"msg": "铃：这只猫，我来对付！", "atk_pct": 8, "eva_pp": 3},
    ("枣铃", "宫泽谦吾"): {"msg": "铃：剑道的气势好吓人……", "atk_pct": -8, "spd": 1},
    ("枣铃", "来谷唯湖"): {"msg": "铃：别把我当猫逗啦！", "spd": 2, "atk_pct": -5},
    ("枣铃", "神北小毬"): {"msg": "铃：小毬……让人放松下来了呢。", "def": 1, "eva_pp": 2},
    ("枣铃", "能美·库特莉亚芙卡"): {"msg": "铃：库特，可爱同盟！", "eva_pp": 2, "spd": 1},
    ("枣铃", "西园美鱼"): {"msg": "铃：美鱼有点阴森……", "crit_pp": 2},
    ("枣铃", "三枝叶留佳"): {"msg": "铃：叶留佳又恶作剧！", "spd": 1, "atk_pct": 3},
    ("枣铃", "二木佳奈多"): {"msg": "铃：风纪委员盯得真紧……", "atk_pct": -5, "def": 1},
    ("枣铃", "朱鹭户沙耶"): {"msg": "铃：这家伙很危险，得小心。", "eva_pp": 3},
    ("枣铃", "井之原真人"): {"msg": "铃：真人果然是个笨蛋。", "atk_pct": 5, "spd": 1},

    ("能美·库特莉亚芙卡", "二木佳奈多"): {"msg": "库特：佳奈多是我的室友，放心啦。", "def": 2, "eva_pp": 2},
    ("能美·库特莉亚芙卡", "来谷唯湖"): {"msg": "库特：来谷同学一直盯着我看……", "eva_pp": 3, "atk_pct": -5},
    ("能美·库特莉亚芙卡", "神北小毬"): {"msg": "库特：小毬，好朋友一起加油！", "crit_pp": 2, "atk_pct": 3},
    ("能美·库特莉亚芙卡", "枣铃"): {"msg": "库特：铃，猫系亲近呢。", "eva_pp": 2, "spd": 1},
    ("能美·库特莉亚芙卡", "西园美鱼"): {"msg": "库特：美鱼，来交流数学吧。", "atk_pct": 5, "crit_pp": 2},
    ("能美·库特莉亚芙卡", "三枝叶留佳"): {"msg": "库特：叶留佳又吓我……", "spd": 2, "eva_pp": 2},
    ("能美·库特莉亚芙卡", "朱鹭户沙耶"): {"msg": "库特：沙耶同学，好危险的气息。", "eva_pp": 2},
    ("能美·库特莉亚芙卡", "直枝理树"): {"msg": "库特：理树君，我信赖你。", "def": 1, "atk_pct": 3},
    ("能美·库特莉亚芙卡", "枣恭介"): {"msg": "库特：恭介哥，我很尊敬你。", "atk_pct": 4},
    ("能美·库特莉亚芙卡", "井之原真人"): {"msg": "库特：真人同学好高大……", "eva_pp": 2},
    ("能美·库特莉亚芙卡", "宫泽谦吾"): {"msg": "库特：谦吾同学像武士一样。", "atk_pct": 3, "def": 1},
    ("能美·库特莉亚芙卡", "笹濑川佐佐美"): {"msg": "库特：佐佐美同学，一起加油吧！", "note_only": True},

    ("神北小毬", "笹濑川佐佐美"): {"msg": "小毬：佐佐美，室友之间要好好相处哦。", "def": 2, "eva_pp": 2, "crit_pp": 2},
    ("神北小毬", "来谷唯湖"): {"msg": "小毬：来谷姐姐，把我当小孩啦。", "eva_pp": 2},
    ("神北小毬", "枣铃"): {"msg": "小毬：铃～天然呆同盟？", "def": 1, "eva_pp": 2},
    ("神北小毬", "能美·库特莉亚芙卡"): {"msg": "小毬：库特，好朋友！", "atk_pct": 5, "crit_pp": 2},
    ("神北小毬", "西园美鱼"): {"msg": "小毬：美鱼，文学和天然也很搭呢。", "crit_pp": 2, "eva_pp": 2},
    ("神北小毬", "三枝叶留佳"): {"msg": "小毬：叶留佳，一起玩吧～", "spd": 2, "eva_pp": 2},
    ("神北小毬", "二木佳奈多"): {"msg": "小毬：佳奈多，又被说教了……", "atk_pct": -5, "def": 1},
    ("神北小毬", "朱鹭户沙耶"): {"msg": "小毬：沙耶同学好可怕……", "eva_pp": 2},
    ("神北小毬", "直枝理树"): {"msg": "小毬：理树，我会努力的！", "def": 1, "atk_pct": 3},
    ("神北小毬", "枣恭介"): {"msg": "小毬：恭介哥像哥哥一样。", "atk_pct": 3, "eva_pp": 2},
    ("神北小毬", "井之原真人"): {"msg": "小毬：真人同学真有趣。", "eva_pp": 2, "def": 1},
    ("神北小毬", "宫泽谦吾"): {"msg": "小毬：谦吾同学好严肃。", "crit_pp": 2, "def": 1},

    ("三枝叶留佳", "二木佳奈多"): {"msg": "叶留佳：姐姐大人，今天闹个痛快！", "atk_pct": 10, "spd": 1},
    ("三枝叶留佳", "来谷唯湖"): {"msg": "叶留佳：来谷，一起胡闹吧！", "spd": 2, "eva_pp": 2},
    ("三枝叶留佳", "枣铃"): {"msg": "叶留佳：小猫，接招吧！", "eva_pp": 2, "spd": 1},
    ("三枝叶留佳", "能美·库特莉亚芙卡"): {"msg": "叶留佳：库特，来玩吧～", "atk_pct": 5, "eva_pp": 2},
    ("三枝叶留佳", "神北小毬"): {"msg": "叶留佳：小毬，一起天然～", "eva_pp": 2, "def": 1},
    ("三枝叶留佳", "西园美鱼"): {"msg": "叶留佳：美鱼别用那种眼神看我……", "atk_pct": -5, "spd": 1},
    ("三枝叶留佳", "朱鹭户沙耶"): {"msg": "叶留佳：沙耶同学，有点危险的气息。", "eva_pp": 2},
    ("三枝叶留佳", "直枝理树"): {"msg": "叶留佳：理树，来开玩笑啦！", "crit_pp": 2, "atk_pct": 3},
    ("三枝叶留佳", "枣恭介"): {"msg": "叶留佳：被恭介哥看穿了……", "def": -1, "spd": 2},
    ("三枝叶留佳", "井之原真人"): {"msg": "叶留佳：真人，一起闹！", "atk_pct": 5, "crit_pp": 2},
    ("三枝叶留佳", "宫泽谦吾"): {"msg": "叶留佳：谦吾太认真啦。", "spd": 1, "eva_pp": 2},
    ("三枝叶留佳", "笹濑川佐佐美"): {"msg": "叶留佳：佐佐美，猫系恶作剧时间！", "eva_pp": 2, "atk_pct": 3},

    ("西园美鱼", "直枝理树"): {"msg": "美鱼：理树君的行动，我已记录完毕。", "crit_pp": 3, "eva_pp": 2},
    ("西园美鱼", "来谷唯湖"): {"msg": "美鱼：来谷，我们互相认可。", "atk_pct": 5, "crit_pp": 2},
    ("西园美鱼", "枣铃"): {"msg": "美鱼：猫与文学，倒也有趣。", "eva_pp": 2},
    ("西园美鱼", "能美·库特莉亚芙卡"): {"msg": "美鱼：库特，来交流科学吧。", "atk_pct": 5, "crit_pp": 2},
    ("西园美鱼", "神北小毬"): {"msg": "美鱼：天然与文学，值得观察。", "crit_pp": 2, "eva_pp": 2},
    ("西园美鱼", "三枝叶留佳"): {"msg": "美鱼：太闹了，头疼……", "def": -1, "spd": 2},
    ("西园美鱼", "二木佳奈多"): {"msg": "美鱼：佳奈多，图书委员的默契。", "def": 2},
    ("西园美鱼", "朱鹭户沙耶"): {"msg": "美鱼：腹黑对腹黑，有意思。", "crit_pp": 3, "eva_pp": 2},
    ("西园美鱼", "枣恭介"): {"msg": "美鱼：被恭介看透了呢……", "atk_pct": -5, "def": 1},
    ("西园美鱼", "井之原真人"): {"msg": "美鱼：真人同学太吵了。", "spd": 2, "eva_pp": 1},
    ("西园美鱼", "宫泽谦吾"): {"msg": "美鱼：沉默的剑士，值得尊重。", "def": 2, "crit_pp": 2},
    ("西园美鱼", "笹濑川佐佐美"): {"msg": "美鱼：猫与文学，真是个有趣的组合。", "eva_pp": 2, "atk_pct": 2},

    ("笹濑川佐佐美", "宫泽谦吾"): {"msg": "佐佐美：在谦吾学长面前要淑女……", "atk_pct": -10, "def": 1},
    ("笹濑川佐佐美", "直枝理树"): {"msg": "佐佐美：理树……我才没有特别在意你！", "atk_pct": 5, "crit_pp": 2, "eva_pp": 2},
    ("笹濑川佐佐美", "神北小毬"): {"msg": "佐佐美：小毬，室友的友情不会输！", "def": 2, "atk_pct": 3},
    ("笹濑川佐佐美", "枣铃"): {"msg": "佐佐美：枣铃！今天一定打趴你！", "atk_pct": 10, "crit_pp": 2},
    ("笹濑川佐佐美", "来谷唯湖"): {"msg": "佐佐美：别把我当猫逗啦！", "atk_pct": -5, "eva_pp": 2},
    ("笹濑川佐佐美", "能美·库特莉亚芙卡"): {"msg": "佐佐美：哼，转校生，放马过来吧！", "note_only": True},
    ("笹濑川佐佐美", "西园美鱼"): {"msg": "佐佐美：美鱼同学有点阴森……", "crit_pp": 2},
    ("笹濑川佐佐美", "三枝叶留佳"): {"msg": "佐佐美：叶留佳，别恶作剧了！", "spd": 1, "atk_pct": 3},
    ("笹濑川佐佐美", "二木佳奈多"): {"msg": "佐佐美：佳奈多，风纪委员互相监督。", "def": 2},
    ("笹濑川佐佐美", "朱鹭户沙耶"): {"msg": "佐佐美：这家伙不简单……", "eva_pp": 2},
    ("笹濑川佐佐美", "枣恭介"): {"msg": "佐佐美：恭介学长……有点敬畏。", "atk_pct": -5, "def": 1},
    ("笹濑川佐佐美", "井之原真人"): {"msg": "佐佐美：真人太粗鲁了！", "def": 2, "atk_pct": 2},

    ("二木佳奈多", "三枝叶留佳"): {"msg": "佳奈多：违反风纪要受罚。", "def": 2, "atk_pct": 8},
    ("二木佳奈多", "能美·库特莉亚芙卡"): {"msg": "佳奈多：库特是室友，彼此照应。", "def": 1, "atk_pct": 3},
    ("二木佳奈多", "来谷唯湖"): {"msg": "佳奈多：来谷，理性上互相认可。", "def": 1, "crit_pp": 2},
    ("二木佳奈多", "枣铃"): {"msg": "佳奈多：枣铃，别违反风纪。", "atk_pct": 5, "def": 1},
    ("二木佳奈多", "神北小毬"): {"msg": "佳奈多：小毬，注意纪律。", "atk_pct": 3, "def": 1},
    ("二木佳奈多", "西园美鱼"): {"msg": "佳奈多：美鱼，图书委员辛苦了。", "def": 2},
    ("二木佳奈多", "朱鹭户沙耶"): {"msg": "佳奈多：沙耶同学，保持警惕。", "def": 2, "eva_pp": 1},
    ("二木佳奈多", "直枝理树"): {"msg": "佳奈多：理树，按规矩来。", "def": 1, "atk_pct": 2},
    ("二木佳奈多", "枣恭介"): {"msg": "佳奈多：恭介，领袖之间的较量。", "atk_pct": 5, "def": 1},
    ("二木佳奈多", "井之原真人"): {"msg": "佳奈多：真人，遵守纪律！", "def": 2},
    ("二木佳奈多", "宫泽谦吾"): {"msg": "佳奈多：谦吾，风纪与剑道。", "def": 2, "atk_pct": 2},
    ("二木佳奈多", "笹濑川佐佐美"): {"msg": "佳奈多：佐佐美，认真一点。", "def": 2, "atk_pct": 2},

    ("朱鹭户沙耶", "直枝理树"): {"msg": "沙耶：任务开始，目标直枝理树。", "atk_pct": 10, "crit_pp": 3},
    ("朱鹭户沙耶", "来谷唯湖"): {"msg": "沙耶：来谷，强者之间的认同。", "atk_pct": 6, "crit_pp": 2},
    ("朱鹭户沙耶", "枣铃"): {"msg": "沙耶：猫系警觉，不能大意。", "eva_pp": 3},
    ("朱鹭户沙耶", "能美·库特莉亚芙卡"): {"msg": "沙耶：库特太可爱了……下不了狠手。", "atk_pct": -5, "eva_pp": 2},
    ("朱鹭户沙耶", "神北小毬"): {"msg": "沙耶：小毬真是天然。", "crit_pp": 2, "eva_pp": 2},
    ("朱鹭户沙耶", "西园美鱼"): {"msg": "沙耶：腹黑对腹黑，有趣。", "crit_pp": 3, "eva_pp": 2},
    ("朱鹭户沙耶", "三枝叶留佳"): {"msg": "沙耶：太闹了，不过还挺有趣。", "spd": 1, "atk_pct": 3},
    ("朱鹭户沙耶", "二木佳奈多"): {"msg": "沙耶：被风纪委员警惕了呢。", "def": 1, "eva_pp": 2},
    ("朱鹭户沙耶", "枣恭介"): {"msg": "沙耶：恭介，任务相关人物。", "atk_pct": 6, "crit_pp": 2},
    ("朱鹭户沙耶", "井之原真人"): {"msg": "沙耶：真人同学，看起来很好对付。", "atk_pct": 5, "crit_pp": 2},
    ("朱鹭户沙耶", "宫泽谦吾"): {"msg": "沙耶：剑道强者，不能正面硬拼。", "eva_pp": 2, "crit_pp": 2},
    ("朱鹭户沙耶", "笹濑川佐佐美"): {"msg": "沙耶：这只猫……直觉很敏锐呢。", "eva_pp": 2},

    ("直枝理树", "枣恭介"): {"msg": "理树：恭介哥，我也能战斗的！", "atk_pct": 8, "eva_pp": 3},
    ("直枝理树", "枣铃"): {"msg": "理树：铃，青梅竹马的默契。", "atk_pct": 6, "eva_pp": 2},
    ("直枝理树", "来谷唯湖"): {"msg": "理树：来谷姐，别老挑逗我啦！", "eva_pp": 2, "def": 1},
    ("直枝理树", "笹濑川佐佐美"): {"msg": "理树：佐佐美……我会认真面对的。", "def": 1, "atk_pct": 3, "eva_pp": 2},
    ("直枝理树", "能美·库特莉亚芙卡"): {"msg": "理树：库特，朋友一起加油。", "def": 1, "atk_pct": 3},
    ("直枝理树", "神北小毬"): {"msg": "理树：小毬，交给我吧。", "atk_pct": 3, "def": 1},
    ("直枝理树", "三枝叶留佳"): {"msg": "理树：叶留佳，别闹啦。", "eva_pp": 2},
    ("直枝理树", "西园美鱼"): {"msg": "理树：美鱼一直在观察我……", "def": -1, "spd": 2},
    ("直枝理树", "二木佳奈多"): {"msg": "理树：佳奈多，我会守规矩的。", "def": 1},
    ("直枝理树", "朱鹭户沙耶"): {"msg": "理树：沙耶，任务目标是我吗！？", "eva_pp": 3, "def": 1},
    ("直枝理树", "井之原真人"): {"msg": "理树：真人，朋友并肩作战。", "atk_pct": 3, "def": 1},
    ("直枝理树", "宫泽谦吾"): {"msg": "理树：谦吾，拜托指教。", "def": 1, "eva_pp": 2},

    ("枣恭介", "直枝理树"): {"msg": "恭介：理树，交给我吧。", "def": 2, "eva_pp": 2},
    ("枣恭介", "枣铃"): {"msg": "恭介：铃，哥哥会看着你的。", "atk_pct": 5, "def": 1},
    ("枣恭介", "井之原真人"): {"msg": "恭介：真人，按计划冲上去！", "atk_pct": 8, "def": 1},
    ("枣恭介", "宫泽谦吾"): {"msg": "恭介：谦吾，信赖你的剑道。", "def": 2, "atk_pct": 3},
    ("枣恭介", "来谷唯湖"): {"msg": "恭介：来谷，强者互认。", "atk_pct": 5, "crit_pp": 2},
    ("枣恭介", "能美·库特莉亚芙卡"): {"msg": "恭介：库特，领袖会照顾好大家。", "def": 1, "atk_pct": 3},
    ("枣恭介", "神北小毬"): {"msg": "恭介：小毬，别担心。", "atk_pct": 3, "def": 1},
    ("枣恭介", "三枝叶留佳"): {"msg": "恭介：叶留佳，闹得差不多就好。", "eva_pp": 2, "spd": 1},
    ("枣恭介", "西园美鱼"): {"msg": "恭介：美鱼，被你看透了呢。", "atk_pct": -5, "def": 1},
    ("枣恭介", "二木佳奈多"): {"msg": "恭介：佳奈多，领袖对领袖。", "atk_pct": 5, "def": 1},
    ("枣恭介", "朱鹭户沙耶"): {"msg": "恭介：沙耶，危险人物需要警惕。", "def": 2, "eva_pp": 1},
    ("枣恭介", "笹濑川佐佐美"): {"msg": "恭介：佐佐美，风纪的事就拜托了。", "def": 1, "atk_pct": 2},

    ("井之原真人", "宫泽谦吾"): {"msg": "真人：谦吾！来比谁的力气大！", "atk_pct": 8, "def": 2},
    ("井之原真人", "枣恭介"): {"msg": "真人：恭介，交给我吧！", "def": 2, "atk_pct": 3},
    ("井之原真人", "来谷唯湖"): {"msg": "真人：来谷，别嫌我吵嘛！", "def": 1, "atk_pct": 3},
    ("井之原真人", "枣铃"): {"msg": "真人：小猫，我可不会输！", "atk_pct": 5, "def": 1},
    ("井之原真人", "能美·库特莉亚芙卡"): {"msg": "真人：库特，看到你就被治愈了。", "def": 1, "eva_pp": 1},
    ("井之原真人", "神北小毬"): {"msg": "真人：小毬，一起天然吧！", "eva_pp": 2, "def": 1},
    ("井之原真人", "三枝叶留佳"): {"msg": "真人：叶留佳，一起闹！", "atk_pct": 5, "crit_pp": 2},
    ("井之原真人", "西园美鱼"): {"msg": "真人：美鱼别用冷眼看我啦。", "def": -1, "atk_pct": 3},
    ("井之原真人", "二木佳奈多"): {"msg": "真人：佳奈多，我会守规矩的！", "def": 1, "atk_pct": 2},
    ("井之原真人", "朱鹭户沙耶"): {"msg": "真人：沙耶，看起来很好对付！", "atk_pct": 5, "def": 1},
    ("井之原真人", "直枝理树"): {"msg": "真人：理树，兄弟一起上！", "atk_pct": 3, "def": 1},
    ("井之原真人", "笹濑川佐佐美"): {"msg": "真人：佐佐美，别这么傲娇嘛。", "eva_pp": 2, "atk_pct": 2},

    ("宫泽谦吾", "井之原真人"): {"msg": "谦吾：真人，接我一刀。", "crit_pp": 3, "atk_pct": 10},
    ("宫泽谦吾", "枣恭介"): {"msg": "谦吾：恭介，信赖你的指挥。", "def": 2, "atk_pct": 3},
    ("宫泽谦吾", "直枝理树"): {"msg": "谦吾：理树，朋友之间不必客气。", "def": 1, "eva_pp": 2},
    ("宫泽谦吾", "枣铃"): {"msg": "谦吾：小猫，倒也有趣。", "atk_pct": 3, "def": 1},
    ("宫泽谦吾", "来谷唯湖"): {"msg": "谦吾：来谷，强者值得认同。", "crit_pp": 3, "atk_pct": 3},
    ("宫泽谦吾", "能美·库特莉亚芙卡"): {"msg": "谦吾：库特，外国朋友。", "def": 1, "atk_pct": 2},
    ("宫泽谦吾", "神北小毬"): {"msg": "谦吾：小毬，真是天然。", "def": 1, "eva_pp": 1},
    ("宫泽谦吾", "三枝叶留佳"): {"msg": "谦吾：叶留佳，别太闹。", "spd": 1, "def": 1},
    ("宫泽谦吾", "西园美鱼"): {"msg": "谦吾：美鱼，沉默的对决。", "def": 2, "crit_pp": 2},
    ("宫泽谦吾", "二木佳奈多"): {"msg": "谦吾：佳奈多，风纪与剑道。", "def": 2, "atk_pct": 2},
    ("宫泽谦吾", "朱鹭户沙耶"): {"msg": "谦吾：沙耶，危险的气息。", "eva_pp": 2, "crit_pp": 2},
    ("宫泽谦吾", "笹濑川佐佐美"): {"msg": "谦吾：佐佐美，多谢你的仰慕。", "def": 1, "atk_pct": 2},
}

ITEM_EFFECTS = {
    "宫泽谦吾": (["模拟木刀", "剑道竹刀", "剑道护手"], {"msg": "谦吾：剑道之魂，燃起来了。", "atk_pct": 12, "crit_pp": 5}),
    "神北小毬": (["Pocky 饼干", "甜甜圈", "棒棒糖"], {"msg": "小毬：甜食就是动力！", "atk_pct": 18, "eva_pp": 4, "crit_pp": 3}),
    "西园美鱼": (["美鱼的漫画书", "书签", "折纸"], {"msg": "美鱼：书中的知识会化为力量。", "atk_pct": 18, "eva_pp": 4, "crit_pp": 3, "mio_love": True}),
    "枣铃": (["猫粮", "猫铃铛"], {"msg": "铃：猫的东西……才不是给我的呢。", "spd": 2, "eva_pp": 3}),
    "笹濑川佐佐美": (["猫粮", "猫铃铛"], {"msg": "佐佐美：哼，本小姐才不需要……不过收下了。", "atk_pct": 10, "crit_pp": 2}),
    "来谷唯湖": (["来谷的小提琴"], {"msg": "来谷：就让我用小提琴伴奏吧。", "atk_pct": 10, "crit_pp": 4}),
    "三枝叶留佳": (["鼓（叶留佳的铃鼓）", "便签纸"], {"msg": "叶留佳：铃鼓可是拿手好戏！", "spd": 3, "eva_pp": 4, "atk_pct": 8}),
    "井之原真人": (["食堂咖喱饭", "宿舍枕头"], {"msg": "真人：吃饱了才有力气！", "def": 3, "atk_pct": 8}),
    "二木佳奈多": (["直尺", "粉笔", "黑板擦", "刺绣徽章"], {"msg": "佳奈多：违规者，接受处罚。", "def": 2, "atk_pct": 8}),
    "朱鹭户沙耶": (["情书", "旧硬币", "剑道护手", "玻璃弹珠"], {"msg": "沙耶：暗杀准备完成。", "atk_pct": 10, "crit_pp": 4}),
    "枣恭介": (["棒球", "棒球手套"], {"msg": "恭介：Little Busters 的棒球魂！", "atk_pct": 10, "def": 1}),
    "直枝理树": (["棒球", "棒球手套", "旧硬币"], {"msg": "理树：我也能投出好球！", "atk_pct": 12, "eva_pp": 4, "crit_pp": 3}),
    "能美·库特莉亚芙卡": (["铅笔", "直尺", "粉笔"], {"msg": "库特：根据计算，此武器胜率最高。", "atk_pct": 12, "crit_pp": 4, "eva_pp": 2}),
}

COMBO_EGGS = [
    {"who_char": "能美·库特莉亚芙卡", "who_item": "情书", "opp_char": "来谷唯湖",
     "msg": "💥彩蛋：来谷被库特的情书萌晕，心跳加速！", "opp_atk_pct": -35},
    {"who_char": "宫泽谦吾", "who_item": ["剑道竹刀", "模拟木刀"], "opp_char": "井之原真人",
     "msg": "⚔️彩蛋：谦吾与真人展开剑道宿命对决！", "target": "self", "atk_pct": 8},
    {"who_char": "枣铃", "who_item": "猫铃铛", "opp_char": "笹濑川佐佐美",
     "msg": "🐱彩蛋：铃和佐佐美的猫系争夺战！", "target": "self", "eva_pp": 3},
    {"who_char": "西园美鱼", "who_item": "美鱼的漫画书", "opp_char": "直枝理树",
     "msg": "📖彩蛋：美鱼已记录理树的全部行动。", "target": "self", "atk_pct": 10, "crit_pp": 3},
    {"who_char": "神北小毬", "who_item": ["Pocky 饼干", "甜甜圈", "棒棒糖"], "opp_char": "西园美鱼",
     "msg": "🍬彩蛋：甜食与文学的碰撞！", "target": "self", "atk_pct": 10, "eva_pp": 2},
    {"who_char": "来谷唯湖", "who_item": "来谷的小提琴", "opp_char": "能美·库特莉亚芙卡",
     "msg": "🎻彩蛋：来谷为可爱的小库特演奏！", "target": "self", "atk_pct": 8, "crit_pp": 3},
    {"who_char": "朱鹭户沙耶", "who_item": "情书", "opp_char": "直枝理树",
     "msg": "💌彩蛋：沙耶的任务目标锁定理树！", "target": "self", "atk_pct": 10, "crit_pp": 3},
]

INITIAL_HP = 200
ATTACK_INTERVAL = 2.5
OPENING_DELAY = 2.5
VOTE_SECONDS = 15
PLAYER_TIMEOUT = 20
FINISHED_RESET_SECONDS = 10

# 200 HP 平衡修正：压低防御减伤和减益，避免拖长后肉盾/减益过强
DEF_DIVISOR = 36
LOVE_LETTER_NORMAL = 0.85
LOVE_LETTER_MIO = 0.80
EVA_CAP = 6
CRIT_CAP = 7
ATK_CAP_HIGH = 22
ATK_CAP_LOW = -30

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

def apply_effect(mods, eff):
    if not eff:
        return
    if eff.get("msg"):
        mods["msgs"].append(eff["msg"])
    if eff.get("note_only"):
        return
    mods["atk_pct"] += eff.get("atk_pct", 0)
    mods["crit_pp"] += eff.get("crit_pp", 0)
    mods["eva_pp"] += eff.get("eva_pp", 0)
    mods["def"] += eff.get("def", 0)
    mods["spd"] += eff.get("spd", 0)
    if eff.get("mio_love"):
        mods["mio_love"] = True

def calc_mods(char_name, item_name, opp_char_name, opp_item_name):
    mods = {"atk_pct": 0, "crit_pp": 0, "eva_pp": 0, "def": 0, "spd": 0, "msgs": [], "mio_love": False}

    apply_effect(mods, RELATION_EFFECTS.get((char_name, opp_char_name)))

    ie = ITEM_EFFECTS.get(char_name)
    if ie and item_name in ie[0]:
        apply_effect(mods, ie[1])

    if char_name == "西园美鱼" and item_name == "情书":
        apply_effect(mods, {"msg": "美鱼：这封信，我会好好研究的。", "atk_pct": 10, "eva_pp": 3, "mio_love": True})

    for egg in COMBO_EGGS:
        if egg["who_char"] != char_name or egg["opp_char"] != opp_char_name:
            continue
        items = egg["who_item"]
        if isinstance(items, str):
            items = [items]
        if item_name not in items:
            continue
        if egg.get("target") == "self":
            apply_effect(mods, egg)
        elif egg.get("opp_atk_pct"):
            mods["msgs"].append(egg["msg"])
            mods["atk_pct"] += egg["opp_atk_pct"]

    mods["atk_pct"] = max(ATK_CAP_LOW, min(ATK_CAP_HIGH, mods["atk_pct"]))
    mods["crit_pp"] = min(CRIT_CAP, mods["crit_pp"])
    mods["eva_pp"] = min(EVA_CAP, mods["eva_pp"])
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

    p0["mods"] = calc_mods(p0["char"], p0["item"], p1["char"], p1["item"])
    p1["mods"] = calc_mods(p1["char"], p1["item"], p0["char"], p0["item"])

    for me, opp in ((p0, p1), (p1, p0)):
        if me["char"] == "能美·库特莉亚芙卡" and me["item"] == "情书" and opp["char"] == "来谷唯湖":
            opp["mods"]["atk_pct"] = max(ATK_CAP_LOW, opp["mods"]["atk_pct"] - 30)
            opp["mods"]["msgs"].append("💥彩蛋：来谷被库特的情书萌晕，心跳加速，攻击-30%！")
            me["mods"]["msgs"].append("💌彩蛋：库特的情书让来谷陷入混乱！")

    first = decide_first(p0, p1)
    room["battle"] = {"players": [p0, p1], "first": first, "turn_step": 0, "round": 1}
    room["phase"] = "fighting"
    room["next_attack_time"] = time.time() + OPENING_DELAY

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
        base *= LOVE_LETTER_MIO if atk["debuff_25"] else LOVE_LETTER_NORMAL

    crit_mult = 1.5 if is_crit else 1.0
    counter_mult = get_counter_multiplier(atk_item, dfd_item)
    def_val = dfd_char["def"] + dfd["mods"]["def"]
    def_factor = 1 - def_val / DEF_DIVISOR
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
        extra += " 💔攻-20%" if atk["debuff_25"] else " 💔攻-15%"

    room["log"].append(
        f"第{b['round']}回合：{atk['name']}({atk['char']})用【{atk_item['name']}】"
        f"打 {dfd['name']}({dfd['char']})：{dmg}伤害{extra}，剩余HP {dfd['hp']}"
    )

    if atk_item.get("effect") == "love_letter" and dfd["hp"] > 0 and not dfd["debuffed"]:
        dfd["debuffed"] = True
        dfd["debuff_25"] = bool(atk["mods"].get("mio_love"))
        pct = 20 if dfd["debuff_25"] else 15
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
