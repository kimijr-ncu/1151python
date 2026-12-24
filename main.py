"""台南美食大富翁。執行：python main.py"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk

from board import BoardCanvas
from food_data import describe_cell, load_catalog
from game_logic import Game
from recommender import recommendation_text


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
        self.catalog = load_catalog()
        self.game = Game(self.catalog)
        self.busy = False
        self.chain_moves = 0
        self.turn_lines: list[str] = []
        self._build_menu()
        self._build_game()
        self.show_menu()

    def run(self) -> None:
        self.root.mainloop()

    def _font(self, size: int, bold: bool = False) -> tuple:
        return (self.font_family, size, "bold") if bold else (self.font_family, size)

    def _button(self, parent: tk.Misc, text: str, command, bg: str) -> tk.Button:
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
        tk.Label(dice_box, textvariable=self.dice_var, bg="#FFF8E7", fg="#8C2F2F", font=self._font(28, True), width=4, relief="ridge", bd=3).pack(side="left")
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

    def _spin_dice(self, left: int, final: int, then) -> None:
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
        if extra and self.chain_moves < 3:
            self.chain_moves += 1
            direction = 1 if extra > 0 else -1
            word = "前進" if extra > 0 else "後退"
            self.root.after(
                700,
                lambda: self._walk(abs(extra), direction, f"移動結果：機會讓你{word} {abs(extra)} 格。"),
            )
            return
        if extra and self.chain_moves >= 3:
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
        menu = ttk.Combobox(
            row,
            textvariable=picked,
            values=self.catalog["categories"],
            state="readonly",
            font=self._font(12),
            width=12,
        )
        menu.pack(side="left", padx=8)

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
