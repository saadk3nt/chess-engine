import tkinter as tk
from tkinter import messagebox
import random
import threading
import queue

try:
    import chess
except ImportError:
    raise SystemExit(
        "The chess package is missing.\n"
        "In the VS Code PowerShell terminal, run:\n"
        "python -m pip install chess"
    )


THEMES = {
    "Royal Burgundy": {
        "background": "#111722",
        "panel": "#2d1b27",
        "wood": "#4b2c22",
        "gold": "#b08d4b",
        "gold_light": "#f0d99f",
        "parchment": "#f0e4c8",
        "light_square": "#ead9b7",
        "dark_square": "#572d3b",
        "button": "#64432e",
        "button_active": "#806044",
        "white_piece": "#fff8e8",
        "black_piece": "#241a1c",
        "white_shadow": "#3b202b",
        "black_shadow": "#ead9b7",
    },
    "Midnight Gold": {
        "background": "#101725",
        "panel": "#19243a",
        "wood": "#26364b",
        "gold": "#b89a58",
        "gold_light": "#e7d39e",
        "parchment": "#ede3ca",
        "light_square": "#e6dbc0",
        "dark_square": "#344863",
        "button": "#35445a",
        "button_active": "#4c607c",
        "white_piece": "#fff8e8",
        "black_piece": "#17202a",
        "white_shadow": "#24334a",
        "black_shadow": "#e6dbc0",
    },
    "Parchment": {
        "background": "#251b16",
        "panel": "#34271f",
        "wood": "#553822",
        "gold": "#b78a45",
        "gold_light": "#ead39b",
        "parchment": "#f1e2c2",
        "light_square": "#eddfc0",
        "dark_square": "#59372e",
        "button": "#68452e",
        "button_active": "#87603d",
        "white_piece": "#fff7e6",
        "black_piece": "#211715",
        "white_shadow": "#432b21",
        "black_shadow": "#e9d6b2",
    },
}

PIECE_SYMBOLS = {
    "K": "♔", "Q": "♕", "R": "♖",
    "B": "♗", "N": "♘", "P": "♙",
    "k": "♚", "q": "♛", "r": "♜",
    "b": "♝", "n": "♞", "p": "♟",
}

LEVELS = {
    1: "Squire",
    2: "Knight",
    3: "Champion",
    4: "Grandmaster",
}


class ChessAI:
    """A small minimax chess opponent with alpha-beta pruning."""

    VALUES = {
        chess.PAWN: 100,
        chess.KNIGHT: 320,
        chess.BISHOP: 330,
        chess.ROOK: 500,
        chess.QUEEN: 900,
        chess.KING: 0,
    }
    MATE_SCORE = 100000

    @classmethod
    def choose_move(cls, board, depth):
        moves = list(board.legal_moves)

        if not moves:
            return None

        random.shuffle(moves)
        moves.sort(
            key=lambda move: cls.move_order(board, move),
            reverse=True,
        )

        # The Squire sometimes chooses a random move to keep it friendly.
        if depth == 1 and random.random() < 0.25:
            return random.choice(moves)

        best_move = moves[0]
        best_score = float("-inf")
        alpha = float("-inf")
        beta = float("inf")

        for move in moves:
            board.push(move)
            score = -cls.search(board, depth - 1, -beta, -alpha, 1)
            board.pop()

            if score > best_score:
                best_score = score
                best_move = move

            alpha = max(alpha, score)

        return best_move

    @classmethod
    def search(cls, board, depth, alpha, beta, ply):
        if board.is_checkmate():
            return -cls.MATE_SCORE + ply

        if board.is_game_over(claim_draw=True):
            return 0

        if depth <= 0:
            return cls.evaluate(board)

        moves = list(board.legal_moves)
        random.shuffle(moves)
        moves.sort(
            key=lambda move: cls.move_order(board, move),
            reverse=True,
        )

        best_score = float("-inf")

        for move in moves:
            board.push(move)
            score = -cls.search(board, depth - 1, -beta, -alpha, ply + 1)
            board.pop()

            best_score = max(best_score, score)
            alpha = max(alpha, score)

            if alpha >= beta:
                break

        return best_score

    @classmethod
    def evaluate(cls, board):
        score = 0

        for square, piece in board.piece_map().items():
            value = cls.VALUES[piece.piece_type]
            file_number = chess.square_file(square)
            rank_number = chess.square_rank(square)

            # Encourage knights and bishops to occupy the center.
            center_distance = (
                abs(file_number - 3.5) + abs(rank_number - 3.5)
            )
            if piece.piece_type in (chess.KNIGHT, chess.BISHOP):
                value += int((7 - center_distance) * 4)

            # Encourage pawns to advance.
            if piece.piece_type == chess.PAWN:
                advance = rank_number if piece.color else 7 - rank_number
                value += advance * 3

            score += value if piece.color == chess.WHITE else -value

        # Negamax scores from the point of view of the side to move.
        return score if board.turn == chess.WHITE else -score

    @classmethod
    def move_order(cls, board, move):
        score = 0

        if board.is_capture(move):
            captured = board.piece_at(move.to_square)

            if captured is None:  # En passant
                captured_value = cls.VALUES[chess.PAWN]
            else:
                captured_value = cls.VALUES[captured.piece_type]

            attacker = board.piece_at(move.from_square)
            attacker_value = cls.VALUES[attacker.piece_type]
            score += captured_value * 10 - attacker_value

        if move.promotion:
            score += cls.VALUES[move.promotion]

        if board.gives_check(move):
            score += 30

        return score


