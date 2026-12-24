"""台南美食大富翁。單檔可執行：python main.py

只使用 Python 標準庫。棋盤、規則、推薦與畫面都在這個檔案裡。
店家資料優先讀取同目錄 data/tainan_foods.json；檔案不存在時改用內建資料。

外部 JSON 若要自行補齊，欄位如下：
- title: str
- categories: list[str]
- shops[]: id, name, category, area, intro, specialty, price, on_board
- cells: 剛好 24 格，index 為 0 到 23。
  type 只能是 start、food、quest、chance、rest。
  food 格的 shop_id 必須對到 shops[].id；其他格 shop_id 應為 null。
  另有 name、board_name。
- quests[]: id, title, desc, points, require
  require 可為 null，或下列其中一種：
  {"type": "count", "count": 整數}
  {"type": "category", "category": "類型名稱", "count": 整數}
  {"type": "shop", "shop_id": "店家 id"}
- chances[]: id, text，以及選擇性的 points（整數）、move（整數）、skip（true/false）
"""

from __future__ import annotations

import json
import random
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Callable


# ---------------------------------------------------------------------------
# 規則常數
# ---------------------------------------------------------------------------

PASS_BONUS = 20
REST_BONUS = 8
START_REST_BONUS = 10
COLLECT_BONUS = 10
REVISIT_BONUS = 4
CHAIN_MOVE_LIMIT = 3

CELL_TYPES = ("start", "food", "quest", "chance", "rest")

TYPE_STYLE: dict[str, dict[str, str]] = {
    "start": {"fill": "#8C2F2F", "ink": "#FFF8E7", "mark": "起點"},
    "food": {"fill": "#E07A3D", "ink": "#2B2118", "mark": "美食"},
    "quest": {"fill": "#2F6F62", "ink": "#F4FBF8", "mark": "任務"},
    "chance": {"fill": "#D4A017", "ink": "#2B2118", "mark": "機會"},
    "rest": {"fill": "#5E7088", "ink": "#F4F7FB", "mark": "休息"},
}

KIND_NAME = {
    "start": "起點",
    "food": "美食格",
    "quest": "任務格",
    "chance": "機會格",
    "rest": "休息格",
}

DISCLAIMER = "※ 模擬推薦：只比對本機美食資料，沒有連線任何 AI 或網路服務。"

DEFAULT_PATH = Path(__file__).resolve().parent / "data" / "tainan_foods.json"

RULES = """\
台南美食大富翁

1. 從赤崁樓起點出發，按「擲骰子」走出 1 到 6 格。棋子依順時針在 24 格上移動。
2. 格子顏色：橘色是美食、綠色是任務、黃色是機會、藍灰色是休息、深紅色是起點。
3. 停在美食格會看到店家介紹、特色餐點與參考價格。按「收藏美食」收入護照，第一次 +10 點；已經收藏過再按一次，視為再次品嚐 +4 點。
4. 停在任務格會抽到一張簡單任務。條件夠了就按「完成任務」拿點數；條件不夠可以按「先離開這裡」，之後再來。
5. 停在機會格會立刻結算：加減點數、前進、後退，或讓你下一次暫停。
6. 停在休息格可以歇腳並獲得點數。順時針走完一圈、經過赤崁樓時，另得巡禮獎金 20 點。
7. 「美食護照」可隨時查看已收藏的店、點數與數量。這些資料在這一局遊戲中會一直留著，直到你按「重新開始」或關閉程式。
8. 「模擬推薦」只使用本機的店家資料，依照你選的類型挑店。它不是連線 AI。
9. 點棋盤上的格子可以預覽名稱與說明，不會因此移動。
10. 參考價格只供遊戲使用，實際以店家為準。集滿 8 家與集滿棋盤上全部美食時，會出現巡禮提示，遊戲仍可繼續。
"""


