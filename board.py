"""用 Tkinter Canvas 畫 24 格環狀棋盤，並標出玩家位置。"""

from __future__ import annotations

import tkinter as tk


TYPE_STYLE = {
    "start": {"fill": "#8C2F2F", "ink": "#FFF8E7", "mark": "起點"},
    "food": {"fill": "#E07A3D", "ink": "#2B2118", "mark": "美食"},
    "quest": {"fill": "#2F6F62", "ink": "#F4FBF8", "mark": "任務"},
    "chance": {"fill": "#D4A017", "ink": "#2B2118", "mark": "機會"},
    "rest": {"fill": "#5E7088", "ink": "#F4F7FB", "mark": "休息"},
}


def _edges(start: int, length: int, parts: int) -> list[int]:
    return [start + round(index * length / parts) for index in range(parts + 1)]


class BoardCanvas(tk.Canvas):
    def __init__(self, master: tk.Misc, cells: list[dict], on_select, font_family: str) -> None:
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
        """外圈是 7×7 格子的邊，中間 5×5 留給標題。四角只畫一次。"""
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
