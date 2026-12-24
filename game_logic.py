"""大富翁規則：骰子、移動、收藏、任務與機會。不含任何畫面程式。"""

from __future__ import annotations

import random
from typing import Any


PASS_BONUS = 20
REST_BONUS = 8
START_REST_BONUS = 10
COLLECT_BONUS = 10
REVISIT_BONUS = 4


class Game:
    def __init__(self, catalog: dict, rng: random.Random | None = None) -> None:
        self.catalog = catalog
        self.cells: list[dict] = catalog["cells"]
        self.shops: dict[str, dict] = catalog["shops_by_id"]
        self.quests: list[dict] = catalog["quests"]
        self.chances: list[dict] = catalog["chances"]
        self.board_shop_ids = [
            cell["shop_id"] for cell in self.cells if cell["type"] == "food"
        ]
        self.rng = rng or random.Random()
        self.reset()

    def reset(self) -> None:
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

    @property
    def collected_count(self) -> int:
        return len(self.collected)

    @property
    def board_shop_count(self) -> int:
        return len(self.board_shop_ids)

    def current_cell(self) -> dict:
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

    def format_shop(self, shop: dict, already: bool) -> str:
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

    def draw_quest(self) -> dict:
        pool = [quest for quest in self.quests if quest["id"] != self.last_quest_id]
        quest = self.rng.choice(pool or self.quests)
        self.last_quest_id = quest["id"]
        return quest

    def format_quest(self, quest: dict) -> str:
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

    def requirement_status(self, quest: dict) -> tuple[bool, str]:
        require = quest.get("require")
        if not require:
            return True, ""
        kind = require["type"]
        if kind == "count":
            current = self.collected_count
            needed = require["count"]
            if current >= needed:
                return True, ""
            return False, f"護照目前 {current} 道，還差 {needed - current} 道。"
        if kind == "category":
            current = self.count_category(require["category"])
            needed = require["count"]
            if current >= needed:
                return True, ""
            return False, (
                f"{require['category']}目前 {current} 家，需要 {needed} 家。"
            )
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

    def apply_chance(self) -> tuple[dict, int]:
        pool = [card for card in self.chances if card["id"] != self.last_chance_id]
        card = dict(self.rng.choice(pool or self.chances))
        self.last_chance_id = card["id"]
        self.chances_drawn += 1
        delta = int(card.get("points", 0))
        card["actual_points"] = self.add_points(delta) if delta else 0
        if card.get("skip"):
            self.skip_next = True
        return card, int(card.get("move", 0))

    def format_chance(self, card: dict) -> str:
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