# 與 data/tainan_foods.json 相同的內建資料。外部檔缺失時使用這份。
FALLBACK_JSON = r"""
{
  "title": "台南美食大富翁",
  "categories": ["麵食", "湯品", "米食", "炸物", "小吃", "甜點"],
  "shops": [
    {
      "id": "duxiaoyue",
      "name": "度小月擔仔麵",
      "category": "麵食",
      "area": "中正商圈",
      "intro": "府城代表性擔仔麵。小碗油麵淋上鮮甜湯頭，再配上蝦仁與肉燥，是許多人認識台南的第一口。",
      "specialty": "擔仔麵、蝦仁肉圓",
      "price": "約 70–150 元",
      "on_board": true
    },
    {
      "id": "atang",
      "name": "阿堂鹹粥",
      "category": "湯品",
      "area": "保安路",
      "intro": "以鮮蚵鹹粥聞名，粥身綿密、海鮮甜味明顯。早起排隊是許多在地人的日常。",
      "specialty": "鮮蚵鹹粥、魚粥",
      "price": "約 80–140 元",
      "on_board": true
    },
    {
      "id": "zhou",
      "name": "周氏蝦捲",
      "category": "炸物",
      "area": "國華街",
      "intro": "外皮酥、裡頭滿滿蝦仁與蔬餡。剛起鍋時最對味，常與魚羹、米血一起點。",
      "specialty": "蝦捲、魚羹",
      "price": "約 50–100 元",
      "on_board": true
    },
    {
      "id": "wenzhang",
      "name": "文章牛肉湯",
      "category": "湯品",
      "area": "府前路一帶",
      "intro": "清爽牛肉湯配上現切溫體牛肉，早餐時段尤其熱鬧。湯頭乾淨，是府城牛肉湯的經典之一。",
      "specialty": "牛肉湯、溫體牛肉",
      "price": "約 130–250 元",
      "on_board": true
    },
    {
      "id": "qiujia",
      "name": "邱家小卷米粉",
      "category": "麵食",
      "area": "國華街、保安路附近",
      "intro": "小卷煎得乾香，米粉吸飽海鮮湯。想一次吃到麵線與米粉口感，可以留意店家當日供應。",
      "specialty": "小卷米粉、小卷麵線",
      "price": "約 90–160 元",
      "on_board": true
    },
    {
      "id": "fusheng",
      "name": "富盛號碗粿",
      "category": "米食",
      "area": "國華街",
      "intro": "碗粿米漿蒸得軟嫩，淋上醬汁與蒜泥後鹹香平衡。一口接著一口，很適合邊走邊吃。",
      "specialty": "碗粿",
      "price": "約 40–70 元",
      "on_board": true
    },
    {
      "id": "aming",
      "name": "阿明豬心冬粉",
      "category": "麵食",
      "area": "保安路",
      "intro": "冬粉搭配豬心、豬肝等內臟，湯頭濃郁。第一次品嚐可以先從冬粉與湯開始。",
      "specialty": "豬心冬粉、綜合湯",
      "price": "約 90–180 元",
      "on_board": true
    },
    {
      "id": "yiwei",
      "name": "一味品碗粿",
      "category": "米食",
      "area": "海安路",
      "intro": "海安路常見的碗粿選擇，醬汁、蒜泥與辣油可以依口味調整。",
      "specialty": "碗粿、米糕",
      "price": "約 40–80 元",
      "on_board": true
    },
    {
      "id": "linfish",
      "name": "林家魚皮",
      "category": "小吃",
      "area": "國華街",
      "intro": "魚皮口感滑脆，搭配蒜蓉與醬汁，是國華街很有記憶點的涼食小吃。",
      "specialty": "魚皮、綜合涼菜",
      "price": "約 40–90 元",
      "on_board": true
    },
    {
      "id": "jipin",
      "name": "集品蝦仁飯",
      "category": "米食",
      "area": "中正路一帶",
      "intro": "蝦仁炒得鮮甜，蓋在熱騰騰的白飯上。簡單，但很能代表府城小吃的滋味。",
      "specialty": "蝦仁飯、蝦仁湯",
      "price": "約 70–130 元",
      "on_board": true
    },
    {
      "id": "asong",
      "name": "阿松割包",
      "category": "小吃",
      "area": "保安路附近",
      "intro": "刈包麵皮鬆軟，夾上肉燥、酸菜與花生粉，甜鹹交錯。",
      "specialty": "刈包、四神湯",
      "price": "約 50–100 元",
      "on_board": true
    },
    {
      "id": "xiuan",
      "name": "修安扁擔麵",
      "category": "麵食",
      "area": "國華街附近",
      "intro": "扁擔麵的麵條有嚼勁，配上青菜與湯頭，是在地人常回訪的一碗。",
      "specialty": "扁擔麵、湯餃",
      "price": "約 60–120 元",
      "on_board": true
    },
    {
      "id": "liande",
      "name": "連得堂煎餅",
      "category": "甜點",
      "area": "中正路",
      "intro": "古早味煎餅外皮薄脆，內餡甜香。適合當巡禮中途的甜點休息。",
      "specialty": "煎餅",
      "price": "約 40–90 元",
      "on_board": true
    },
    {
      "id": "acun",
      "name": "阿村牛肉湯",
      "category": "湯品",
      "area": "長榮路、牛肉湯聚集區",
      "intro": "另一家常被提起的牛肉湯。湯色清、牛肉軟，適合和文章牛肉湯比較看看自己的喜好。",
      "specialty": "牛肉湯、牛肉爐",
      "price": "約 130–250 元",
      "on_board": true
    },
    {
      "id": "coffin",
      "name": "棺材板",
      "category": "炸物",
      "area": "赤崁樓、中正商圈",
      "intro": "厚吐司挖空、炸得酥脆，再填入奶香濃湯料。是台南很有故事的創意小吃。",
      "specialty": "棺材板",
      "price": "約 60–120 元",
      "on_board": true
    },
    {
      "id": "wumiao",
      "name": "武廟肉圓",
      "category": "米食",
      "area": "祀典武廟附近",
      "intro": "肉圓皮晶瑩，餡料有肉與筍。這家不在棋盤上，只會出現在模擬推薦裡。",
      "specialty": "肉圓",
      "price": "約 40–80 元",
      "on_board": false
    },
    {
      "id": "yetofu",
      "name": "葉氏豆花",
      "category": "甜點",
      "area": "國華街附近",
      "intro": "豆花口感細緻，糖水與配料可以自己選。此店不在棋盤上，供模擬推薦使用。",
      "specialty": "豆花",
      "price": "約 40–80 元",
      "on_board": false
    },
    {
      "id": "anpingtofu",
      "name": "安平豆花",
      "category": "甜點",
      "area": "安平",
      "intro": "逛安平時常見的豆花選擇，清涼解膩。此店不在棋盤上，供模擬推薦使用。",
      "specialty": "豆花、仙草",
      "price": "約 35–70 元",
      "on_board": false
    }
  ],
  "cells": [
    {"index": 0, "type": "start", "name": "赤崁樓起點", "board_name": "赤崁樓", "shop_id": null},
    {"index": 1, "type": "food", "name": "度小月擔仔麵", "board_name": "度小月", "shop_id": "duxiaoyue"},
    {"index": 2, "type": "food", "name": "阿堂鹹粥", "board_name": "阿堂鹹粥", "shop_id": "atang"},
    {"index": 3, "type": "quest", "name": "美食任務", "board_name": "美食任務", "shop_id": null},
    {"index": 4, "type": "food", "name": "周氏蝦捲", "board_name": "周氏蝦捲", "shop_id": "zhou"},
    {"index": 5, "type": "chance", "name": "機會", "board_name": "機會", "shop_id": null},
    {"index": 6, "type": "food", "name": "文章牛肉湯", "board_name": "文章牛肉", "shop_id": "wenzhang"},
    {"index": 7, "type": "food", "name": "邱家小卷米粉", "board_name": "小卷米粉", "shop_id": "qiujia"},
    {"index": 8, "type": "rest", "name": "海安歇腳", "board_name": "海安歇腳", "shop_id": null},
    {"index": 9, "type": "food", "name": "富盛號碗粿", "board_name": "富盛號", "shop_id": "fusheng"},
    {"index": 10, "type": "food", "name": "阿明豬心冬粉", "board_name": "豬心冬粉", "shop_id": "aming"},
    {"index": 11, "type": "quest", "name": "美食任務", "board_name": "美食任務", "shop_id": null},
    {"index": 12, "type": "food", "name": "一味品碗粿", "board_name": "一味品", "shop_id": "yiwei"},
    {"index": 13, "type": "chance", "name": "機會", "board_name": "機會", "shop_id": null},
    {"index": 14, "type": "food", "name": "林家魚皮", "board_name": "林家魚皮", "shop_id": "linfish"},
    {"index": 15, "type": "food", "name": "集品蝦仁飯", "board_name": "蝦仁飯", "shop_id": "jipin"},
    {"index": 16, "type": "quest", "name": "美食任務", "board_name": "美食任務", "shop_id": null},
    {"index": 17, "type": "food", "name": "阿松割包", "board_name": "阿松割包", "shop_id": "asong"},
    {"index": 18, "type": "food", "name": "修安扁擔麵", "board_name": "扁擔麵", "shop_id": "xiuan"},
    {"index": 19, "type": "rest", "name": "孔廟歇腳", "board_name": "孔廟歇腳", "shop_id": null},
    {"index": 20, "type": "food", "name": "連得堂煎餅", "board_name": "連得堂", "shop_id": "liande"},
    {"index": 21, "type": "chance", "name": "機會", "board_name": "機會", "shop_id": null},
    {"index": 22, "type": "food", "name": "阿村牛肉湯", "board_name": "阿村牛肉", "shop_id": "acun"},
    {"index": 23, "type": "food", "name": "棺材板", "board_name": "棺材板", "shop_id": "coffin"}
  ],
  "quests": [
    {
      "id": "thanks",
      "title": "向老闆說聲好吃",
      "desc": "想像你認真吃完，並向攤販說一聲謝謝。",
      "points": 10,
      "require": null
    },
    {
      "id": "walk",
      "title": "漫步中正商圈",
      "desc": "在起點附近放慢腳步，把這趟巡禮記在心裡。",
      "points": 12,
      "require": null
    },
    {
      "id": "noodle",
      "title": "麵食初體驗",
      "desc": "護照裡至少要有 1 家麵食。",
      "points": 20,
      "require": {"type": "category", "category": "麵食", "count": 1}
    },
    {
      "id": "soup",
      "title": "湯品雙饗",
      "desc": "收藏至少 2 家湯品。",
      "points": 25,
      "require": {"type": "category", "category": "湯品", "count": 2}
    },
    {
      "id": "rice",
      "title": "米食收藏家",
      "desc": "收藏至少 2 家米食。",
      "points": 22,
      "require": {"type": "category", "category": "米食", "count": 2}
    },
    {
      "id": "three",
      "title": "小吃巡禮",
      "desc": "護照累積至少 3 道美食。",
      "points": 30,
      "require": {"type": "count", "count": 3}
    },
    {
      "id": "sweet",
      "title": "來點甜頭",
      "desc": "收藏甜點「連得堂煎餅」。",
      "points": 18,
      "require": {"type": "shop", "shop_id": "liande"}
    },
    {
      "id": "fried",
      "title": "酥脆任務",
      "desc": "收藏至少 1 家炸物。",
      "points": 16,
      "require": {"type": "category", "category": "炸物", "count": 1}
    }
  ],
  "chances": [
    {"id": "tea", "text": "店家請你喝一杯古早味紅茶。", "points": 12},
    {"id": "rain", "text": "突然下雨，你躲進騎樓，順手休息。", "points": 6},
    {"id": "alley", "text": "轉進人較少的巷子，發現順路的小吃氣味。", "points": 8},
    {"id": "map", "text": "在地朋友畫了一張美食地圖給你。", "points": 15},
    {"id": "full", "text": "點太多重複的小菜，口袋稍微縮水。", "points": -6},
    {"id": "queue", "text": "排隊排到腿軟，點數小扣一點。", "points": -4},
    {"id": "forward", "text": "在地朋友帶路，再前進 2 格。", "move": 2},
    {"id": "back", "text": "走神轉錯彎，退回 1 格。", "move": -1},
    {"id": "rest_next", "text": "明天想睡飽一點，下一回合暫停行動。", "skip": true, "points": 3}
  ]
}
"""


