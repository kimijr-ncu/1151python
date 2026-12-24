"""載入並整理台南美食資料。資料來源是同目錄 data/tainan_foods.json。"""

from __future__ import annotations

import json
from pathlib import Path


DEFAULT_PATH = Path(__file__).resolve().parent / "data" / "tainan_foods.json"

CELL_TYPES = ("start", "food", "quest", "chance", "rest")


def load_catalog(path: str | Path | None = None) -> dict:
    """讀取 JSON，並確認棋盤、店家與任務資料彼此對得起來。"""
    data_path = Path(path) if path else DEFAULT_PATH
    with data_path.open(encoding="utf-8") as file:
        catalog = json.load(file)
    _validate(catalog)
    catalog["shops_by_id"] = {shop["id"]: shop for shop in catalog["shops"]}
    return catalog


def _validate(catalog: dict) -> None:
    shops = catalog.get("shops")
    cells = catalog.get("cells")
    if not isinstance(shops, list) or not shops:
        raise ValueError("美食資料缺少店家清單。")
    if not isinstance(cells, list) or len(cells) != 24:
        raise ValueError("棋盤必須剛好有 24 格。")

    shop_ids = [shop["id"] for shop in shops]
    if len(shop_ids) != len(set(shop_ids)):
        raise ValueError("店家編號不可重複。")
    shop_id_set = set(shop_ids)

    indexes = [cell["index"] for cell in cells]
    if indexes != list(range(24)):
        raise ValueError("棋盤格子編號必須是 0 到 23，且由小到大。")

    for cell in cells:
        if cell["type"] not in CELL_TYPES:
            raise ValueError(f"未知的格子類型：{cell['type']}")
        shop_id = cell.get("shop_id")
        if cell["type"] == "food":
            if shop_id not in shop_id_set:
                raise ValueError(f"{cell['name']} 沒有對應的店家資料。")
        elif shop_id:
            raise ValueError(f"{cell['name']} 不是美食格，不應綁定店家。")

    for quest in catalog.get("quests", []):
        require = quest.get("require")
        if not require:
            continue
        if require.get("type") == "shop" and require.get("shop_id") not in shop_id_set:
            raise ValueError(f"任務「{quest['title']}」指向不存在的店家。")


def board_food_ids(catalog: dict) -> list[str]:
    """棋盤上美食格的店家編號，依繞行順序排列。"""
    return [cell["shop_id"] for cell in catalog["cells"] if cell["type"] == "food"]


def describe_cell(catalog: dict, index: int) -> str:
    """給側欄預覽用的格子說明。"""
    cell = catalog["cells"][index]
    kind_name = {
        "start": "起點",
        "food": "美食格",
        "quest": "任務格",
        "chance": "機會格",
        "rest": "休息格",
    }[cell["type"]]
    lines = [f"第 {index + 1} 格・{kind_name}", cell["name"]]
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
