"""用本地店家資料模擬推薦。不會連線，也不是真正的 AI 服務。"""

from __future__ import annotations

import random


DISCLAIMER = "※ 模擬推薦：只比對本機美食資料，沒有連線任何 AI 或網路服務。"


def recommendation_text(
    catalog: dict,
    category: str,
    collected_ids: list[str],
    limit: int = 3,
    rng: random.Random | None = None,
) -> str:
    picker = rng or random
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