# ---------------------------------------------------------------------------
# 資料載入與驗證
# ---------------------------------------------------------------------------

def load_catalog(path: str | Path | None = None) -> dict[str, Any]:
    """讀取 JSON，確認棋盤、店家與任務彼此對得起來。

    未指定路徑且 data/tainan_foods.json 不存在時，改用內建資料。
    檔案存在但格式或內容不合法時，丟出清楚的錯誤，不靜默覆蓋。
    """
    data_path = Path(path) if path is not None else DEFAULT_PATH
    used_fallback = False
    if not data_path.is_file():
        if path is not None:
            raise FileNotFoundError(
                f"找不到美食資料檔：{data_path}\n"
                "請確認路徑，或不要指定路徑，讓程式改用內建的台南美食資料。"
            )
        catalog: dict[str, Any] = json.loads(FALLBACK_JSON)
        used_fallback = True
    else:
        try:
            with data_path.open(encoding="utf-8") as file:
                catalog = json.load(file)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"無法解析 {data_path.name}：第 {exc.lineno} 行 JSON 格式錯誤（{exc.msg}）。\n"
                "請依 main.py 開頭註解補齊 title、categories、shops、cells、quests、chances。"
            ) from exc
        except OSError as exc:
            raise OSError(f"無法讀取美食資料檔 {data_path}：{exc}") from exc
    if not isinstance(catalog, dict):
        raise ValueError("美食資料的最外層必須是 JSON 物件。")
    _validate(catalog)
    catalog["shops_by_id"] = {shop["id"]: shop for shop in catalog["shops"]}
    catalog["_source"] = "fallback" if used_fallback else str(data_path)
    return catalog


def _require_fields(item: dict[str, Any], fields: tuple[str, ...], label: str) -> None:
    missing = [field for field in fields if field not in item]
    if missing:
        joined = "、".join(missing)
        raise ValueError(f"{label} 缺少欄位：{joined}。")


def _validate(catalog: dict[str, Any]) -> None:
    shops = catalog.get("shops")
    cells = catalog.get("cells")
    if not isinstance(shops, list) or not shops:
        raise ValueError("美食資料缺少店家清單 shops。每家需要 id、name、category、area、intro、specialty、price、on_board。")
    if not isinstance(cells, list) or len(cells) != 24:
        raise ValueError("棋盤 cells 必須剛好有 24 格。")
    if not isinstance(catalog.get("categories"), list) or not catalog["categories"]:
        raise ValueError("美食資料缺少 categories，請至少列出一個美食類型。")
    if not isinstance(catalog.get("quests"), list) or not catalog["quests"]:
        raise ValueError("美食資料缺少 quests。每張任務需要 id、title、desc、points、require。")
    if not isinstance(catalog.get("chances"), list) or not catalog["chances"]:
        raise ValueError("美食資料缺少 chances。每張機會至少需要 id、text。")

    shop_ids: list[str] = []
    for shop in shops:
        if not isinstance(shop, dict):
            raise ValueError("shops 裡的每一筆都必須是物件。")
        _require_fields(shop, ("id", "name", "category", "area", "intro", "specialty", "price", "on_board"), f"店家「{shop.get('name', '?')}」")
        shop_ids.append(shop["id"])
    if len(shop_ids) != len(set(shop_ids)):
        raise ValueError("店家編號 id 不可重複。")
    shop_id_set = set(shop_ids)

    indexes = []
    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError("cells 裡的每一筆都必須是物件。")
        _require_fields(cell, ("index", "type", "name", "shop_id"), f"格子「{cell.get('name', '?')}」")
        indexes.append(cell["index"])
    if indexes != list(range(24)):
        raise ValueError("棋盤格子編號必須是 0 到 23，且由小到大。")

    for cell in cells:
        if cell["type"] not in CELL_TYPES:
            raise ValueError(
                f"未知的格子類型：{cell['type']}。只能是 start、food、quest、chance、rest。"
            )
        shop_id = cell.get("shop_id")
        if cell["type"] == "food":
            if shop_id not in shop_id_set:
                raise ValueError(f"{cell['name']} 是美食格，但 shop_id「{shop_id}」沒有對應的店家。")
        elif shop_id:
            raise ValueError(f"{cell['name']} 不是美食格，不應綁定店家。")

    for quest in catalog["quests"]:
        if not isinstance(quest, dict):
            raise ValueError("quests 裡的每一筆都必須是物件。")
        _require_fields(quest, ("id", "title", "desc", "points", "require"), f"任務「{quest.get('title', '?')}」")
        require = quest.get("require")
        if not require:
            continue
        if not isinstance(require, dict) or "type" not in require:
            raise ValueError(f"任務「{quest['title']}」的 require 必須是 null，或含有 type 的物件。")
        kind = require["type"]
        if kind == "count" and "count" not in require:
            raise ValueError(f"任務「{quest['title']}」的 count 條件缺少 count。")
        if kind == "category" and ("category" not in require or "count" not in require):
            raise ValueError(f"任務「{quest['title']}」的 category 條件缺少 category 或 count。")
        if kind == "shop" and require.get("shop_id") not in shop_id_set:
            raise ValueError(f"任務「{quest['title']}」指向不存在的店家。")
        if kind not in ("count", "category", "shop"):
            raise ValueError(f"任務「{quest['title']}」的條件類型無法辨識：{kind}。")

    for card in catalog["chances"]:
        if not isinstance(card, dict):
            raise ValueError("chances 裡的每一筆都必須是物件。")
        _require_fields(card, ("id", "text"), "機會卡")


def board_food_ids(catalog: dict[str, Any]) -> list[str]:
    """棋盤上美食格的店家編號，依繞行順序排列。"""
    return [cell["shop_id"] for cell in catalog["cells"] if cell["type"] == "food"]