class ChessApp:
    SQUARE_SIZE = 64
    BOARD_MARGIN = 32
    BOARD_SIZE = SQUARE_SIZE * 8
    CANVAS_SIZE = BOARD_SIZE + BOARD_MARGIN * 2

    def __init__(self, root):
        self.root = root
        self.root.title("The Royal Chessboard")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

        self.theme_name = "Royal Burgundy"
        self.theme = THEMES[self.theme_name]

        self.game_id = 0
        self.ai_queue = queue.Queue()
        self.ai_thinking = False

        self.mode = None
        self.ai_depth = 2
        self.human_color = chess.WHITE

        self.show_welcome()

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def make_button(self, parent, text, command, width=26, height=2):
        return tk.Button(
            parent,
            text=text,
            command=command,
            width=width,
            height=height,
            font=("Georgia", 10, "bold"),
            bg=self.theme["button"],
            fg=self.theme["parchment"],
            activebackground=self.theme["button_active"],
            activeforeground="white",
            relief="raised",
            bd=2,
            cursor="hand2",
        )

    def make_heading(self, parent, title, subtitle):
        tk.Label(
            parent,
            text="✦  ♔  ✦",
            font=("Segoe UI Symbol", 24),
            bg=self.theme["background"],
            fg=self.theme["gold"],
        ).pack(pady=(12, 0))

        tk.Label(
            parent,
            text=title,
            font=("Georgia", 27, "bold"),
            bg=self.theme["background"],
            fg=self.theme["gold_light"],
        ).pack(pady=(2, 0))

        tk.Label(
            parent,
            text=subtitle,
            font=("Georgia", 10, "bold"),
            bg=self.theme["background"],
            fg=self.theme["parchment"],
        ).pack(pady=(4, 14))

    def show_welcome(self):
        self.clear_screen()
        self.theme = THEMES[self.theme_name]
        self.root.configure(bg=self.theme["background"])
        self.root.geometry("720x700")

        shell = tk.Frame(
            self.root,
            bg=self.theme["background"],
            padx=34,
            pady=16,
        )
        shell.pack(fill="both", expand=True)

        self.make_heading(
            shell,
            "WELCOME TO CHESS",
            "THE ROYAL CHESSBOARD",
        )

        menu = tk.Frame(
            shell,
            bg=self.theme["panel"],
            highlightbackground=self.theme["gold"],
            highlightthickness=2,
            padx=34,
            pady=24,
        )
        menu.pack(pady=8)

        self.make_button(
            menu,
            "PLAY WITH ANOTHER PLAYER",
            lambda: self.start_game("local"),
            width=34,
        ).pack(pady=6)

        self.make_button(
            menu,
            "PLAY WITH THE COMPUTER",
            self.show_difficulty,
            width=34,
        ).pack(pady=6)

        self.make_button(
            menu,
            "RULES & HOW TO PLAY",
            self.show_how_to_play,
            width=34,
        ).pack(pady=6)

        self.make_button(
            menu,
            "SETTINGS & THEMES",
            self.show_settings,
            width=34,
        ).pack(pady=6)

        self.make_button(
            menu,
            "QUIT",
            self.root.destroy,
            width=34,
        ).pack(pady=6)

        tk.Label(
            shell,
            text="✦  STRATEGY  •  HONOR  •  VICTORY  ✦",
            font=("Georgia", 9, "bold"),
            bg=self.theme["background"],
            fg=self.theme["gold"],
        ).pack(pady=14)

    def show_difficulty(self):
        self.clear_screen()
        self.root.configure(bg=self.theme["background"])
        self.root.geometry("720x720")

        shell = tk.Frame(
            self.root,
            bg=self.theme["background"],
            padx=34,
            pady=12,
        )
        shell.pack(fill="both", expand=True)

        self.make_heading(
            shell,
            "CHOOSE YOUR OPPONENT",
            "Select a difficulty and choose your side",
        )

        card = tk.Frame(
            shell,
            bg=self.theme["panel"],
            highlightbackground=self.theme["gold"],
            highlightthickness=2,
            padx=26,
            pady=18,
        )
        card.pack(pady=4)

        tk.Label(
            card,
            text="YOUR COLOUR",
            font=("Georgia", 11, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold_light"],
        ).pack(pady=(0, 6))

        self.side_choice = tk.StringVar(value="White")
        side_row = tk.Frame(card, bg=self.theme["panel"])
        side_row.pack(pady=(0, 12))

        for side in ("White", "Black"):
            tk.Radiobutton(
                side_row,
                text=f"Play as {side}",
                variable=self.side_choice,
                value=side,
                font=("Georgia", 10),
                bg=self.theme["panel"],
                fg=self.theme["parchment"],
                selectcolor=self.theme["wood"],
                activebackground=self.theme["panel"],
                activeforeground="white",
            ).pack(side="left", padx=12)

        tk.Label(
            card,
            text="CHOOSE DIFFICULTY",
            font=("Georgia", 11, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold_light"],
        ).pack(pady=(4, 8))

        levels = [
            ("SQUIRE", "A gentle opponent", 1),
            ("KNIGHT", "Thinks one step further", 2),
            ("CHAMPION", "Plans several moves ahead", 3),
            ("GRANDMASTER", "The strongest challenge", 4),
        ]

        for title, description, depth in levels:
            text = f"{title}  •  {description}"
            self.make_button(
                card,
                text,
                lambda level=depth: self.begin_computer_game(level),
                width=38,
                height=2,
            ).pack(pady=4)

        self.make_button(
            shell,
            "BACK",
            self.show_welcome,
            width=18,
        ).pack(pady=12)

    def begin_computer_game(self, depth):
        human_color = (
            chess.WHITE if self.side_choice.get() == "White" else chess.BLACK
        )
        self.start_game("computer", depth, human_color)

    def show_settings(self):
        self.clear_screen()
        self.root.configure(bg=self.theme["background"])
        self.root.geometry("720x650")

        shell = tk.Frame(
            self.root,
            bg=self.theme["background"],
            padx=34,
            pady=14,
        )
        shell.pack(fill="both", expand=True)

        self.make_heading(
            shell,
            "ROYAL SETTINGS",
            "Choose the colours of your chess hall",
        )

        card = tk.Frame(
            shell,
            bg=self.theme["panel"],
            highlightbackground=self.theme["gold"],
            highlightthickness=2,
            padx=34,
            pady=22,
        )
        card.pack(pady=10)

        for name in THEMES:
            selected = "  ✓" if name == self.theme_name else ""
            self.make_button(
                card,
                name + selected,
                lambda theme_name=name: self.choose_theme(theme_name),
                width=32,
            ).pack(pady=7)

        self.make_button(
            shell,
            "BACK",
            self.show_welcome,
            width=18,
        ).pack(pady=12)

    def choose_theme(self, theme_name):
        self.theme_name = theme_name
        self.theme = THEMES[theme_name]
        self.show_settings()

    def show_how_to_play(self):
        self.clear_screen()
        self.root.configure(bg=self.theme["background"])
        self.root.geometry("760x640")

        shell = tk.Frame(
            self.root,
            bg=self.theme["background"],
            padx=34,
            pady=12,
        )
        shell.pack(fill="both", expand=True)

        self.make_heading(
            shell,
            "THE RULES OF CHESS",
            "A short guide for the royal court",
        )

        rules = (
            "HOW TO MOVE\n"
            "Click one of your pieces, then click a highlighted square.\n"
            "The game only allows legal chess moves.\n\n"
            "THE PIECES\n"
            "Pawns move forward and capture diagonally.\n"
            "Knights move in an L shape and can jump over pieces.\n"
            "Bishops move diagonally; rooks move in straight lines.\n"
            "Queens move in any straight or diagonal direction.\n"
            "Kings move one square. Protect your king from check.\n\n"
            "SPECIAL RULES\n"
            "Castling, en passant, and pawn promotion are supported.\n"
            "When a pawn reaches the far side, choose its promotion piece.\n\n"
            "FEATURES\n"
            "Undo moves, flip the board, review the move chronicle,\n"
            "change the board theme, and claim an available draw."
        )

        text_card = tk.Frame(
            shell,
            bg=self.theme["panel"],
            highlightbackground=self.theme["gold"],
            highlightthickness=2,
            padx=22,
            pady=18,
        )
        text_card.pack(fill="both", expand=True, pady=4)

        tk.Label(
            text_card,
            text=rules,
            justify="left",
            anchor="w",
            font=("Georgia", 11),
            bg=self.theme["panel"],
            fg=self.theme["parchment"],
        ).pack(fill="both", expand=True)

        self.make_button(
            shell,
            "BACK",
            self.show_welcome,
            width=18,
        ).pack(pady=12)

    def start_game(self, mode, depth=2, human_color=chess.WHITE):
        self.game_id += 1
        self.ai_thinking = False
        self.ai_queue = queue.Queue()

        self.mode = mode
        self.ai_depth = depth
        self.human_color = human_color

        self.board = chess.Board()
        self.captured_by = {
            chess.WHITE: [],
            chess.BLACK: [],
        }
        self.move_log = []
        self.undo_stack = []
        self.selected_square = None
        self.last_move = None
        self.flipped = False
        self.resigned_by = None
        self.draw_claimed = False
        self.notice = None

        self.show_game()

        if (
            self.mode == "computer"
            and self.board.turn != self.human_color
        ):
            self.start_ai_turn()

    def show_game(self):
        self.clear_screen()
        self.root.configure(bg=self.theme["background"])
        self.root.geometry("1000x730")

        outer = tk.Frame(
            self.root,
            bg=self.theme["background"],
            padx=18,
            pady=12,
        )
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=self.theme["background"])
        header.pack(fill="x", pady=(0, 10))

        title_area = tk.Frame(header, bg=self.theme["background"])
        title_area.pack(side="left")

        tk.Label(
            title_area,
            text="THE ROYAL CHESSBOARD",
            font=("Georgia", 20, "bold"),
            bg=self.theme["background"],
            fg=self.theme["gold_light"],
        ).pack(anchor="w")

        tk.Label(
            title_area,
            text="A MEDIEVAL GAME OF STRATEGY",
            font=("Georgia", 9, "bold"),
            bg=self.theme["background"],
            fg=self.theme["parchment"],
        ).pack(anchor="w")

        self.make_button(
            header,
            "MAIN MENU",
            self.back_to_menu,
            width=14,
            height=1,
        ).pack(side="right", padx=4)

        body = tk.Frame(outer, bg=self.theme["background"])
        body.pack()

        self.canvas = tk.Canvas(
            body,
            width=self.CANVAS_SIZE,
            height=self.CANVAS_SIZE,
            bg=self.theme["background"],
            highlightthickness=0,
        )
        self.canvas.pack(side="left")
        self.canvas.bind("<Button-1>", self.on_board_click)

        self.make_game_panel(body)

        tk.Label(
            outer,
            text="✦  MAY THE WISEST PLAYER PREVAIL  ✦",
            font=("Georgia", 9, "bold"),
            bg=self.theme["background"],
            fg=self.theme["gold"],
        ).pack(pady=(8, 0))

        self.refresh_move_list()
        self.update_game_info()
        self.draw_board()

    def make_game_panel(self, parent):
        panel = tk.Frame(
            parent,
            bg=self.theme["panel"],
            width=320,
            height=self.CANVAS_SIZE,
            highlightbackground=self.theme["gold"],
            highlightthickness=2,
        )
        panel.pack(side="left", padx=(16, 0), fill="y")
        panel.pack_propagate(False)

        content = tk.Frame(panel, bg=self.theme["panel"])
        content.pack(fill="both", expand=True, padx=12, pady=10)

        tk.Label(
            content,
            text="✦  THE COURT  ✦",
            font=("Georgia", 13, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold_light"],
        ).pack(pady=(0, 7))

        turn_card = tk.Frame(
            content,
            bg=self.theme["wood"],
            highlightbackground=self.theme["gold"],
            highlightthickness=1,
        )
        turn_card.pack(fill="x", pady=(0, 8))

        self.turn_icon = tk.Label(
            turn_card,
            text="♔",
            font=("Segoe UI Symbol", 26),
            bg=self.theme["wood"],
            fg=self.theme["gold_light"],
        )
        self.turn_icon.pack(pady=(3, 0))

        self.turn_label = tk.Label(
            turn_card,
            text="WHITE TO MOVE",
            font=("Georgia", 11, "bold"),
            bg=self.theme["wood"],
            fg=self.theme["parchment"],
        )
        self.turn_label.pack()

        self.status_label = tk.Label(
            turn_card,
            text="Choose a piece to begin.",
            font=("Segoe UI", 9),
            wraplength=270,
            bg=self.theme["wood"],
            fg=self.theme["parchment"],
        )
        self.status_label.pack(padx=8, pady=(2, 7))

        self.mode_label = tk.Label(
            content,
            text="",
            font=("Georgia", 9, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold"],
        )
        self.mode_label.pack(pady=(0, 5))

        self.add_divider(content)

        tk.Label(
            content,
            text="CAPTURED PIECES",
            font=("Georgia", 10, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold_light"],
        ).pack(anchor="w", pady=(1, 4))

        tk.Label(
            content,
            text="White's trophies",
            font=("Georgia", 9),
            bg=self.theme["panel"],
            fg=self.theme["parchment"],
        ).pack(anchor="w")

        self.white_captures_label = tk.Label(
            content,
            text="—",
            font=("Segoe UI Symbol", 16),
            bg=self.theme["panel"],
            fg=self.theme["parchment"],
            anchor="w",
        )
        self.white_captures_label.pack(fill="x")

        tk.Label(
            content,
            text="Black's trophies",
            font=("Georgia", 9),
            bg=self.theme["panel"],
            fg=self.theme["parchment"],
        ).pack(anchor="w")

        self.black_captures_label = tk.Label(
            content,
            text="—",
            font=("Segoe UI Symbol", 16),
            bg=self.theme["panel"],
            fg=self.theme["parchment"],
            anchor="w",
        )
        self.black_captures_label.pack(fill="x", pady=(0, 3))

        self.add_divider(content)

        tk.Label(
            content,
            text="CHRONICLE OF MOVES",
            font=("Georgia", 10, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold_light"],
        ).pack(anchor="w", pady=(0, 4))

        log_frame = tk.Frame(content, bg=self.theme["panel"])
        log_frame.pack(fill="both", expand=True)

        self.move_list = tk.Listbox(
            log_frame,
            height=8,
            width=28,
            font=("Consolas", 9),
            bg="#1c1518",
            fg=self.theme["parchment"],
            selectbackground=self.theme["button_active"],
            selectforeground="white",
            highlightbackground=self.theme["gold"],
            highlightthickness=1,
            relief="flat",
            activestyle="none",
        )
        self.move_list.pack(side="left", fill="both", expand=True)

        scroll = tk.Scrollbar(
            log_frame,
            command=self.move_list.yview,
        )
        scroll.pack(side="right", fill="y")
        self.move_list.config(yscrollcommand=scroll.set)

        controls = tk.Frame(content, bg=self.theme["panel"])
        controls.pack(fill="x", pady=(8, 0))

        self.make_button(
            controls, "UNDO", self.undo_move, width=12, height=1
        ).grid(row=0, column=0, padx=3, pady=3, sticky="ew")

        self.make_button(
            controls, "FLIP BOARD", self.flip_board, width=12, height=1
        ).grid(row=0, column=1, padx=3, pady=3, sticky="ew")

        self.make_button(
            controls, "NEW GAME", self.restart_game, width=12, height=1
        ).grid(row=1, column=0, padx=3, pady=3, sticky="ew")

        self.make_button(
            controls, "CLAIM DRAW", self.claim_draw, width=12, height=1
        ).grid(row=1, column=1, padx=3, pady=3, sticky="ew")

        self.make_button(
            controls, "RESIGN", self.resign, width=12, height=1
        ).grid(row=2, column=0, padx=3, pady=3, sticky="ew")

        self.make_button(
            controls, "MENU", self.back_to_menu, width=12, height=1
        ).grid(row=2, column=1, padx=3, pady=3, sticky="ew")

        controls.grid_columnconfigure(0, weight=1)
        controls.grid_columnconfigure(1, weight=1)

    def add_divider(self, parent):
        tk.Frame(
            parent,
            height=1,
            bg=self.theme["gold"],
        ).pack(fill="x", pady=6)

    def back_to_menu(self):
        self.game_id += 1
        self.ai_thinking = False
        self.show_welcome()

    def restart_game(self):
        self.start_game(
            self.mode,
            self.ai_depth,
            self.human_color,
        )

    def flip_board(self):
        if self.ai_thinking:
            return

        self.flipped = not self.flipped
        self.draw_board()

    def game_is_finished(self):
        return (
            self.resigned_by is not None
            or self.draw_claimed
            or self.board.is_game_over(claim_draw=False)
        )

    def update_game_info(self):
        if self.board.turn == chess.WHITE:
            turn_name = "WHITE"
            turn_symbol = "♔"
        else:
            turn_name = "BLACK"
            turn_symbol = "♚"

        self.turn_label.config(text=f"{turn_name} TO MOVE")
        self.turn_icon.config(text=turn_symbol)

        if self.mode == "local":
            mode_text = "PASS AND PLAY"
        else:
            human_name = "White" if self.human_color else "Black"
            mode_text = f"VS COMPUTER  •  {LEVELS[self.ai_depth].upper()}  •  YOU: {human_name.upper()}"

        self.mode_label.config(text=mode_text)

        if self.resigned_by is not None:
            winner = "Black" if self.resigned_by else "White"
            status = f"{winner} wins by resignation."
        elif self.draw_claimed:
            status = "The draw has been claimed."
        elif self.board.is_checkmate():
            winner = "Black" if self.board.turn else "White"
            status = f"CHECKMATE — {winner} wins!"
        elif self.board.is_stalemate():
            status = "STALEMATE — the game is a draw."
        elif self.board.is_insufficient_material():
            status = "DRAW — insufficient material."
        elif self.board.is_seventyfive_moves():
            status = "DRAW — the 75-move rule."
        elif self.board.is_fivefold_repetition():
            status = "DRAW — fivefold repetition."
        elif self.ai_thinking:
            status = "The computer is considering its move..."
        elif self.board.is_check():
            status = self.notice or f"CHECK! {turn_name.title()} must protect the king."
        elif self.board.can_claim_draw():
            status = self.notice or "A draw can be claimed."
        else:
            status = self.notice or "Choose a piece, then a highlighted square."

        self.status_label.config(text=status)

        white_trophies = self.captured_by[chess.WHITE]
        black_trophies = self.captured_by[chess.BLACK]

        self.white_captures_label.config(
            text=" ".join(
                PIECE_SYMBOLS[piece.symbol()]
                for piece in white_trophies
            ) if white_trophies else "—"
        )

        self.black_captures_label.config(
            text=" ".join(
                PIECE_SYMBOLS[piece.symbol()]
                for piece in black_trophies
            ) if black_trophies else "—"
        )

    def refresh_move_list(self):
        self.move_list.delete(0, tk.END)

        for index in range(0, len(self.move_log), 2):
            move_number = index // 2 + 1
            white_move = self.move_log[index]
            black_move = (
                self.move_log[index + 1]
                if index + 1 < len(self.move_log)
                else ""
            )
            self.move_list.insert(
                tk.END,
                f"{move_number:>2}. {white_move:<9} {black_move}",
            )

        if self.move_log:
            self.move_list.see(tk.END)

    def square_from_display(self, display_row, display_column):
        if self.flipped:
            board_row = 7 - display_row
            board_column = 7 - display_column
        else:
            board_row = display_row
            board_column = display_column

        rank = 7 - board_row
        return chess.square(board_column, rank)

    def on_board_click(self, event):
        if self.game_is_finished() or self.ai_thinking:
            return

        if (
            self.mode == "computer"
            and self.board.turn != self.human_color
        ):
            return

        display_column = (
            event.x - self.BOARD_MARGIN
        ) // self.SQUARE_SIZE
        display_row = (
            event.y - self.BOARD_MARGIN
        ) // self.SQUARE_SIZE

        if not (
            0 <= display_row < 8
            and 0 <= display_column < 8
        ):
            return

        square = self.square_from_display(display_row, display_column)
        clicked_piece = self.board.piece_at(square)

        if self.selected_square is None:
            if clicked_piece is None:
                self.notice = "Choose one of your pieces."
                self.update_game_info()
                return

            if clicked_piece.color != self.board.turn:
                self.notice = "It is the other player's turn."
                self.update_game_info()
                return

            self.selected_square = square
            self.notice = "Choose a highlighted destination."
            self.update_game_info()
            self.draw_board()
            return

        if square == self.selected_square:
            self.selected_square = None
            self.notice = None
            self.update_game_info()
            self.draw_board()
            return

        if (
            clicked_piece is not None
            and clicked_piece.color == self.board.turn
        ):
            self.selected_square = square
            self.notice = "Choose a highlighted destination."
            self.update_game_info()
            self.draw_board()
            return

        matching_moves = [
            move for move in self.board.legal_moves
            if move.from_square == self.selected_square
            and move.to_square == square
        ]

        if not matching_moves:
            self.selected_square = None
            self.notice = "That move is not legal."
            self.update_game_info()
            self.draw_board()
            return

        if matching_moves[0].promotion:
            self.show_promotion_choice(matching_moves)
        else:
            self.commit_move(matching_moves[0])

    def show_promotion_choice(self, moves):
        popup = tk.Toplevel(self.root)
        popup.title("Choose Promotion")
        popup.configure(bg=self.theme["panel"])
        popup.resizable(False, False)
        popup.transient(self.root)
        popup.grab_set()

        tk.Label(
            popup,
            text="Choose your promotion",
            font=("Georgia", 12, "bold"),
            bg=self.theme["panel"],
            fg=self.theme["gold_light"],
        ).pack(padx=18, pady=12)

        row = tk.Frame(popup, bg=self.theme["panel"])
        row.pack(padx=12, pady=(0, 14))

        choices = [
            (chess.QUEEN, "Queen"),
            (chess.ROOK, "Rook"),
            (chess.BISHOP, "Bishop"),
            (chess.KNIGHT, "Knight"),
        ]

        for piece_type, name in choices:
            symbol = PIECE_SYMBOLS[
                chess.Piece(piece_type, self.board.turn).symbol()
            ]
            tk.Button(
                row,
                text=f"{symbol}\n{name}",
                command=lambda kind=piece_type: self.finish_promotion(
                    moves, kind, popup
                ),
                font=("Segoe UI Symbol", 15),
                bg=self.theme["button"],
                fg=self.theme["parchment"],
                activebackground=self.theme["button_active"],
                relief="raised",
                bd=2,
                cursor="hand2",
                width=7,
            ).pack(side="left", padx=4)

    def finish_promotion(self, moves, piece_type, popup):
        chosen = next(
            move for move in moves
            if move.promotion == piece_type
        )
        popup.destroy()
        self.commit_move(chosen)

    def save_undo_state(self):
        self.undo_stack.append({
            "board": self.board.copy(stack=True),
            "captured": {
                chess.WHITE: self.captured_by[chess.WHITE][:],
                chess.BLACK: self.captured_by[chess.BLACK][:],
            },
            "move_log": self.move_log[:],
            "last_move": self.last_move,
            "resigned_by": self.resigned_by,
            "draw_claimed": self.draw_claimed,
        })

    def commit_move(self, move):
        if self.game_is_finished():
            return

        self.save_undo_state()

        captured_piece = self.board.piece_at(move.to_square)
        if self.board.is_en_passant(move):
            captured_piece = chess.Piece(chess.PAWN, not self.board.turn)

        mover = self.board.turn
        san = self.board.san(move)

        if captured_piece is not None:
            self.captured_by[mover].append(captured_piece)

        self.board.push(move)
        self.move_log.append(san)
        self.last_move = move
        self.selected_square = None
        self.notice = None

        self.refresh_move_list()
        self.update_game_info()
        self.draw_board()

        if (
            self.mode == "computer"
            and self.board.turn != self.human_color
            and not self.game_is_finished()
        ):
            self.start_ai_turn()

    def undo_move(self):
        if self.ai_thinking:
            return

        if not self.undo_stack:
            self.notice = "There are no moves to undo."
            self.update_game_info()
            return

        moves_to_undo = 1

        # In computer mode, undo the player's move and the computer's reply.
        if (
            self.mode == "computer"
            and self.board.turn == self.human_color
            and len(self.undo_stack) >= 2
        ):
            moves_to_undo = 2

        state_index = len(self.undo_stack) - moves_to_undo
        state = self.undo_stack[state_index]

        self.board = state["board"]
        self.captured_by = state["captured"]
        self.move_log = state["move_log"]
        self.last_move = state["last_move"]
        self.resigned_by = state["resigned_by"]
        self.draw_claimed = state["draw_claimed"]
        self.selected_square = None
        self.notice = "The last move was undone."

        self.undo_stack = self.undo_stack[:state_index]

        self.refresh_move_list()
        self.update_game_info()
        self.draw_board()

        if (
            self.mode == "computer"
            and self.board.turn != self.human_color
            and not self.game_is_finished()
        ):
            self.start_ai_turn()

    def flip_board(self):
        if self.ai_thinking:
            return

        self.flipped = not self.flipped
        self.draw_board()

    def claim_draw(self):
        if self.game_is_finished():
            return

        if self.board.can_claim_draw():
            self.draw_claimed = True
            self.notice = None
        else:
            self.notice = "A draw cannot be claimed yet."

        self.update_game_info()
        self.draw_board()

    def resign(self):
        if self.game_is_finished() or self.ai_thinking:
            return

        if messagebox.askyesno(
            "Resign Game",
            "Are you sure you want to resign?",
            parent=self.root,
        ):
            self.resigned_by = self.board.turn
            self.notice = None
            self.update_game_info()
            self.draw_board()

    def start_ai_turn(self):
        if (
            self.mode != "computer"
            or self.board.turn == self.human_color
            or self.game_is_finished()
        ):
            return

        self.ai_thinking = True
        self.notice = None
        self.update_game_info()

        board_copy = self.board.copy(stack=True)
        depth = self.ai_depth
        token = self.game_id
        result_queue = queue.Queue()
        self.ai_queue = result_queue

        def worker():
            try:
                move = ChessAI.choose_move(board_copy, depth)
                result_queue.put((
                    token,
                    move.uci() if move is not None else None,
                    None,
                ))
            except Exception as error:
                result_queue.put((token, None, str(error)))

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(
            100,
            lambda: self.poll_ai_result(token, result_queue),
        )

    def poll_ai_result(self, token, result_queue):
        if token != self.game_id:
            return

        try:
            result_token, move_uci, error = result_queue.get_nowait()
        except queue.Empty:
            self.root.after(
                100,
                lambda: self.poll_ai_result(token, result_queue),
            )
            return

        if result_token != self.game_id:
            return

        self.ai_thinking = False

        if error:
            self.notice = f"Computer error: {error}"
            self.update_game_info()
            return

        if move_uci is None:
            self.update_game_info()
            return

        move = chess.Move.from_uci(move_uci)

        if move in self.board.legal_moves:
            self.commit_move(move)
        else:
            self.notice = "The computer returned an invalid move."
            self.update_game_info()

    def back_to_menu(self):
        self.game_id += 1
        self.ai_thinking = False
        self.show_welcome()

    def draw_board(self):
        self.canvas.delete("all")

        margin = self.BOARD_MARGIN
        square_size = self.SQUARE_SIZE
        canvas_size = self.CANVAS_SIZE

        # Layered wooden frame
        self.canvas.create_rectangle(
            4, 4, canvas_size - 4, canvas_size - 4,
            fill="#1d1217",
            outline=self.theme["gold"],
            width=3,
        )
        self.canvas.create_rectangle(
            11, 11, canvas_size - 11, canvas_size - 11,
            fill=self.theme["wood"],
            outline=self.theme["gold_light"],
            width=1,
        )
        self.canvas.create_rectangle(
            margin - 4,
            margin - 4,
            margin + self.BOARD_SIZE + 4,
            margin + self.BOARD_SIZE + 4,
            fill="#302024",
            outline=self.theme["gold"],
            width=2,
        )

        # Corner studs
        for x, y in (
            (17, 17),
            (canvas_size - 17, 17),
            (17, canvas_size - 17),
            (canvas_size - 17, canvas_size - 17),
        ):
            self.canvas.create_oval(
                x - 4, y - 4, x + 4, y + 4,
                fill=self.theme["gold_light"],
                outline=self.theme["gold"],
            )

        legal_targets = set()
        if self.selected_square is not None:
            legal_targets = {
                move.to_square
                for move in self.board.legal_moves
                if move.from_square == self.selected_square
            }

        for display_row in range(8):
            for display_column in range(8):
                square = self.square_from_display(
                    display_row,
                    display_column,
                )
                board_row = 7 - chess.square_rank(square)
                board_column = chess.square_file(square)

                x1 = margin + display_column * square_size
                y1 = margin + display_row * square_size
                x2 = x1 + square_size
                y2 = y1 + square_size

                if (board_row + board_column) % 2 == 0:
                    square_color = self.theme["light_square"]
                else:
                    square_color = self.theme["dark_square"]

                self.canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=square_color,
                    outline="#352821",
                    width=1,
                )

                if (
                    self.last_move is not None
                    and square in (
                        self.last_move.from_square,
                        self.last_move.to_square,
                    )
                ):
                    self.canvas.create_rectangle(
                        x1 + 3, y1 + 3, x2 - 3, y2 - 3,
                        outline=self.theme["gold"],
                        width=2,
                    )

                if square == self.selected_square:
                    self.canvas.create_rectangle(
                        x1 + 2, y1 + 2, x2 - 2, y2 - 2,
                        outline="#ffe16b",
                        width=4,
                    )

                piece = self.board.piece_at(square)

                if piece is not None:
                    symbol = PIECE_SYMBOLS[piece.symbol()]
                    center_x = x1 + square_size / 2
                    center_y = y1 + square_size / 2

                    if piece.color == chess.WHITE:
                        fill = self.theme["white_piece"]
                        shadow = self.theme["white_shadow"]
                    else:
                        fill = self.theme["black_piece"]
                        shadow = self.theme["black_shadow"]

                    self.canvas.create_text(
                        center_x + 1,
                        center_y + 2,
                        text=symbol,
                        font=("Segoe UI Symbol", 40),
                        fill=shadow,
                    )
                    self.canvas.create_text(
                        center_x,
                        center_y,
                        text=symbol,
                        font=("Segoe UI Symbol", 40),
                        fill=fill,
                    )

                if square in legal_targets:
                    center_x = x1 + square_size / 2
                    center_y = y1 + square_size / 2

                    if piece is None:
                        self.canvas.create_oval(
                            center_x - 5,
                            center_y - 5,
                            center_x + 5,
                            center_y + 5,
                            fill=self.theme["gold"],
                            outline="",
                        )
                    else:
                        self.canvas.create_oval(
                            x1 + 5,
                            y1 + 5,
                            x2 - 5,
                            y2 - 5,
                            outline=self.theme["gold_light"],
                            width=3,
                        )

                if self.board.is_check():
                    king_square = self.board.king(self.board.turn)
                    if square == king_square:
                        self.canvas.create_rectangle(
                            x1 + 3, y1 + 3, x2 - 3, y2 - 3,
                            outline="#b8423f",
                            width=4,
                        )

        # Board coordinates
        for display_column in range(8):
            board_column = (
                7 - display_column if self.flipped else display_column
            )
            file_name = chess.FILE_NAMES[board_column]
            x = margin + display_column * square_size + square_size / 2

            self.canvas.create_text(
                x, margin / 2,
                text=file_name,
                fill=self.theme["gold_light"],
                font=("Georgia", 10, "bold"),
            )
            self.canvas.create_text(
                x, margin + self.BOARD_SIZE + margin / 2,
                text=file_name,
                fill=self.theme["gold_light"],
                font=("Georgia", 10, "bold"),
            )

        for display_row in range(8):
            board_row = 7 - display_row if self.flipped else display_row
            rank_name = str(8 - board_row)
            y = margin + display_row * square_size + square_size / 2

            self.canvas.create_text(
                margin / 2, y,
                text=rank_name,
                fill=self.theme["gold_light"],
                font=("Georgia", 10, "bold"),
            )
            self.canvas.create_text(
                margin + self.BOARD_SIZE + margin / 2, y,
                text=rank_name,
                fill=self.theme["gold_light"],
                font=("Georgia", 10, "bold"),
            )


if __name__ == "__main__":
    root = tk.Tk()
    app = ChessApp(root)
    root.mainloop()