def describe_cell(catalog: dict[str, Any], index: int) -> str:
    """給側欄預覽用的格子說明。點格子不會移動棋子。"""
    cell = catalog["cells"][index]
    lines = [f"第 {index + 1} 格・{KIND_NAME[cell['type']]}", cell["name"]]
    if cell["type"] == "food":
        shop = catalog["shops_by_id"][cell["shop_id"]]
        lines.append(f"{shop['category']}｜{shop['area']}｜{shop['price']}")
        lines.append(f"特色：{shop['specialty']}")
    elif cell["type"] == "quest":
        lines.append("走到這裡會抽一張簡單的美食任務。")
    elif cell["type"] == "chance":
        lines.append("走到這裡會抽一張機會，可能加減點數或移動。")
    elif cell["type"] == "rest":
        lines.append("走到這裡可以歇腳，並獲得少量點數。")
    else:
        lines.append("從這裡出發。順向走完一圈再經過時，可領巡禮獎金。")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 遊戲規則
# ---------------------------------------------------------------------------

class Game:
    """大富翁規則：骰子、移動、收藏、任務與機會。不含畫面。"""

    def __init__(self, catalog: dict[str, Any], rng: random.Random | None = None) -> None:
        self.catalog = catalog
        self.cells: list[dict[str, Any]] = catalog["cells"]
        self.shops: dict[str, dict[str, Any]] = catalog["shops_by_id"]
        self.quests: list[dict[str, Any]] = catalog["quests"]
        self.chances: list[dict[str, Any]] = catalog["chances"]
        self.board_shop_ids = board_food_ids(catalog)
        self.rng = rng or random.Random()
        self.position = 0
        self.points = 30
        self.collected: list[str] = []
        self.pending: dict[str, Any] | None = None
        self.skip_next = False
        self.last_dice: int | None = None
        self.last_quest_id: str | None = None
        self.last_chance_id: str | None = None
        self.rolls = 0
        self.quests_completed = 0
        self.chances_drawn = 0
        self.message = "從赤崁樓出發。按下「擲骰子」開始這趟府城巡禮。"
        self.reset()

    def reset(self) -> None:
        self.position = 0
        self.points = 30
        self.collected = []
        self.pending = None
        self.skip_next = False
        self.last_dice = None
        self.last_quest_id = None
        self.last_chance_id = None
        self.rolls = 0
        self.quests_completed = 0
        self.chances_drawn = 0
        self.message = "從赤崁樓出發。按下「擲骰子」開始這趟府城巡禮。"

    @property
    def collected_count(self) -> int:
        return len(self.collected)

    @property
    def board_shop_count(self) -> int:
        return len(self.board_shop_ids)

    def current_cell(self) -> dict[str, Any]:
        return self.cells[self.position]

    def can_roll(self) -> bool:
        return self.pending is None

    def roll_dice(self) -> int:
        self.last_dice = self.rng.randint(1, 6)
        self.rolls += 1
        return self.last_dice

    def move_one(self, direction: int = 1) -> list[str]:
        """移動一格。順向經過起點時發放巡禮獎金。"""
        if direction not in (1, -1):
            raise ValueError("方向只能是 1 或 -1。")
        self.position = (self.position + direction) % 24
        notes: list[str] = []
        if direction > 0 and self.position == 0:
            gained = self.add_points(PASS_BONUS)
            notes.append(f"經過赤崁樓，巡禮獎金 +{gained} 點。")
        return notes

    def add_points(self, delta: int) -> int:
        before = self.points
        self.points = max(0, self.points + delta)
        return self.points - before

    def resolve_landing(self) -> dict[str, Any]:
        cell = self.current_cell()
        kind = cell["type"]
        extra_move = 0
        if kind == "food":
            shop = self.shops[cell["shop_id"]]
            already = shop["id"] in self.collected
            self.pending = {"kind": "food", "shop_id": shop["id"]}
            text = self.format_shop(shop, already)
        elif kind == "quest":
            quest = self.draw_quest()
            self.pending = {"kind": "quest", "quest": quest}
            text = self.format_quest(quest)
        elif kind == "chance":
            card, extra_move = self.apply_chance()
            text = self.format_chance(card)
        elif kind == "rest":
            gained = self.add_points(REST_BONUS)
            text = (
                f"【{cell['name']}】\n"
                "找張椅子坐下，喝口茶再出發。\n"
                f"歇腳獎勵 +{gained} 點。"
            )
        elif kind == "start":
            gained = self.add_points(START_REST_BONUS)
            text = (
                "【赤崁樓起點】\n"
                "你站回這趟巡禮的起點。\n"
                f"歇腳獎勵 +{gained} 點。\n"
                "順向走完一圈、經過起點時，另外還有巡禮獎金。"
            )
        else:
            text = cell["name"]
        self.message = text
        return {"text": text, "extra_move": extra_move, "cell": cell}

    def format_shop(self, shop: dict[str, Any], already: bool) -> str:
        if already:
            action = f"這家已經在護照裡。再按一次「收藏美食」可再次品嚐（+{REVISIT_BONUS} 點）。"
        else:
            action = f"按下「收藏美食」可收入護照，並獲得 {COLLECT_BONUS} 點。"
        return (
            f"【{shop['name']}】\n"
            f"{action}\n"
            f"類型：{shop['category']}｜區域：{shop['area']}\n"
            f"特色餐點：{shop['specialty']}\n"
            f"參考價格：{shop['price']}（價格會隨店家調整）\n"
            f"介紹：{shop['intro']}"
        )

    def draw_quest(self) -> dict[str, Any]:
        pool = [quest for quest in self.quests if quest["id"] != self.last_quest_id]
        quest = self.rng.choice(pool or self.quests)
        self.last_quest_id = quest["id"]
        return quest

    def format_quest(self, quest: dict[str, Any]) -> str:
        ok, reason = self.requirement_status(quest)
        if ok:
            hint = f"條件已達成。按下「完成任務」可獲得 {quest['points']} 點。"
        else:
            hint = f"目前還不能完成：{reason}\n可按「先離開這裡」繼續移動，之後再來。"
        return (
            f"【美食任務】{quest['title']}\n"
            f"{quest['desc']}\n"
            f"完成獎勵：{quest['points']} 點\n"
            f"{hint}"
        )

    def requirement_status(self, quest: dict[str, Any]) -> tuple[bool, str]:
        require = quest.get("require")
        if not require:
            return True, ""
        kind = require["type"]
        if kind == "count":
            current = self.collected_count
            needed = int(require["count"])
            if current >= needed:
                return True, ""
            return False, f"護照目前 {current} 道，還差 {needed - current} 道。"
        if kind == "category":
            current = self.count_category(require["category"])
            needed = int(require["count"])
            if current >= needed:
                return True, ""
            return False, f"{require['category']}目前 {current} 家，需要 {needed} 家。"
        if kind == "shop":
            shop = self.shops[require["shop_id"]]
            if require["shop_id"] in self.collected:
                return True, ""
            return False, f"還沒收藏「{shop['name']}」。"
        return False, "任務條件無法辨識。"

    def count_category(self, category: str) -> int:
        return sum(
            1
            for shop_id in self.collected
            if self.shops[shop_id]["category"] == category
        )

    def apply_chance(self) -> tuple[dict[str, Any], int]:
        pool = [card for card in self.chances if card["id"] != self.last_chance_id]
        card = dict(self.rng.choice(pool or self.chances))
        self.last_chance_id = card["id"]
        self.chances_drawn += 1
        delta = int(card.get("points", 0))
        card["actual_points"] = self.add_points(delta) if delta else 0
        if card.get("skip"):
            self.skip_next = True
        return card, int(card.get("move", 0))

    def format_chance(self, card: dict[str, Any]) -> str:
        lines = ["【機會】", card["text"]]
        actual = card.get("actual_points", 0)
        if card.get("points"):
            lines.append(f"點數變化：{actual:+d}（目前 {self.points} 點）。")
        if card.get("move"):
            direction = "前進" if card["move"] > 0 else "後退"
            lines.append(f"接著{direction} {abs(card['move'])} 格。")
        if card.get("skip"):
            lines.append("下一次按下擲骰子時會暫停行動。")
        return "\n".join(lines)

    def collect_current(self) -> dict[str, Any]:
        if not self.pending or self.pending.get("kind") != "food":
            return {
                "ok": False,
                "message": "現在沒有可收藏的店家。請停在美食格，再按「收藏美食」。",
            }
        shop = self.shops[self.pending["shop_id"]]
        if shop["id"] in self.collected:
            gained = self.add_points(REVISIT_BONUS)
            self.pending = None
            text = f"再次品嚐「{shop['name']}」，獲得 {gained} 點。這家原本就在護照裡。"
            self.message = text
            return {"ok": True, "kind": "revisit", "shop": shop, "points": gained, "text": text}

        self.collected.append(shop["id"])
        gained = self.add_points(COLLECT_BONUS)
        self.pending = None
        milestone = None
        if self.collected_count == self.board_shop_count:
            milestone = "all"
        elif self.collected_count == 8:
            milestone = "eight"
        text = f"「{shop['name']}」已收入美食護照，獲得 {gained} 點。"
        self.message = text
        return {
            "ok": True,
            "kind": "new",
            "shop": shop,
            "points": gained,
            "text": text,
            "milestone": milestone,
        }

    def complete_quest(self) -> dict[str, Any]:
        if not self.pending or self.pending.get("kind") != "quest":
            return {
                "ok": False,
                "message": "現在沒有美食任務。請走到任務格後再完成。",
            }
        quest = self.pending["quest"]
        ok, reason = self.requirement_status(quest)
        if not ok:
            return {"ok": False, "message": f"任務還沒完成。{reason}"}
        gained = self.add_points(int(quest["points"]))
        self.quests_completed += 1
        self.pending = None
        text = f"完成任務「{quest['title']}」，獲得 {gained} 點。"
        self.message = text
        return {"ok": True, "text": text, "quest": quest, "points": gained}

    def leave_cell(self) -> dict[str, Any]:
        if not self.pending:
            return {"ok": False, "message": "目前沒有待處理的事情，可以直接擲骰子。"}
        kind = self.pending["kind"]
        self.pending = None
        if kind == "food":
            text = "你先離開這家店，這次沒有寫進護照。"
        else:
            text = "你先把任務放著，這次沒有獲得任務點數。"
        self.message = text
        return {"ok": True, "text": text}

    def passport_rows(self) -> list[str]:
        if not self.collected:
            return ["還沒有收藏。走到美食格後，按「收藏美食」。"]
        rows = []
        for number, shop_id in enumerate(self.collected, start=1):
            shop = self.shops[shop_id]
            rows.append(
                f"{number}. {shop['name']}（{shop['category']}）"
                f"｜{shop['specialty']}｜{shop['price']}"
            )
        return rows


def recommendation_text(
    catalog: dict[str, Any],
    category: str,
    collected_ids: list[str],
    limit: int = 3,
    rng: random.Random | None = None,
) -> str:
    """用本地店家資料模擬推薦。不會連線，也不是真正的 AI 服務。"""
    picker: random.Random | Any = rng or random
    collected = set(collected_ids)
    pool = [shop for shop in catalog["shops"] if shop["category"] == category]
    if not pool:
        return (
            f"【模擬推薦】類型：{category}\n"
            f"{DISCLAIMER}\n\n"
            "本地資料裡沒有這個類型的店家。"
        )

    ranked = sorted(
        pool,
        key=lambda shop: (
            0 if shop["id"] not in collected else 1,
            0 if shop.get("on_board") else 1,
            picker.random(),
        ),
    )
    chosen = ranked[:limit]
    lines = [
        f"【模擬推薦】類型：{category}",
        DISCLAIMER,
        "排序原則：同類型才會入選；還沒收藏的店家優先；棋盤上的店家略為優先。",
        "同一條件下會加入少量隨機，所以每次按下按鈕，順序可能略有不同。",
        "",
    ]
    for index, shop in enumerate(chosen, start=1):
        place = "在棋盤上" if shop.get("on_board") else "不在棋盤上，僅供參考"
        if shop["id"] in collected:
            reason = "符合你選的類型，而且已經在護照中，適合回訪。"
        else:
            reason = "符合你選的類型，也還沒收入護照。"
        lines.append(f"{index}. {shop['name']}（{place}）")
        lines.append(f"   區域：{shop['area']}")
        lines.append(f"   特色餐點：{shop['specialty']}")
        lines.append(f"   參考價格：{shop['price']}")
        lines.append(f"   推薦理由：{reason}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# 棋盤
# ---------------------------------------------------------------------------

def _edges(start: int, length: int, parts: int) -> list[int]:
    return [start + round(index * length / parts) for index in range(parts + 1)]


class BoardCanvas(tk.Canvas):
    """用 Canvas 畫 24 格順時針環狀棋盤，並標出玩家位置。"""

    def __init__(
        self,
        master: tk.Misc,
        cells: list[dict[str, Any]],
        on_select: Callable[[int], None],
        font_family: str,
    ) -> None:
        super().__init__(
            master,
            bg="#4A2E1C",
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.cells = cells
        self.on_select = on_select
        self.font_family = font_family
        self.rects: list[tuple[int, int, int, int]] = []
        self.token_index = 0
        self._size = (0, 0)
        self._overlay = ("—", "從赤崁樓出發")
        self._center_box = (0, 0, 0, 0)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", self._on_click)

    def set_overlay(self, dice_text: str, info_text: str) -> None:
        overlay = (dice_text, info_text)
        if overlay == self._overlay:
            return
        self._overlay = overlay
        if self._size[0] > 1:
            self.redraw()

    def place_token(self, index: int) -> None:
        self.token_index = index
        if self._size[0] > 1:
            self.redraw()

    def _on_configure(self, event: tk.Event) -> None:
        if event.widget is not self:
            return
        size = (event.width, event.height)
        if size == self._size or event.width < 40 or event.height < 40:
            return
        self._size = size
        self.redraw()

    def _on_click(self, event: tk.Event) -> None:
        for index, (left, top, right, bottom) in enumerate(self.rects):
            if left <= event.x <= right and top <= event.y <= bottom:
                self.on_select(index)
                return

    def redraw(self) -> None:
        width, height = self._size
        if width < 40 or height < 40:
            return
        self.delete("all")
        self.rects = self._layout(width, height)
        for index, rect in enumerate(self.rects):
            self._draw_cell(index, rect)
        self._draw_center()
        self._draw_token()

    def _layout(self, width: int, height: int) -> list[tuple[int, int, int, int]]:
        """外圈是 7×7 格子的邊，中間 5×5 留給標題。四角只畫一次。

        編號由左下角順時針：底邊 0–6、右邊 7–11、頂邊 12–18、左邊 19–23。
        """
        pad = 12
        x_edges = _edges(pad, max(1, width - pad * 2), 7)
        y_edges = _edges(pad, max(1, height - pad * 2), 7)
        rects: list[tuple[int, int, int, int] | None] = [None] * 24
        for index in range(7):
            rects[index] = (x_edges[index], y_edges[6], x_edges[index + 1], y_edges[7])
        for step, index in enumerate(range(7, 12)):
            row = 5 - step
            rects[index] = (x_edges[6], y_edges[row], x_edges[7], y_edges[row + 1])
        for step, index in enumerate(range(12, 19)):
            col = 6 - step
            rects[index] = (x_edges[col], y_edges[0], x_edges[col + 1], y_edges[1])
        for step, index in enumerate(range(19, 24)):
            rects[index] = (x_edges[0], y_edges[step + 1], x_edges[1], y_edges[step + 2])
        self._center_box = (x_edges[1], y_edges[1], x_edges[6], y_edges[6])
        return rects  # type: ignore[return-value]

    def _draw_cell(self, index: int, rect: tuple[int, int, int, int]) -> None:
        cell = self.cells[index]
        style = TYPE_STYLE[cell["type"]]
        left, top, right, bottom = rect
        outline = "#FFF4CC" if index == self.token_index else "#3B2415"
        width = 4 if index == self.token_index else 2
        self.create_rectangle(left, top, right, bottom, fill=style["fill"], outline=outline, width=width)
        _, text_point = self._points(index, rect)
        text_width = right - left - (30 if 7 <= index <= 11 or index >= 19 else 12)
        self.create_text(
            text_point[0],
            text_point[1],
            text=cell["name"],
            fill=style["ink"],
            font=(self.font_family, 9, "bold"),
            width=max(24, text_width),
            justify="center",
        )

    def _draw_center(self) -> None:
        left, top, right, bottom = self._center_box
        self.create_rectangle(left, top, right, bottom, fill="#F6E6C2", outline="#3B2415", width=4)
        cx = (left + right) / 2
        cy = (top + bottom) / 2
        self.create_text(
            cx,
            top + 36,
            text="台南美食大富翁",
            fill="#8C2F2F",
            font=(self.font_family, 22, "bold"),
        )
        self.create_text(
            cx,
            top + 68,
            text="府城小吃巡禮",
            fill="#5C3A21",
            font=(self.font_family, 12),
        )
        dice_text, info_text = self._overlay
        self.create_oval(cx - 42, cy - 58, cx + 42, cy + 26, fill="#FFF8E7", outline="#8C2F2F", width=3)
        self.create_text(
            cx,
            cy - 16,
            text=dice_text,
            fill="#8C2F2F",
            font=(self.font_family, 28, "bold"),
        )
        self.create_text(
            cx,
            cy + 58,
            text=info_text,
            fill="#2B2118",
            font=(self.font_family, 11),
            width=max(80, right - left - 36),
            justify="center",
        )
        legend = [("美食", "#E07A3D"), ("任務", "#2F6F62"), ("機會", "#D4A017"), ("休息", "#5E7088")]
        legend_top = bottom - 36
        gap = 78
        start_x = cx - gap * 1.5
        for offset, (label, color) in enumerate(legend):
            x = start_x + offset * gap
            self.create_rectangle(x, legend_top, x + 14, legend_top + 14, fill=color, outline="#3B2415")
            self.create_text(
                x + 20,
                legend_top + 7,
                text=label,
                anchor="w",
                fill="#2B2118",
                font=(self.font_family, 10),
            )

    def _points(self, index: int, rect: tuple[int, int, int, int]) -> tuple[tuple[float, float], tuple[float, float]]:
        """棋子靠近棋盤內側，店名則讓到外側，避免互相蓋住。"""
        left, top, right, bottom = rect
        cx = (left + right) / 2
        cy = (top + bottom) / 2
        if index <= 6:
            return (cx, top + 16), (cx, cy + 12)
        if index <= 11:
            return (left + 16, cy), (cx + 8, cy)
        if index <= 18:
            return (cx, bottom - 16), (cx, cy - 12)
        return (right - 16, cy), (cx - 8, cy)

    def _draw_token(self) -> None:
        token_point, _ = self._points(self.token_index, self.rects[self.token_index])
        cx, cy = token_point
        self.create_oval(
            cx - 11,
            cy - 11,
            cx + 11,
            cy + 11,
            fill="#FFF8E7",
            outline="#8C2F2F",
            width=3,
            tags="token",
        )
        self.create_text(
            cx,
            cy,
            text="食",
            fill="#8C2F2F",
            font=(self.font_family, 9, "bold"),
            tags="token",
        )


# ---------------------------------------------------------------------------
# 視窗
# ---------------------------------------------------------------------------

def enable_windows_dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        return


def choose_font(root: tk.Tk) -> str:
    families = set(tkfont_families(root))
    for name in ("Microsoft JhengHei UI", "Microsoft JhengHei", "微軟正黑體", "PMingLiU"):
        if name in families:
            return name
    return "TkDefaultFont"


def tkfont_families(root: tk.Tk) -> tuple[str, ...]:
    from tkinter import font

    return font.families(root)


class GameApp:
    def __init__(self, root: tk.Tk | None = None) -> None:
        self.root = root or tk.Tk()
        self.root.title("台南美食大富翁")
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(1240, max(1100, screen_w - 80))
        height = min(760, max(700, screen_h - 140))
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(1100, 680)
        if sys.platform == "win32":
            self.root.state("zoomed")
        self.root.configure(bg="#F3E6C8")
        self.font_family = choose_font(self.root)
        try:
            self.catalog = load_catalog()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            messagebox.showerror("美食資料無法使用", str(exc))
            self.root.destroy()
            raise SystemExit(1) from exc
        self.game = Game(self.catalog)
        if self.catalog.get("_source") == "fallback":
            self.game.message = (
                "找不到 data/tainan_foods.json，已改用程式內建的府城美食資料。\n"
                + self.game.message
            )
        self.busy = False
        self.chain_moves = 0
        self.turn_lines: list[str] = []
        self._build_menu()
        self._build_game()
        self.show_menu()

    def run(self) -> None:
        self.root.mainloop()

    def _font(self, size: int, bold: bool = False) -> tuple[Any, ...]:
        return (self.font_family, size, "bold") if bold else (self.font_family, size)

    def _button(self, parent: tk.Misc, text: str, command: Callable[[], None], bg: str) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=self._font(12, True),
            bg=bg,
            fg="#FFF8E7",
            activebackground=bg,
            activeforeground="#FFFFFF",
            relief="raised",
            bd=3,
            padx=10,
            pady=6,
            cursor="hand2",
        )

    def _build_menu(self) -> None:
        self.menu = tk.Frame(self.root, bg="#F3E6C8")
        banner = tk.Canvas(self.menu, width=760, height=180, bg="#F3E6C8", highlightthickness=0)
        banner.pack(pady=(28, 8))
        banner.create_rectangle(40, 30, 720, 150, fill="#5C3A21", outline="#3B2415", width=4)
        banner.create_rectangle(52, 42, 708, 138, fill="#F6E6C2", outline="#C4A35A", width=3)
        banner.create_text(380, 78, text="台南美食大富翁", fill="#8C2F2F", font=self._font(32, True))
        banner.create_text(380, 116, text="擲骰巡禮　・　收藏府城小吃", fill="#5C3A21", font=self._font(14))

        box = tk.Frame(self.menu, bg="#F3E6C8")
        box.pack(pady=12)
        self._button(box, "開始遊戲", self.show_game, "#8C2F2F").pack(fill="x", pady=6)
        self._button(box, "遊戲規則", self.show_rules, "#5E7088").pack(fill="x", pady=6)
        self._button(box, "離開遊戲", self.root.destroy, "#6B5344").pack(fill="x", pady=6)
        tk.Label(
            self.menu,
            text="這一局的收藏與點數會保留到重新開始或關閉程式為止。",
            bg="#F3E6C8",
            fg="#5C3A21",
            font=self._font(11),
        ).pack(pady=8)

    def _build_game(self) -> None:
        self.game_frame = tk.Frame(self.root, bg="#F3E6C8")
        self.side = tk.Frame(self.game_frame, bg="#F6E6C2", width=390, highlightbackground="#5C3A21", highlightthickness=2)
        self.side.pack(side="right", fill="y")
        self.side.pack_propagate(False)

        tk.Label(self.side, text="遊戲資訊", bg="#5C3A21", fg="#FFF8E7", font=self._font(16, True)).pack(fill="x", side="top")

        tools = tk.Frame(self.side, bg="#F6E6C2")
        tools.pack(side="bottom", fill="x", padx=12, pady=(4, 10))
        self._button(tools, "美食護照", self.show_passport, "#5C3A21").grid(row=0, column=0, padx=4, pady=3, sticky="ew")
        self._button(tools, "模擬推薦", self.show_recommend, "#8A6A2F").grid(row=0, column=1, padx=4, pady=3, sticky="ew")
        self._button(tools, "遊戲規則", self.show_rules, "#5E7088").grid(row=1, column=0, padx=4, pady=3, sticky="ew")
        self._button(tools, "重新開始", self.on_restart, "#8C2F2F").grid(row=1, column=1, padx=4, pady=3, sticky="ew")
        self._button(tools, "回主畫面", self.show_menu, "#6B5344").grid(row=2, column=0, columnspan=2, padx=4, pady=3, sticky="ew")
        tools.columnconfigure(0, weight=1)
        tools.columnconfigure(1, weight=1)

        self.preview = tk.Label(
            self.side,
            text="點一格即可查看名稱。",
            bg="#FFF8E7",
            fg="#2B2118",
            font=self._font(10),
            justify="left",
            anchor="nw",
            wraplength=360,
            height=4,
            relief="groove",
            bd=2,
        )
        self.preview.pack(side="bottom", fill="x", padx=12, pady=(2, 6))
        tk.Label(
            self.side,
            text="格子預覽（點棋盤，不會移動）",
            bg="#F6E6C2",
            fg="#5C3A21",
            font=self._font(10),
        ).pack(side="bottom", anchor="w", padx=12)

        actions = tk.Frame(self.side, bg="#F6E6C2")
        actions.pack(side="bottom", fill="x", padx=12, pady=4)
        self._button(actions, "收藏美食", self.on_collect, "#C4622D").grid(row=0, column=0, padx=4, pady=3, sticky="ew")
        self._button(actions, "完成任務", self.on_quest, "#2F6F62").grid(row=0, column=1, padx=4, pady=3, sticky="ew")
        self._button(actions, "先離開這裡", self.on_leave, "#6B5344").grid(row=1, column=0, columnspan=2, padx=4, pady=3, sticky="ew")
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)

        status = tk.Frame(self.side, bg="#F6E6C2")
        status.pack(side="top", fill="x", padx=12, pady=(8, 4))
        self.position_var = tk.StringVar()
        self.points_var = tk.StringVar()
        self.collect_var = tk.StringVar()
        for var in (self.position_var, self.points_var, self.collect_var):
            tk.Label(status, textvariable=var, bg="#F6E6C2", fg="#2B2118", font=self._font(12), anchor="w").pack(fill="x")

        dice_box = tk.Frame(self.side, bg="#F6E6C2")
        dice_box.pack(fill="x", padx=12, pady=4)
        self.dice_var = tk.StringVar(value="—")
        tk.Label(
            dice_box,
            textvariable=self.dice_var,
            bg="#FFF8E7",
            fg="#8C2F2F",
            font=self._font(28, True),
            width=4,
            relief="ridge",
            bd=3,
        ).pack(side="left")
        self._button(dice_box, "擲骰子", self.on_roll, "#8C2F2F").pack(side="left", padx=10)
        self.result_var = tk.StringVar(value="移動結果會顯示在這裡。")
        tk.Label(
            self.side,
            textvariable=self.result_var,
            bg="#F6E6C2",
            fg="#8C2F2F",
            font=self._font(11, True),
            wraplength=360,
            justify="left",
        ).pack(fill="x", padx=12, pady=(2, 4))

        event_frame = tk.Frame(self.side, bg="#F6E6C2")
        event_frame.pack(fill="both", expand=True, padx=12, pady=4)
        self.event = tk.Text(
            event_frame,
            height=8,
            wrap="word",
            bg="#FFF8E7",
            fg="#2B2118",
            font=self._font(11),
            relief="sunken",
            bd=2,
            padx=6,
            pady=6,
        )
        scroll = tk.Scrollbar(event_frame, command=self.event.yview)
        self.event.configure(yscrollcommand=scroll.set)
        self.event.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self._set_event(self.game.message)

        self.board = BoardCanvas(self.game_frame, self.catalog["cells"], self.on_preview, self.font_family)
        self.board.pack(side="left", fill="both", expand=True, padx=8, pady=8)
        self.sync_labels()

    def show_menu(self) -> None:
        self.game_frame.pack_forget()
        self.menu.pack(fill="both", expand=True)

    def show_game(self) -> None:
        self.menu.pack_forget()
        self.game_frame.pack(fill="both", expand=True)
        self.root.update_idletasks()
        width = self.board.winfo_width()
        height = self.board.winfo_height()
        if width > 40 and height > 40:
            self.board._size = (width, height)
        self.board.place_token(self.game.position)
        self.sync_labels()

    def sync_labels(self) -> None:
        cell = self.game.current_cell()
        self.position_var.set(f"目前位置：{cell['name']}")
        self.points_var.set(f"目前點數：{self.game.points}")
        self.collect_var.set(
            f"已收藏：{self.game.collected_count} / {self.game.board_shop_count}　"
            f"回合：{self.game.rolls}"
        )
        dice = "—" if self.game.last_dice is None else str(self.game.last_dice)
        self.dice_var.set(dice)
        self.board.set_overlay(dice, f"已收藏 {self.game.collected_count} / {self.game.board_shop_count}")

    def _set_event(self, text: str) -> None:
        self.event.configure(state="normal")
        self.event.delete("1.0", "end")
        self.event.insert("1.0", text)
        self.event.see("1.0")
        self.event.configure(state="disabled")

    def on_preview(self, index: int) -> None:
        self.preview.configure(text=describe_cell(self.catalog, index))

    def on_roll(self) -> None:
        if self.busy:
            messagebox.showinfo("請稍候", "棋子還在移動，請等它停好。")
            return
        if self.game.pending:
            messagebox.showinfo("先處理這一格", "請先收藏美食、完成任務，或按「先離開這裡」。")
            return
        if self.game.skip_next:
            self.game.skip_next = False
            self.game.rolls += 1
            self.result_var.set("移動結果：這一回合暫停，棋子留在原地。")
            self._set_event("你上次抽到暫停。這一次沒有移動，下一回合可以再擲骰子。")
            self.sync_labels()
            return
        dice = self.game.roll_dice()
        origin = self.game.current_cell()["name"]
        self.turn_lines = [f"從「{origin}」出發。"]
        self.chain_moves = 0
        self.busy = True
        self._spin_dice(8, dice, lambda: self._walk(dice, 1, f"移動結果：擲出 {dice} 點。"))

    def _spin_dice(self, left: int, final: int, then: Callable[[], None]) -> None:
        if left <= 0:
            self.dice_var.set(str(final))
            then()
            return
        self.dice_var.set(str(self.game.rng.randint(1, 6)))
        self.root.after(50, lambda: self._spin_dice(left - 1, final, then))

    def _walk(self, steps: int, direction: int, summary: str) -> None:
        self.result_var.set(summary)

        def go(left: int) -> None:
            if left == 0:
                self._finish_landing()
                return
            notes = self.game.move_one(direction)
            self.turn_lines.extend(notes)
            self._set_event("\n".join(self.turn_lines))
            self.board.place_token(self.game.position)
            self.sync_labels()
            self.root.after(160, lambda remaining=left - 1: go(remaining))

        go(steps)

    def _finish_landing(self) -> None:
        result = self.game.resolve_landing()
        cell = result["cell"]
        self.turn_lines.append(f"停在「{cell['name']}」。")
        self.turn_lines.append(result["text"])
        self._set_event("\n".join(self.turn_lines))
        self.sync_labels()
        extra = result["extra_move"]
        if extra and self.chain_moves < CHAIN_MOVE_LIMIT:
            self.chain_moves += 1
            direction = 1 if extra > 0 else -1
            word = "前進" if extra > 0 else "後退"
            self.root.after(
                700,
                lambda: self._walk(abs(extra), direction, f"移動結果：機會讓你{word} {abs(extra)} 格。"),
            )
            return
        if extra and self.chain_moves >= CHAIN_MOVE_LIMIT:
            self.turn_lines.append("連續移動已達上限，這次就停在這裡。")
            self._set_event("\n".join(self.turn_lines))
        self.busy = False
        self.chain_moves = 0

    def on_collect(self) -> None:
        if self.busy:
            messagebox.showinfo("請稍候", "棋子還在移動。")
            return
        result = self.game.collect_current()
        if not result["ok"]:
            messagebox.showinfo("無法收藏", result["message"])
            return
        self.turn_lines.append(result["text"])
        self._set_event("\n".join(self.turn_lines))
        self.result_var.set(result["text"])
        self.sync_labels()
        milestone = result.get("milestone")
        if milestone == "eight":
            messagebox.showinfo("巡禮達成", "你已經收藏 8 道美食。護照變厚了，還可以繼續逛。")
        elif milestone == "all":
            messagebox.showinfo("全部集齊", "棋盤上的美食都進護照了。你可以繼續擲骰，或回主畫面休息。")

    def on_quest(self) -> None:
        if self.busy:
            messagebox.showinfo("請稍候", "棋子還在移動。")
            return
        result = self.game.complete_quest()
        if not result["ok"]:
            messagebox.showinfo("任務尚未完成", result["message"])
            return
        self.turn_lines.append(result["text"])
        self._set_event("\n".join(self.turn_lines))
        self.result_var.set(result["text"])
        self.sync_labels()

    def on_leave(self) -> None:
        if self.busy:
            messagebox.showinfo("請稍候", "棋子還在移動。")
            return
        result = self.game.leave_cell()
        if not result["ok"]:
            messagebox.showinfo("沒有待處理事項", result["message"])
            return
        self.turn_lines.append(result["text"])
        self._set_event("\n".join(self.turn_lines))
        self.result_var.set(result["text"])
        self.sync_labels()

    def on_restart(self) -> None:
        if self.busy:
            messagebox.showinfo("請稍候", "棋子還在移動，請停好再重新開始。")
            return
        if not messagebox.askyesno("重新開始", "會清空這一局的點數與美食護照。確定要重來嗎？"):
            return
        self.game.reset()
        self.turn_lines = []
        self.result_var.set("移動結果會顯示在這裡。")
        self.preview.configure(text="點一格即可查看名稱。")
        self._set_event(self.game.message)
        self.board.place_token(0)
        self.sync_labels()

    def show_rules(self) -> None:
        self._open_text_window("遊戲規則", RULES, None)

    def show_passport(self) -> None:
        body = [
            f"目前點數：{self.game.points}",
            f"已收藏：{self.game.collected_count} / {self.game.board_shop_count}",
            f"擲骰次數：{self.game.rolls}",
            f"完成任務：{self.game.quests_completed}",
            f"抽到機會：{self.game.chances_drawn}",
            "",
            "已收集的美食：",
            *self.game.passport_rows(),
        ]
        self._open_text_window("美食護照", "\n".join(body), "收藏會留到這一局結束。")

    def show_recommend(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("模擬推薦")
        window.geometry("560x520")
        window.configure(bg="#F6E6C2")
        window.transient(self.root)
        tk.Label(
            window,
            text="模擬推薦（本地資料，不是連線 AI）",
            bg="#8A6A2F",
            fg="#FFF8E7",
            font=self._font(14, True),
        ).pack(fill="x")
        tk.Label(
            window,
            text="選擇想吃的類型，再產生推薦。結果只來自遊戲內的店家資料。",
            bg="#F6E6C2",
            fg="#2B2118",
            font=self._font(11),
            wraplength=520,
            justify="left",
        ).pack(anchor="w", padx=12, pady=8)

        picked = tk.StringVar(value=self.catalog["categories"][0])
        row = tk.Frame(window, bg="#F6E6C2")
        row.pack(fill="x", padx=12)
        tk.Label(row, text="美食類型", bg="#F6E6C2", fg="#2B2118", font=self._font(12)).pack(side="left")
        ttk.Combobox(
            row,
            textvariable=picked,
            values=self.catalog["categories"],
            state="readonly",
            font=self._font(12),
            width=12,
        ).pack(side="left", padx=8)

        text = tk.Text(window, wrap="word", bg="#FFF8E7", fg="#2B2118", font=self._font(11), padx=8, pady=8)
        text.pack(fill="both", expand=True, padx=12, pady=8)

        def fill() -> None:
            content = recommendation_text(
                self.catalog,
                picked.get(),
                self.game.collected,
                rng=self.game.rng,
            )
            text.configure(state="normal")
            text.delete("1.0", "end")
            text.insert("1.0", content)
            text.configure(state="disabled")

        buttons = tk.Frame(window, bg="#F6E6C2")
        buttons.pack(fill="x", padx=12, pady=(0, 12))
        self._button(buttons, "產生模擬推薦", fill, "#8A6A2F").pack(side="left", padx=4)
        self._button(buttons, "關閉", window.destroy, "#6B5344").pack(side="right", padx=4)
        fill()

    def _open_text_window(self, title: str, content: str, footer: str | None) -> None:
        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry("520x460")
        window.configure(bg="#F6E6C2")
        window.transient(self.root)
        tk.Label(window, text=title, bg="#5C3A21", fg="#FFF8E7", font=self._font(16, True)).pack(fill="x")
        text = tk.Text(window, wrap="word", bg="#FFF8E7", fg="#2B2118", font=self._font(12), padx=10, pady=10)
        text.pack(fill="both", expand=True, padx=12, pady=12)
        text.insert("1.0", content)
        text.configure(state="disabled")
        if footer:
            tk.Label(window, text=footer, bg="#F6E6C2", fg="#8C2F2F", font=self._font(10)).pack(anchor="w", padx=12)
        self._button(window, "關閉", window.destroy, "#6B5344").pack(pady=(0, 12))


def main() -> None:
    enable_windows_dpi()
    try:
        GameApp().run()
    except tk.TclError:
        print("無法開啟視窗。請安裝含有 Tcl/Tk 的 Python，再執行 python main.py。")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
