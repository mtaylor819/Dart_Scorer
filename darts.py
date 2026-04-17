import csv
import sqlite3
import traceback
from contextlib import closing
from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_TITLE = "The Rat Trap Scoring App"
DB_PATH = Path(__file__).with_name("darts_stats.db")
BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "logo.png"
SPLASH_DELAY_MS = 3000

MATCH_SECTIONS = [
    ("Team 701", 701, 4, 3),
    ("Pairs 501", 501, 2, 3),
    ("Pairs 501", 501, 2, 3),
    ("Singles 501", 501, 1, 3),
    ("Singles 501", 501, 1, 3),
    ("Singles 501", 501, 1, 3),
    ("Singles 501", 501, 1, 3),
]

TEAM_LABELS = {
    "Team 701": "Team",
    "Pairs 501": "Pair",
    "Singles 501": "Player",
}


class Database:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._init_db()

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with closing(self.connect()) as conn:
            conn.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS players (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    active INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS matches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    match_date TEXT NOT NULL,
                    opponent TEXT NOT NULL,
                    venue TEXT,
                    notes TEXT
                );

                CREATE TABLE IF NOT EXISTS legs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    match_id INTEGER NOT NULL,
                    section_index INTEGER NOT NULL,
                    section_name TEXT NOT NULL,
                    format_points INTEGER NOT NULL,
                    players_in_side INTEGER NOT NULL,
                    leg_number INTEGER NOT NULL,
                    side_label TEXT,
                    won_leg INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(match_id) REFERENCES matches(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS leg_players (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    leg_id INTEGER NOT NULL,
                    player_id INTEGER NOT NULL,
                    batting_order INTEGER NOT NULL,
                    FOREIGN KEY(leg_id) REFERENCES legs(id) ON DELETE CASCADE,
                    FOREIGN KEY(player_id) REFERENCES players(id)
                );

                CREATE TABLE IF NOT EXISTS visits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    leg_id INTEGER NOT NULL,
                    player_id INTEGER NOT NULL,
                    visit_number INTEGER NOT NULL,
                    score INTEGER NOT NULL DEFAULT 0,
                    darts_thrown INTEGER NOT NULL DEFAULT 3,
                    start_miss_doubles INTEGER NOT NULL DEFAULT 0,
                    finish_miss_doubles INTEGER NOT NULL DEFAULT 0,
                    start_double_hit INTEGER NOT NULL DEFAULT 0,
                    finish_double_hit INTEGER NOT NULL DEFAULT 0,
                    checkout_value INTEGER NOT NULL DEFAULT 0,
                    is_bust INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(leg_id) REFERENCES legs(id) ON DELETE CASCADE,
                    FOREIGN KEY(player_id) REFERENCES players(id)
                );
                """
            )
            conn.commit()

    def add_player(self, name: str):
        with closing(self.connect()) as conn:
            conn.execute("INSERT INTO players(name) VALUES (?)", (name.strip(),))
            conn.commit()

    def get_players(self):
        with closing(self.connect()) as conn:
            return conn.execute(
                "SELECT id, name FROM players WHERE active = 1 ORDER BY name"
            ).fetchall()

    def add_match(self, match_date: str, opponent: str, venue: str, notes: str) -> int:
        with closing(self.connect()) as conn:
            cur = conn.execute(
                "INSERT INTO matches(match_date, opponent, venue, notes) VALUES (?, ?, ?, ?)",
                (match_date.strip(), opponent.strip(), venue.strip(), notes.strip()),
            )
            conn.commit()
            return cur.lastrowid

    def get_matches(self):
        with closing(self.connect()) as conn:
            return conn.execute(
                "SELECT id, match_date, opponent, venue, notes FROM matches ORDER BY match_date DESC, id DESC"
            ).fetchall()

    def get_match_by_id(self, match_id: int):
        with closing(self.connect()) as conn:
            return conn.execute(
                "SELECT id, match_date, opponent, venue, notes FROM matches WHERE id = ?",
                (match_id,),
            ).fetchone()

    def get_leg_count_for_section(self, match_id: int, section_index: int) -> int:
        with closing(self.connect()) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM legs WHERE match_id = ? AND section_index = ?",
                (match_id, section_index),
            ).fetchone()
            return int(row["cnt"] or 0)

    def create_leg(
        self,
        match_id: int,
        section_index: int,
        section_name: str,
        format_points: int,
        players_in_side: int,
        leg_number: int,
        side_label: str,
        won_leg: int,
        player_ids: list[int],
    ) -> int:
        with closing(self.connect()) as conn:
            cur = conn.execute(
                """
                INSERT INTO legs (
                    match_id, section_index, section_name, format_points,
                    players_in_side, leg_number, side_label, won_leg
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    match_id,
                    section_index,
                    section_name,
                    format_points,
                    players_in_side,
                    leg_number,
                    side_label,
                    won_leg,
                ),
            )
            leg_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO leg_players(leg_id, player_id, batting_order) VALUES (?, ?, ?)",
                [(leg_id, pid, i + 1) for i, pid in enumerate(player_ids)],
            )
            conn.commit()
            return leg_id

    def add_visit(
        self,
        leg_id: int,
        player_id: int,
        visit_number: int,
        score: int,
        darts_thrown: int,
        start_miss_doubles: int,
        finish_miss_doubles: int,
        start_double_hit: int,
        finish_double_hit: int,
        checkout_value: int,
        is_bust: int,
    ):
        with closing(self.connect()) as conn:
            conn.execute(
                """
                INSERT INTO visits (
                    leg_id, player_id, visit_number, score, darts_thrown,
                    start_miss_doubles, finish_miss_doubles, start_double_hit,
                    finish_double_hit, checkout_value, is_bust
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    leg_id,
                    player_id,
                    visit_number,
                    score,
                    darts_thrown,
                    start_miss_doubles,
                    finish_miss_doubles,
                    start_double_hit,
                    finish_double_hit,
                    checkout_value,
                    is_bust,
                ),
            )
            conn.commit()

    def update_visit(
        self,
        visit_id: int,
        player_id: int,
        score: int,
        darts_thrown: int,
        start_miss_doubles: int,
        finish_miss_doubles: int,
        start_double_hit: int,
        finish_double_hit: int,
        checkout_value: int,
        is_bust: int,
    ):
        with closing(self.connect()) as conn:
            conn.execute(
                """
                UPDATE visits
                SET player_id = ?,
                    score = ?,
                    darts_thrown = ?,
                    start_miss_doubles = ?,
                    finish_miss_doubles = ?,
                    start_double_hit = ?,
                    finish_double_hit = ?,
                    checkout_value = ?,
                    is_bust = ?
                WHERE id = ?
                """,
                (
                    player_id,
                    score,
                    darts_thrown,
                    start_miss_doubles,
                    finish_miss_doubles,
                    start_double_hit,
                    finish_double_hit,
                    checkout_value,
                    is_bust,
                    visit_id,
                ),
            )
            conn.commit()

    def delete_last_visit(self, leg_id: int) -> bool:
        with closing(self.connect()) as conn:
            row = conn.execute(
                "SELECT id FROM visits WHERE leg_id = ? ORDER BY visit_number DESC, id DESC LIMIT 1",
                (leg_id,),
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM visits WHERE id = ?", (row["id"],))
            conn.commit()
            return True

    def delete_visit_by_id(self, visit_id: int):
        with closing(self.connect()) as conn:
            conn.execute("DELETE FROM visits WHERE id = ?", (visit_id,))
            conn.commit()

    def renumber_visits(self, leg_id: int):
        with closing(self.connect()) as conn:
            rows = conn.execute(
                "SELECT id FROM visits WHERE leg_id = ? ORDER BY visit_number ASC, id ASC",
                (leg_id,),
            ).fetchall()
            for index, row in enumerate(rows, start=1):
                conn.execute(
                    "UPDATE visits SET visit_number = ? WHERE id = ?",
                    (index, row["id"]),
                )
            conn.commit()

    def delete_leg(self, leg_id: int):
        with closing(self.connect()) as conn:
            conn.execute("DELETE FROM legs WHERE id = ?", (leg_id,))
            conn.commit()

    def delete_last_leg(self, match_id: int, section_index: int) -> bool:
        with closing(self.connect()) as conn:
            row = conn.execute(
                "SELECT id FROM legs WHERE match_id = ? AND section_index = ? ORDER BY leg_number DESC, id DESC LIMIT 1",
                (match_id, section_index),
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM legs WHERE id = ?", (row["id"],))
            conn.commit()
            return True

    def get_legs_for_match_section(self, match_id: int, section_index: int):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT id, leg_number, side_label, won_leg
                FROM legs
                WHERE match_id = ? AND section_index = ?
                ORDER BY leg_number ASC, id ASC
                """,
                (match_id, section_index),
            ).fetchall()

    def get_leg_by_id(self, leg_id: int):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT id, match_id, section_index, section_name, format_points,
                       players_in_side, leg_number, side_label, won_leg
                FROM legs
                WHERE id = ?
                """,
                (leg_id,),
            ).fetchone()

    def update_leg_meta(self, leg_id: int, side_label: str, won_leg: int):
        with closing(self.connect()) as conn:
            conn.execute(
                "UPDATE legs SET side_label = ?, won_leg = ? WHERE id = ?",
                (side_label, won_leg, leg_id),
            )
            conn.commit()

    def get_leg_players(self, leg_id: int):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT lp.player_id, lp.batting_order, p.name
                FROM leg_players lp
                JOIN players p ON p.id = lp.player_id
                WHERE lp.leg_id = ?
                ORDER BY lp.batting_order ASC
                """,
                (leg_id,),
            ).fetchall()

    def set_leg_player_order(self, leg_id: int, player_ids: list[int]):
        with closing(self.connect()) as conn:
            conn.execute("DELETE FROM leg_players WHERE leg_id = ?", (leg_id,))
            conn.executemany(
                "INSERT INTO leg_players(leg_id, player_id, batting_order) VALUES (?, ?, ?)",
                [(leg_id, pid, i + 1) for i, pid in enumerate(player_ids)],
            )
            conn.commit()

    def get_leg_visits(self, leg_id: int):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT
                    v.id,
                    v.player_id,
                    v.visit_number,
                    p.name AS player_name,
                    v.score,
                    v.darts_thrown,
                    v.start_miss_doubles,
                    v.finish_miss_doubles,
                    v.start_double_hit,
                    v.finish_double_hit,
                    v.checkout_value,
                    v.is_bust
                FROM visits v
                JOIN players p ON p.id = v.player_id
                WHERE v.leg_id = ?
                ORDER BY v.visit_number ASC, v.id ASC
                """,
                (leg_id,),
            ).fetchall()

    def team_summary(self):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM matches) AS matches_played,
                    (SELECT COUNT(*) FROM legs) AS legs_played,
                    COALESCE(SUM(v.score), 0) AS total_points,
                    COALESCE(SUM(v.darts_thrown), 0) AS total_darts,
                    ROUND(
                        CASE WHEN SUM(v.darts_thrown) > 0
                            THEN (SUM(v.score) * 3.0) / SUM(v.darts_thrown)
                            ELSE 0
                        END,
                        2
                    ) AS team_average,
                    COALESCE(SUM(v.start_miss_doubles), 0) AS missed_start_doubles,
                    COALESCE(SUM(v.finish_miss_doubles), 0) AS missed_finish_doubles,
                    COALESCE(SUM(v.start_double_hit), 0) AS start_hits,
                    COALESCE(SUM(v.finish_double_hit), 0) AS finish_hits,
                    ROUND(
                        CASE WHEN SUM(v.start_double_hit) + SUM(v.start_miss_doubles) > 0
                            THEN SUM(v.start_double_hit) * 100.0 /
                                 (SUM(v.start_double_hit) + SUM(v.start_miss_doubles))
                            ELSE 0
                        END,
                        2
                    ) AS start_pct,
                    ROUND(
                        CASE WHEN SUM(v.finish_double_hit) + SUM(v.finish_miss_doubles) > 0
                            THEN SUM(v.finish_double_hit) * 100.0 /
                                 (SUM(v.finish_double_hit) + SUM(v.finish_miss_doubles))
                            ELSE 0
                        END,
                        2
                    ) AS finish_pct,
                    MAX(v.score) AS highest_score_visit,
                    MAX(v.checkout_value) AS highest_checkout
                FROM visits v
                """
            ).fetchone()

    def player_summary(self):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT
                    p.id,
                    p.name,
                    COUNT(v.id) AS visits,
                    COUNT(DISTINCT v.leg_id) AS legs_played,
                    COALESCE(SUM(v.score), 0) AS total_points,
                    COALESCE(SUM(v.darts_thrown), 0) AS total_darts,
                    ROUND(
                        CASE WHEN SUM(v.darts_thrown) > 0
                            THEN (SUM(v.score) * 3.0) / SUM(v.darts_thrown)
                            ELSE 0
                        END,
                        2
                    ) AS scoring_average,
                    COALESCE(SUM(v.start_miss_doubles), 0) AS missed_start_doubles,
                    COALESCE(SUM(v.finish_miss_doubles), 0) AS missed_finish_doubles,
                    ROUND(
                        CASE WHEN SUM(v.start_double_hit) + SUM(v.start_miss_doubles) > 0
                            THEN SUM(v.start_double_hit) * 100.0 /
                                 (SUM(v.start_double_hit) + SUM(v.start_miss_doubles))
                            ELSE 0
                        END,
                        2
                    ) AS start_pct,
                    ROUND(
                        CASE WHEN SUM(v.finish_double_hit) + SUM(v.finish_miss_doubles) > 0
                            THEN SUM(v.finish_double_hit) * 100.0 /
                                 (SUM(v.finish_double_hit) + SUM(v.finish_miss_doubles))
                            ELSE 0
                        END,
                        2
                    ) AS finish_pct,
                    COALESCE(SUM(CASE WHEN v.score >= 100 THEN 1 ELSE 0 END), 0) AS tons,
                    COALESCE(SUM(CASE WHEN v.score >= 140 THEN 1 ELSE 0 END), 0) AS tons_140,
                    COALESCE(SUM(CASE WHEN v.score = 180 THEN 1 ELSE 0 END), 0) AS maxes,
                    MAX(v.score) AS highest_score_visit,
                    MAX(v.checkout_value) AS highest_checkout
                FROM players p
                LEFT JOIN visits v ON v.player_id = p.id
                WHERE p.active = 1
                GROUP BY p.id, p.name
                ORDER BY scoring_average DESC, p.name ASC
                """
            ).fetchall()

    def pair_summary(self):
        with closing(self.connect()) as conn:
            rows = conn.execute(
                """
                SELECT
                    l.id AS leg_id,
                    l.won_leg,
                    p.name AS player_name,
                    v.score,
                    v.darts_thrown,
                    v.start_miss_doubles,
                    v.finish_miss_doubles,
                    v.start_double_hit,
                    v.finish_double_hit,
                    v.checkout_value
                FROM legs l
                JOIN visits v ON v.leg_id = l.id
                JOIN players p ON p.id = v.player_id
                WHERE l.section_name = 'Pairs 501'
                ORDER BY l.id, p.name
                """
            ).fetchall()

        grouped = {}
        for row in rows:
            grouped.setdefault(row["leg_id"], []).append(row)

        summary = {}
        for _, leg_rows in grouped.items():
            names = sorted({row["player_name"] for row in leg_rows})
            if len(names) != 2:
                continue
            pair_name = " & ".join(names)
            pair = summary.setdefault(
                pair_name,
                {
                    "pair_name": pair_name,
                    "legs": 0,
                    "wins": 0,
                    "points": 0,
                    "darts": 0,
                    "miss_start": 0,
                    "miss_finish": 0,
                    "start_hits": 0,
                    "finish_hits": 0,
                    "high_visit": 0,
                    "high_checkout": 0,
                },
            )
            pair["legs"] += 1
            pair["wins"] += int(leg_rows[0]["won_leg"])
            for row in leg_rows:
                pair["points"] += row["score"]
                pair["darts"] += row["darts_thrown"]
                pair["miss_start"] += row["start_miss_doubles"]
                pair["miss_finish"] += row["finish_miss_doubles"]
                pair["start_hits"] += row["start_double_hit"]
                pair["finish_hits"] += row["finish_double_hit"]
                pair["high_visit"] = max(pair["high_visit"], row["score"])
                pair["high_checkout"] = max(pair["high_checkout"], row["checkout_value"])

        output = []
        for pair in summary.values():
            start_attempts = pair["start_hits"] + pair["miss_start"]
            finish_attempts = pair["finish_hits"] + pair["miss_finish"]
            output.append(
                {
                    "pair_name": pair["pair_name"],
                    "legs": pair["legs"],
                    "wins": pair["wins"],
                    "win_pct": round((pair["wins"] * 100.0 / pair["legs"]) if pair["legs"] else 0, 2),
                    "avg": round((pair["points"] * 3.0 / pair["darts"]) if pair["darts"] else 0, 2),
                    "start_pct": round((pair["start_hits"] * 100.0 / start_attempts) if start_attempts else 0, 2),
                    "finish_pct": round((pair["finish_hits"] * 100.0 / finish_attempts) if finish_attempts else 0, 2),
                    "high_visit": pair["high_visit"],
                    "high_checkout": pair["high_checkout"],
                }
            )
        output.sort(key=lambda item: (-item["win_pct"], -item["avg"], item["pair_name"]))
        return output

    def get_recent_visits(self, limit: int = 300):
        with closing(self.connect()) as conn:
            return conn.execute(
                """
                SELECT
                    m.match_date,
                    m.opponent,
                    l.section_name,
                    l.leg_number,
                    l.side_label,
                    p.name AS player_name,
                    v.visit_number,
                    v.score,
                    v.darts_thrown,
                    v.start_miss_doubles,
                    v.finish_miss_doubles,
                    v.checkout_value,
                    v.is_bust
                FROM visits v
                JOIN legs l ON l.id = v.leg_id
                JOIN matches m ON m.id = l.match_id
                JOIN players p ON p.id = v.player_id
                ORDER BY v.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    def export_player_summary_csv(self, output_path: str):
        rows = self.player_summary()
        with open(output_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "Player",
                    "Visits",
                    "Legs Played",
                    "Total Points",
                    "Total Darts",
                    "Average",
                    "Missed Start",
                    "Missed Finish",
                    "Start %",
                    "Finish %",
                    "100+",
                    "140+",
                    "180s",
                    "Highest Visit",
                    "Highest Checkout",
                ]
            )
            for row in rows:
                writer.writerow(
                    [
                        row["name"],
                        row["visits"],
                        row["legs_played"],
                        row["total_points"],
                        row["total_darts"],
                        row["scoring_average"],
                        row["missed_start_doubles"],
                        row["missed_finish_doubles"],
                        row["start_pct"],
                        row["finish_pct"],
                        row["tons"],
                        row["tons_140"],
                        row["maxes"],
                        row["highest_score_visit"] or 0,
                        row["highest_checkout"] or 0,
                    ]
                )


class DartsStatsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1500x960")
        self.minsize(1360, 880)

        self.db = Database(DB_PATH)
        self.current_match_id = None
        self.selected_section_index = 0
        self.selected_section = MATCH_SECTIONS[0]

        self.live_leg_id = None
        self.live_leg_started = False
        self.live_players = []
        self.live_player_ids = []
        self.live_remaining = 0
        self.live_leg_format = 0
        self.current_turn_index = 0
        self.current_visit_number = 1
        self.first_throw_var = tk.StringVar()

        self.logo_image = None
        self.header_logo_image = None
        self.window_icon = None
        self.splash_frame = None
        self.main_container = None
        self.notebook = None

        self.edit_match_var = tk.StringVar()
        self.edit_section_var = tk.StringVar()
        self.edit_leg_var = tk.StringVar()
        self.edit_selected_visit_id = None
        self.edit_selected_leg_id = None
        self.edit_player_var = tk.StringVar()
        self.edit_score_var = tk.StringVar(value="0")
        self.edit_darts_var = tk.StringVar(value="3")
        self.edit_start_miss_var = tk.StringVar(value="0")
        self.edit_finish_miss_var = tk.StringVar(value="0")
        self.edit_checkout_var = tk.StringVar(value="0")
        self.edit_start_hit_var = tk.IntVar(value=0)
        self.edit_finish_hit_var = tk.IntVar(value=0)
        self.edit_bust_var = tk.IntVar(value=0)

        if LOGO_PATH.exists():
            try:
                self.window_icon = tk.PhotoImage(file=str(LOGO_PATH))
                self.iconphoto(True, self.window_icon)
            except Exception:
                pass

        self.report_callback_exception = self._report_callback_exception

        self._build_splash_screen()
        self.after(SPLASH_DELAY_MS, self._show_main_app)

    def _report_callback_exception(self, exc, val, tb):
        detail = "".join(traceback.format_exception(exc, val, tb))
        messagebox.showerror(APP_TITLE, f"Unexpected error:\n\n{val}\n\n{detail}")

    def _build_splash_screen(self):
        self.splash_frame = tk.Frame(self, bg="white")
        self.splash_frame.pack(fill="both", expand=True)

        if LOGO_PATH.exists():
            try:
                self.logo_image = tk.PhotoImage(file=str(LOGO_PATH))
                splash_label = tk.Label(self.splash_frame, image=self.logo_image, bg="white")
                splash_label.pack(expand=True, pady=(30, 10))
            except Exception:
                tk.Label(
                    self.splash_frame,
                    text=APP_TITLE,
                    font=("Arial", 28, "bold"),
                    bg="white",
                ).pack(expand=True)
        else:
            tk.Label(
                self.splash_frame,
                text=APP_TITLE,
                font=("Arial", 28, "bold"),
                bg="white",
            ).pack(expand=True)

        tk.Label(
            self.splash_frame,
            text=APP_TITLE,
            font=("Arial", 22, "bold"),
            bg="white",
        ).pack(pady=(0, 30))

    def _show_main_app(self):
        if self.splash_frame is not None:
            self.splash_frame.destroy()
            self.splash_frame = None

        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        self.main_container = ttk.Frame(self)
        self.main_container.pack(fill="both", expand=True)

        header = ttk.Frame(self.main_container, padding=10)
        header.pack(fill="x")

        if LOGO_PATH.exists():
            try:
                full_logo = tk.PhotoImage(file=str(LOGO_PATH))
                self.header_logo_image = full_logo.subsample(5, 5)
                ttk.Label(header, image=self.header_logo_image).pack(side="left", padx=(0, 10))
            except Exception:
                self.header_logo_image = None

        ttk.Label(header, text=APP_TITLE, font=("Arial", 20, "bold")).pack(side="left")

        self.notebook = ttk.Notebook(self.main_container)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.players_tab = ttk.Frame(self.notebook)
        self.entry_tab = ttk.Frame(self.notebook)
        self.edit_tab = ttk.Frame(self.notebook)
        self.team_tab = ttk.Frame(self.notebook)
        self.players_stats_tab = ttk.Frame(self.notebook)
        self.pairs_tab = ttk.Frame(self.notebook)
        self.history_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.players_tab, text="Players")
        self.notebook.add(self.entry_tab, text="Throw Entry")
        self.notebook.add(self.edit_tab, text="Edit Saved Data")
        self.notebook.add(self.team_tab, text="Team Dashboard")
        self.notebook.add(self.players_stats_tab, text="Player Rankings")
        self.notebook.add(self.pairs_tab, text="Pairs Rankings")
        self.notebook.add(self.history_tab, text="Recent Visits")

        self._build_players_tab()
        self._build_entry_tab()
        self._build_edit_tab()
        self._build_team_tab()
        self._build_player_rankings_tab()
        self._build_pairs_tab()
        self._build_history_tab()

    def _build_players_tab(self):
        wrap = ttk.Frame(self.players_tab, padding=16)
        wrap.pack(fill="both", expand=True)

        top = ttk.LabelFrame(wrap, text="Add Player", padding=12)
        top.pack(fill="x")

        ttk.Label(top, text="Player name").pack(side="left")
        self.player_name_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.player_name_var, width=30).pack(side="left", padx=8)
        ttk.Button(top, text="Add Player", command=self.add_player).pack(side="left")

        list_frame = ttk.LabelFrame(wrap, text="Active Players", padding=12)
        list_frame.pack(fill="both", expand=True, pady=(12, 0))

        self.players_listbox = tk.Listbox(list_frame, font=("Arial", 12))
        self.players_listbox.pack(fill="both", expand=True)

    def _build_entry_tab(self):
        outer = ttk.Frame(self.entry_tab, padding=12)
        outer.pack(fill="both", expand=True)

        setup = ttk.LabelFrame(outer, text="Match Setup", padding=12)
        setup.pack(fill="x")

        self.match_date_var = tk.StringVar(value=str(date.today()))
        self.opponent_var = tk.StringVar()
        self.venue_var = tk.StringVar()
        self.notes_var = tk.StringVar()

        fields = [
            ("Date", self.match_date_var, 14),
            ("Opponent", self.opponent_var, 20),
            ("Venue", self.venue_var, 18),
            ("Notes", self.notes_var, 24),
        ]
        for i, (label, variable, width) in enumerate(fields):
            ttk.Label(setup, text=label).grid(row=0, column=i * 2, sticky="w", padx=(0, 6), pady=4)
            ttk.Entry(setup, textvariable=variable, width=width).grid(row=0, column=i * 2 + 1, sticky="w", padx=(0, 12), pady=4)

        ttk.Button(setup, text="Create Match", command=self.create_match).grid(row=0, column=8, padx=4)
        ttk.Button(setup, text="Refresh", command=self.refresh_all).grid(row=0, column=9, padx=4)

        ttk.Label(setup, text="Current match").grid(row=1, column=0, sticky="w", pady=(12, 0))
        self.match_select = ttk.Combobox(setup, state="readonly", width=70)
        self.match_select.grid(row=1, column=1, columnspan=6, sticky="w", pady=(12, 0))
        self.match_select.bind("<<ComboboxSelected>>", lambda event: self._set_match_id_from_combo())

        lineup = ttk.LabelFrame(outer, text="Section and Line-Up", padding=12)
        lineup.pack(fill="x", pady=(12, 0))

        self.section_var = tk.StringVar()
        section_names = [
            f"{i + 1}. {name} ({legs} legs)"
            for i, (name, _, _, legs) in enumerate(MATCH_SECTIONS)
        ]
        self.section_combo = ttk.Combobox(lineup, state="readonly", textvariable=self.section_var, values=section_names, width=40)
        self.section_combo.grid(row=0, column=0, sticky="w")
        self.section_combo.current(0)
        self.section_combo.bind("<<ComboboxSelected>>", lambda event: self.on_section_changed())

        self.section_status_var = tk.StringVar(value="No match selected")
        ttk.Label(lineup, textvariable=self.section_status_var).grid(row=0, column=1, sticky="w", padx=16)

        ttk.Label(lineup, text="Side label").grid(row=1, column=0, sticky="w", pady=(10, 0))
        self.side_label_var = tk.StringVar(value="Team A")
        ttk.Entry(lineup, textvariable=self.side_label_var, width=20).grid(row=1, column=1, sticky="w", pady=(10, 0))

        ttk.Label(lineup, text="Won leg?").grid(row=1, column=2, sticky="w", pady=(10, 0))
        self.won_leg_var = tk.IntVar(value=1)
        ttk.Checkbutton(lineup, variable=self.won_leg_var).grid(row=1, column=3, sticky="w", pady=(10, 0))

        ttk.Label(lineup, text="First thrower").grid(row=1, column=4, sticky="w", pady=(10, 0), padx=(12, 0))
        self.first_throw_combo = ttk.Combobox(
            lineup,
            state="readonly",
            textvariable=self.first_throw_var,
            width=18,
        )
        self.first_throw_combo.grid(row=1, column=5, sticky="w", pady=(10, 0))

        self.lineup_frame = ttk.Frame(lineup)
        self.lineup_frame.grid(row=2, column=0, columnspan=6, sticky="w", pady=(12, 0))
        self.lineup_vars = []
        self.rebuild_lineup_selectors()

        ttk.Button(lineup, text="Start New Leg", command=self.start_leg).grid(row=3, column=0, sticky="w", pady=(12, 0))
        ttk.Button(lineup, text="Undo Last Saved Leg", command=self.undo_last_leg).grid(row=3, column=1, sticky="w", padx=8, pady=(12, 0))

        live = ttk.LabelFrame(outer, text="Throw-by-Throw Entry", padding=12)
        live.pack(fill="both", expand=True, pady=(12, 0))

        self.live_status_var = tk.StringVar(value="No active leg")
        ttk.Label(live, textvariable=self.live_status_var, font=("Arial", 12, "bold")).pack(anchor="w")

        status_row = ttk.Frame(live)
        status_row.pack(fill="x", pady=(10, 8))

        self.current_player_var = tk.StringVar(value="-")
        self.current_remaining_var = tk.StringVar(value="-")
        self.visit_no_var = tk.StringVar(value="Visit 1")

        ttk.Label(status_row, text="Current player:").pack(side="left")
        ttk.Label(status_row, textvariable=self.current_player_var).pack(side="left", padx=(4, 16))
        ttk.Label(status_row, text="Remaining:").pack(side="left")
        ttk.Label(status_row, textvariable=self.current_remaining_var).pack(side="left", padx=(4, 16))
        ttk.Label(status_row, textvariable=self.visit_no_var).pack(side="left")

        form = ttk.Frame(live)
        form.pack(fill="x")

        self.visit_score_var = tk.StringVar(value="0")
        self.visit_darts_var = tk.StringVar(value="3")
        self.visit_start_miss_var = tk.StringVar(value="0")
        self.visit_finish_miss_var = tk.StringVar(value="0")
        self.visit_checkout_var = tk.StringVar(value="0")
        self.visit_start_hit_var = tk.IntVar(value=0)
        self.visit_finish_hit_var = tk.IntVar(value=0)
        self.visit_bust_var = tk.IntVar(value=0)

        inputs = [
            ("Throw score", self.visit_score_var),
            ("Darts thrown", self.visit_darts_var),
            ("Missed doubles to start", self.visit_start_miss_var),
            ("Missed doubles to finish", self.visit_finish_miss_var),
            ("Checkout", self.visit_checkout_var),
        ]
        for i, (label, variable) in enumerate(inputs):
            ttk.Label(form, text=label).grid(row=0, column=i, sticky="w", padx=4)
            ttk.Entry(form, textvariable=variable, width=10).grid(row=1, column=i, sticky="w", padx=4, pady=(0, 8))

        ttk.Checkbutton(form, text="Start double hit", variable=self.visit_start_hit_var).grid(row=1, column=5, padx=8)
        ttk.Checkbutton(form, text="Finish double hit", variable=self.visit_finish_hit_var).grid(row=1, column=6, padx=8)
        ttk.Checkbutton(form, text="Bust", variable=self.visit_bust_var).grid(row=1, column=7, padx=8)
        ttk.Button(form, text="Save Throw", command=self.save_visit).grid(row=1, column=8, padx=8)
        ttk.Button(form, text="Undo Last Throw", command=self.undo_last_visit).grid(row=1, column=9, padx=8)
        ttk.Button(form, text="Finish Leg", command=self.finish_leg_manual).grid(row=1, column=10, padx=8)

        quick = ttk.Frame(live)
        quick.pack(fill="x", pady=(8, 8))
        for value in [0, 26, 41, 45, 60, 81, 85, 95, 100, 120, 125, 140, 180]:
            ttk.Button(
                quick,
                text=str(value),
                command=lambda v=value: self.visit_score_var.set(str(v))
            ).pack(side="left", padx=2, pady=2)

        self.live_table = ttk.Treeview(
            live,
            columns=("visit", "player", "remaining_before", "score", "darts", "miss_start", "miss_finish", "checkout", "bust"),
            show="headings",
            height=18,
        )
        headings = {
            "visit": "Visit",
            "player": "Player",
            "remaining_before": "Remaining Before",
            "score": "Score",
            "darts": "Darts",
            "miss_start": "Miss Start",
            "miss_finish": "Miss Finish",
            "checkout": "Checkout",
            "bust": "Bust",
        }
        widths = {
            "visit": 60,
            "player": 170,
            "remaining_before": 130,
            "score": 80,
            "darts": 70,
            "miss_start": 80,
            "miss_finish": 80,
            "checkout": 80,
            "bust": 60,
        }
        for col in headings:
            self.live_table.heading(col, text=headings[col])
            self.live_table.column(col, width=widths[col], anchor="center")
        self.live_table.pack(fill="both", expand=True, pady=(8, 0))

    def _build_edit_tab(self):
        outer = ttk.Frame(self.edit_tab, padding=12)
        outer.pack(fill="both", expand=True)

        top = ttk.LabelFrame(outer, text="Find Saved Leg", padding=12)
        top.pack(fill="x")

        ttk.Label(top, text="Match").grid(row=0, column=0, sticky="w")
        self.edit_match_combo = ttk.Combobox(top, state="readonly", textvariable=self.edit_match_var, width=45)
        self.edit_match_combo.grid(row=1, column=0, sticky="w", padx=(0, 12))
        self.edit_match_combo.bind("<<ComboboxSelected>>", lambda event: self._on_edit_match_changed())

        ttk.Label(top, text="Section").grid(row=0, column=1, sticky="w")
        self.edit_section_combo = ttk.Combobox(top, state="readonly", textvariable=self.edit_section_var, width=28)
        self.edit_section_combo.grid(row=1, column=1, sticky="w", padx=(0, 12))
        self.edit_section_combo.bind("<<ComboboxSelected>>", lambda event: self._on_edit_section_changed())

        ttk.Label(top, text="Leg").grid(row=0, column=2, sticky="w")
        self.edit_leg_combo = ttk.Combobox(top, state="readonly", textvariable=self.edit_leg_var, width=24)
        self.edit_leg_combo.grid(row=1, column=2, sticky="w", padx=(0, 12))
        self.edit_leg_combo.bind("<<ComboboxSelected>>", lambda event: self._load_edit_leg_visits())

        ttk.Button(top, text="Refresh", command=self.refresh_edit_tab).grid(row=1, column=3, padx=4)
        ttk.Button(top, text="Delete Whole Leg", command=self.delete_selected_leg).grid(row=1, column=4, padx=4)

        middle = ttk.Frame(outer)
        middle.pack(fill="both", expand=True, pady=(12, 0))

        visits_frame = ttk.LabelFrame(middle, text="Saved Throws", padding=12)
        visits_frame.pack(fill="both", expand=True, side="left")

        self.edit_visits_tree = ttk.Treeview(
            visits_frame,
            columns=("id", "visit", "player", "score", "darts", "miss_start", "miss_finish", "start_hit", "finish_hit", "checkout", "bust"),
            show="headings",
            height=18,
        )
        headings = {
            "id": "ID",
            "visit": "Visit",
            "player": "Player",
            "score": "Score",
            "darts": "Darts",
            "miss_start": "Miss Start",
            "miss_finish": "Miss Finish",
            "start_hit": "Start Hit",
            "finish_hit": "Finish Hit",
            "checkout": "Checkout",
            "bust": "Bust",
        }
        widths = {
            "id": 50,
            "visit": 55,
            "player": 140,
            "score": 70,
            "darts": 60,
            "miss_start": 80,
            "miss_finish": 80,
            "start_hit": 75,
            "finish_hit": 80,
            "checkout": 80,
            "bust": 55,
        }
        for col in headings:
            self.edit_visits_tree.heading(col, text=headings[col])
            self.edit_visits_tree.column(col, width=widths[col], anchor="center")
        self.edit_visits_tree.pack(fill="both", expand=True)
        self.edit_visits_tree.bind("<<TreeviewSelect>>", lambda event: self.load_selected_visit_into_form())

        edit_form = ttk.LabelFrame(middle, text="Edit Selected Throw", padding=12)
        edit_form.pack(fill="y", side="left", padx=(12, 0))

        ttk.Label(edit_form, text="Player").grid(row=0, column=0, sticky="w")
        self.edit_player_combo = ttk.Combobox(edit_form, state="readonly", textvariable=self.edit_player_var, width=20)
        self.edit_player_combo.grid(row=1, column=0, sticky="w", pady=(0, 8))

        ttk.Label(edit_form, text="Score").grid(row=2, column=0, sticky="w")
        ttk.Entry(edit_form, textvariable=self.edit_score_var, width=12).grid(row=3, column=0, sticky="w", pady=(0, 8))

        ttk.Label(edit_form, text="Darts").grid(row=4, column=0, sticky="w")
        ttk.Entry(edit_form, textvariable=self.edit_darts_var, width=12).grid(row=5, column=0, sticky="w", pady=(0, 8))

        ttk.Label(edit_form, text="Missed start").grid(row=6, column=0, sticky="w")
        ttk.Entry(edit_form, textvariable=self.edit_start_miss_var, width=12).grid(row=7, column=0, sticky="w", pady=(0, 8))

        ttk.Label(edit_form, text="Missed finish").grid(row=8, column=0, sticky="w")
        ttk.Entry(edit_form, textvariable=self.edit_finish_miss_var, width=12).grid(row=9, column=0, sticky="w", pady=(0, 8))

        ttk.Label(edit_form, text="Checkout").grid(row=10, column=0, sticky="w")
        ttk.Entry(edit_form, textvariable=self.edit_checkout_var, width=12).grid(row=11, column=0, sticky="w", pady=(0, 8))

        ttk.Checkbutton(edit_form, text="Start double hit", variable=self.edit_start_hit_var).grid(row=12, column=0, sticky="w")
        ttk.Checkbutton(edit_form, text="Finish double hit", variable=self.edit_finish_hit_var).grid(row=13, column=0, sticky="w")
        ttk.Checkbutton(edit_form, text="Bust", variable=self.edit_bust_var).grid(row=14, column=0, sticky="w", pady=(0, 8))

        ttk.Button(edit_form, text="Save Changes", command=self.save_edited_visit).grid(row=15, column=0, sticky="ew", pady=(8, 4))
        ttk.Button(edit_form, text="Delete Selected Throw", command=self.delete_selected_visit).grid(row=16, column=0, sticky="ew", pady=4)
        ttk.Button(edit_form, text="Clear Selection", command=self.clear_edit_visit_form).grid(row=17, column=0, sticky="ew", pady=4)

    def _build_team_tab(self):
        wrap = ttk.Frame(self.team_tab, padding=16)
        wrap.pack(fill="both", expand=True)

        actions = ttk.Frame(wrap)
        actions.pack(fill="x", pady=(0, 10))
        ttk.Button(actions, text="Refresh Dashboard", command=self.refresh_team_dashboard).pack(side="left")
        ttk.Button(actions, text="Export Player Stats CSV", command=self.export_player_stats_csv).pack(side="left", padx=8)

        self.team_dashboard_text = tk.Text(wrap, height=18, width=120, wrap="word")
        self.team_dashboard_text.pack(fill="both", expand=True)

    def _build_player_rankings_tab(self):
        wrap = ttk.Frame(self.players_stats_tab, padding=16)
        wrap.pack(fill="both", expand=True)

        columns = ("name", "visits", "legs", "avg", "miss_start", "miss_finish", "start_pct", "finish_pct", "tons", "tons_140", "maxes", "high_visit", "high_checkout")
        self.player_rank_tree = ttk.Treeview(wrap, columns=columns, show="headings", height=25)

        headings = {
            "name": "Player",
            "visits": "Visits",
            "legs": "Legs",
            "avg": "Avg",
            "miss_start": "Miss Start",
            "miss_finish": "Miss Finish",
            "start_pct": "Start %",
            "finish_pct": "Finish %",
            "tons": "100+",
            "tons_140": "140+",
            "maxes": "180s",
            "high_visit": "Best Visit",
            "high_checkout": "Best Checkout",
        }
        widths = {
            "name": 170,
            "visits": 70,
            "legs": 60,
            "avg": 70,
            "miss_start": 85,
            "miss_finish": 85,
            "start_pct": 75,
            "finish_pct": 75,
            "tons": 55,
            "tons_140": 55,
            "maxes": 55,
            "high_visit": 90,
            "high_checkout": 100,
        }
        for col in columns:
            self.player_rank_tree.heading(col, text=headings[col])
            self.player_rank_tree.column(col, width=widths[col], anchor="center")
        self.player_rank_tree.pack(fill="both", expand=True)

    def _build_pairs_tab(self):
        wrap = ttk.Frame(self.pairs_tab, padding=16)
        wrap.pack(fill="both", expand=True)

        columns = ("pair", "legs", "wins", "win_pct", "avg", "start_pct", "finish_pct", "high_visit", "high_checkout")
        self.pair_tree = ttk.Treeview(wrap, columns=columns, show="headings", height=25)

        headings = {
            "pair": "Pair",
            "legs": "Legs",
            "wins": "Wins",
            "win_pct": "Win %",
            "avg": "Avg",
            "start_pct": "Start %",
            "finish_pct": "Finish %",
            "high_visit": "Best Visit",
            "high_checkout": "Best Checkout",
        }
        widths = {
            "pair": 230,
            "legs": 60,
            "wins": 60,
            "win_pct": 70,
            "avg": 70,
            "start_pct": 75,
            "finish_pct": 75,
            "high_visit": 90,
            "high_checkout": 100,
        }
        for col in columns:
            self.pair_tree.heading(col, text=headings[col])
            self.pair_tree.column(col, width=widths[col], anchor="center")
        self.pair_tree.pack(fill="both", expand=True)

    def _build_history_tab(self):
        wrap = ttk.Frame(self.history_tab, padding=16)
        wrap.pack(fill="both", expand=True)

        columns = ("date", "opp", "section", "leg", "side", "player", "visit", "score", "darts", "miss_start", "miss_finish", "checkout", "bust")
        self.history_tree = ttk.Treeview(wrap, columns=columns, show="headings", height=26)

        headings = {
            "date": "Date",
            "opp": "Opponent",
            "section": "Section",
            "leg": "Leg",
            "side": "Side",
            "player": "Player",
            "visit": "Visit",
            "score": "Score",
            "darts": "Darts",
            "miss_start": "Miss Start",
            "miss_finish": "Miss Finish",
            "checkout": "Checkout",
            "bust": "Bust",
        }
        widths = {
            "date": 95,
            "opp": 150,
            "section": 110,
            "leg": 55,
            "side": 110,
            "player": 140,
            "visit": 55,
            "score": 70,
            "darts": 60,
            "miss_start": 80,
            "miss_finish": 80,
            "checkout": 75,
            "bust": 50,
        }
        for col in columns:
            self.history_tree.heading(col, text=headings[col])
            self.history_tree.column(col, width=widths[col], anchor="center")
        self.history_tree.pack(fill="both", expand=True)

    def refresh_all(self):
        self.refresh_players()
        self.refresh_matches()
        self.refresh_team_dashboard()
        self.refresh_player_rankings()
        self.refresh_pair_rankings()
        self.refresh_recent_entries()
        self.rebuild_lineup_selectors()
        self._refresh_first_thrower_options()
        self.update_section_status()
        self._update_live_labels()
        if hasattr(self, "edit_match_combo"):
            self.refresh_edit_tab()

    def refresh_players(self):
        self.players_listbox.delete(0, tk.END)
        for player in self.db.get_players():
            self.players_listbox.insert(tk.END, player["name"])

    def refresh_matches(self):
        matches = self.db.get_matches()
        values = [f"{row['id']} | {row['match_date']} | {row['opponent']} | {row['venue']}" for row in matches]
        if hasattr(self, "match_select"):
            self.match_select["values"] = values
            if values and not self.match_select.get():
                self.match_select.current(0)
                self._set_match_id_from_combo()
            elif not values:
                self.current_match_id = None
                self.match_select.set("")

    def refresh_team_dashboard(self):
        data = self.db.team_summary()
        self.team_dashboard_text.delete("1.0", tk.END)
        if not data or (data["total_darts"] or 0) == 0:
            self.team_dashboard_text.insert("1.0", "No data entered yet.")
            return

        players = self.db.player_summary()
        pairs = self.db.pair_summary()
        top_scorer = players[0]["name"] if players else "-"
        top_pair = pairs[0]["pair_name"] if pairs else "-"

        lines = [
            "TEAM DASHBOARD",
            "=" * 50,
            f"Matches played: {data['matches_played']}",
            f"Legs played: {data['legs_played']}",
            f"Total scored points logged: {data['total_points']}",
            f"Total darts logged: {data['total_darts']}",
            f"Team average: {data['team_average']}",
            f"Missed doubles to start: {data['missed_start_doubles']}",
            f"Missed doubles to finish: {data['missed_finish_doubles']}",
            f"Start double hit %: {data['start_pct']}",
            f"Finish double hit %: {data['finish_pct']}",
            f"Highest score visit: {data['highest_score_visit'] or 0}",
            f"Highest checkout: {data['highest_checkout'] or 0}",
            "",
            f"Top scorer by running average: {top_scorer}",
            f"Top pair so far: {top_pair}",
        ]
        self.team_dashboard_text.insert("1.0", "\n".join(lines))

    def refresh_player_rankings(self):
        for row_id in self.player_rank_tree.get_children():
            self.player_rank_tree.delete(row_id)
        for row in self.db.player_summary():
            self.player_rank_tree.insert(
                "",
                tk.END,
                values=(
                    row["name"],
                    row["visits"],
                    row["legs_played"],
                    row["scoring_average"],
                    row["missed_start_doubles"],
                    row["missed_finish_doubles"],
                    row["start_pct"],
                    row["finish_pct"],
                    row["tons"],
                    row["tons_140"],
                    row["maxes"],
                    row["highest_score_visit"] or 0,
                    row["highest_checkout"] or 0,
                ),
            )

    def refresh_pair_rankings(self):
        for row_id in self.pair_tree.get_children():
            self.pair_tree.delete(row_id)
        for row in self.db.pair_summary():
            self.pair_tree.insert(
                "",
                tk.END,
                values=(
                    row["pair_name"],
                    row["legs"],
                    row["wins"],
                    row["win_pct"],
                    row["avg"],
                    row["start_pct"],
                    row["finish_pct"],
                    row["high_visit"],
                    row["high_checkout"],
                ),
            )

    def refresh_recent_entries(self):
        for row_id in self.history_tree.get_children():
            self.history_tree.delete(row_id)
        for row in self.db.get_recent_visits():
            self.history_tree.insert(
                "",
                tk.END,
                values=(
                    row["match_date"],
                    row["opponent"],
                    row["section_name"],
                    row["leg_number"],
                    row["side_label"],
                    row["player_name"],
                    row["visit_number"],
                    row["score"],
                    row["darts_thrown"],
                    row["start_miss_doubles"],
                    row["finish_miss_doubles"],
                    row["checkout_value"],
                    row["is_bust"],
                ),
            )

    def add_player(self):
        name = self.player_name_var.get().strip()
        if not name:
            messagebox.showerror(APP_TITLE, "Enter a player name.")
            return
        try:
            self.db.add_player(name)
        except sqlite3.IntegrityError:
            messagebox.showerror(APP_TITLE, "That player already exists.")
            return
        self.player_name_var.set("")
        self.refresh_all()

    def create_match(self):
        if self.live_leg_started:
            messagebox.showerror(APP_TITLE, "Finish the current leg before creating another match.")
            return
        match_date = self.match_date_var.get().strip()
        opponent = self.opponent_var.get().strip()
        venue = self.venue_var.get().strip()
        notes = self.notes_var.get().strip()
        if not match_date or not opponent:
            messagebox.showerror(APP_TITLE, "Enter at least a date and opponent.")
            return
        match_id = self.db.add_match(match_date, opponent, venue, notes)
        self.refresh_all()
        for idx, value in enumerate(self.match_select["values"]):
            if value.startswith(f"{match_id} |"):
                self.match_select.current(idx)
                self._set_match_id_from_combo()
                break
        messagebox.showinfo(APP_TITLE, "Match created.")

    def _set_match_id_from_combo(self):
        value = self.match_select.get().strip()
        self.current_match_id = int(value.split("|", 1)[0].strip()) if value else None
        self.update_section_status()

    def on_section_changed(self):
        if self.live_leg_started:
            messagebox.showerror(APP_TITLE, "Finish the current leg before changing section.")
            self.section_combo.current(self.selected_section_index)
            return
        self.selected_section_index = max(self.section_combo.current(), 0)
        self.selected_section = MATCH_SECTIONS[self.selected_section_index]
        self.rebuild_lineup_selectors()
        self.update_section_status()

    def rebuild_lineup_selectors(self):
        for widget in self.lineup_frame.winfo_children():
            widget.destroy()
        self.lineup_vars = []

        players = self.db.get_players()
        names = [player["name"] for player in players]
        section_name, _, players_in_side, _ = self.selected_section
        self.side_label_var.set(f"{TEAM_LABELS[section_name]} A")

        for i in range(players_in_side):
            variable = tk.StringVar()
            variable.trace_add("write", self._refresh_first_thrower_options)
            self.lineup_vars.append(variable)
            ttk.Label(self.lineup_frame, text=f"{TEAM_LABELS[section_name]} member {i + 1}").grid(row=0, column=i * 2, sticky="w", padx=4)
            ttk.Combobox(self.lineup_frame, state="readonly", textvariable=variable, values=names, width=18).grid(row=0, column=i * 2 + 1, sticky="w", padx=4)

        self._refresh_first_thrower_options()

    def _refresh_first_thrower_options(self, *args):
        selected_names = []
        for variable in getattr(self, "lineup_vars", []):
            name = variable.get().strip()
            if name and name not in selected_names:
                selected_names.append(name)

        if hasattr(self, "first_throw_combo"):
            self.first_throw_combo["values"] = selected_names

        current = self.first_throw_var.get().strip()
        if current not in selected_names:
            self.first_throw_var.set(selected_names[0] if selected_names else "")

    def update_section_status(self):
        section_name, _, _, legs_required = self.selected_section
        if not self.current_match_id:
            self.section_status_var.set("No match selected")
            return
        count = self.db.get_leg_count_for_section(self.current_match_id, self.selected_section_index)
        self.section_status_var.set(f"{section_name}: {count}/{legs_required} legs saved")

    def _player_id_by_name(self, name: str):
        for player in self.db.get_players():
            if player["name"] == name:
                return player["id"]
        return None

    def start_leg(self):
        if self.live_leg_started:
            messagebox.showerror(APP_TITLE, "A live leg is already in progress.")
            return
        if not self.current_match_id:
            messagebox.showerror(APP_TITLE, "Select or create a match first.")
            return

        section_name, format_points, players_in_side, legs_required = self.selected_section
        saved = self.db.get_leg_count_for_section(self.current_match_id, self.selected_section_index)
        if saved >= legs_required:
            messagebox.showerror(APP_TITLE, "All legs for this section have already been saved.")
            return

        names = [var.get().strip() for var in self.lineup_vars]
        if any(not name for name in names):
            messagebox.showerror(APP_TITLE, "Select all players for this leg.")
            return
        if len(set(names)) != len(names):
            messagebox.showerror(APP_TITLE, "The same player cannot appear twice in one leg.")
            return

        player_ids = []
        for name in names:
            player_id = self._player_id_by_name(name)
            if not player_id:
                messagebox.showerror(APP_TITLE, f"Player '{name}' was not found.")
                return
            player_ids.append(player_id)

        starter_name = self.first_throw_var.get().strip()
        if starter_name:
            if starter_name not in names:
                messagebox.showerror(APP_TITLE, "First thrower must be one of the selected players.")
                return
            starter_index = names.index(starter_name)
            names = names[starter_index:] + names[:starter_index]
            player_ids = player_ids[starter_index:] + player_ids[:starter_index]

        leg_number = saved + 1
        leg_id = self.db.create_leg(
            self.current_match_id,
            self.selected_section_index,
            section_name,
            format_points,
            players_in_side,
            leg_number,
            self.side_label_var.get().strip() or TEAM_LABELS[section_name],
            int(self.won_leg_var.get()),
            player_ids,
        )

        self.live_leg_id = leg_id
        self.live_leg_started = True
        self.live_players = names
        self.live_player_ids = player_ids
        self.live_remaining = format_points
        self.live_leg_format = format_points
        self.current_turn_index = 0
        self.current_visit_number = 1
        self.live_status_var.set(f"Live leg started: {section_name} leg {leg_number}")
        self.live_table.delete(*self.live_table.get_children())
        self._reset_visit_form()
        self._update_live_labels()

    def _reset_visit_form(self):
        self.visit_score_var.set("0")
        self.visit_darts_var.set("3")
        self.visit_start_miss_var.set("0")
        self.visit_finish_miss_var.set("0")
        self.visit_checkout_var.set("0")
        self.visit_start_hit_var.set(0)
        self.visit_finish_hit_var.set(0)
        self.visit_bust_var.set(0)

    def _update_live_labels(self):
        if not self.live_leg_started or not self.live_player_ids:
            self.current_player_var.set("-")
            self.current_remaining_var.set("-")
            self.visit_no_var.set("Visit 1")
            return
        self.current_player_var.set(self.live_players[self.current_turn_index])
        self.current_remaining_var.set(str(self.live_remaining))
        self.visit_no_var.set(f"Visit {self.current_visit_number}")

    def save_visit(self):
        if not self.live_leg_started or not self.live_leg_id:
            messagebox.showerror(APP_TITLE, "Start a leg first.")
            return

        try:
            score = int(self.visit_score_var.get())
            darts = int(self.visit_darts_var.get())
            start_miss = int(self.visit_start_miss_var.get())
            finish_miss = int(self.visit_finish_miss_var.get())
            checkout = int(self.visit_checkout_var.get())
            start_hit = int(self.visit_start_hit_var.get())
            finish_hit = int(self.visit_finish_hit_var.get())
            bust = int(self.visit_bust_var.get())
        except ValueError:
            messagebox.showerror(APP_TITLE, "All throw values must be whole numbers.")
            return

        if darts < 0 or darts > 3:
            messagebox.showerror(APP_TITLE, "Darts thrown must be between 0 and 3.")
            return
        if score < 0:
            messagebox.showerror(APP_TITLE, "Score cannot be negative.")
            return
        if checkout < 0:
            messagebox.showerror(APP_TITLE, "Checkout cannot be negative.")
            return

        player_id = self.live_player_ids[self.current_turn_index]
        player_name = self.live_players[self.current_turn_index]
        remaining_before = self.live_remaining

        actual_score = 0 if bust else score
        if actual_score > remaining_before and not bust:
            messagebox.showerror(APP_TITLE, "Score cannot exceed the remaining total unless marked as bust.")
            return

        remaining_after = remaining_before if bust else remaining_before - actual_score

        if finish_hit and not bust and remaining_after == 0 and checkout == 0:
            checkout = actual_score

        self.db.add_visit(
            self.live_leg_id,
            player_id,
            self.current_visit_number,
            actual_score,
            darts,
            start_miss,
            finish_miss,
            start_hit,
            finish_hit,
            checkout,
            bust,
        )

        self.live_table.insert(
            "",
            tk.END,
            values=(
                self.current_visit_number,
                player_name,
                remaining_before,
                actual_score,
                darts,
                start_miss,
                finish_miss,
                checkout,
                bust,
            ),
        )

        self.live_remaining = remaining_after
        finished = bool(finish_hit or checkout > 0 or remaining_after == 0)

        if finish_hit and remaining_after != 0:
            messagebox.showerror(APP_TITLE, "Finish double hit is ticked, but the remaining score is not zero.")
            self.db.delete_last_visit(self.live_leg_id)
            self.live_table.delete(*self.live_table.get_children())
            running_remaining = self.live_leg_format
            for visit in self.db.get_leg_visits(self.live_leg_id):
                remaining_before_row = running_remaining
                row_score = int(visit["score"])
                if not int(visit["is_bust"]):
                    running_remaining -= row_score
                self.live_table.insert(
                    "",
                    tk.END,
                    values=(
                        visit["visit_number"],
                        visit["player_name"],
                        remaining_before_row,
                        visit["score"],
                        visit["darts_thrown"],
                        visit["start_miss_doubles"],
                        visit["finish_miss_doubles"],
                        visit["checkout_value"],
                        visit["is_bust"],
                    ),
                )
            self.live_remaining = remaining_before
            self._update_live_labels()
            return

        if finish_hit and not bust and remaining_after == 0:
            leg = self.db.get_leg_by_id(self.live_leg_id)
            if leg and not int(leg["won_leg"]):
                self.db.update_leg_meta(
                    self.live_leg_id,
                    leg["side_label"] or "",
                    1,
                )

        self.current_visit_number += 1
        self.current_turn_index = (self.current_turn_index + 1) % len(self.live_player_ids)
        self._reset_visit_form()
        self._update_live_labels()

        if finished:
            self.finish_leg(auto=True)

    def undo_last_visit(self):
        if not self.live_leg_started or not self.live_leg_id:
            messagebox.showerror(APP_TITLE, "No live leg is active.")
            return

        visits = self.db.get_leg_visits(self.live_leg_id)
        if not visits:
            messagebox.showinfo(APP_TITLE, "No throws have been entered yet.")
            return

        last_visit = visits[-1]
        player_name = last_visit["player_name"]

        self.db.delete_last_visit(self.live_leg_id)

        self.live_remaining += int(last_visit["score"])
        self.current_visit_number = max(1, self.current_visit_number - 1)
        self.current_turn_index = self.live_players.index(player_name)

        self.live_table.delete(*self.live_table.get_children())
        running_remaining = self.live_leg_format
        for visit in self.db.get_leg_visits(self.live_leg_id):
            remaining_before = running_remaining
            actual_score = int(visit["score"])
            if not int(visit["is_bust"]):
                running_remaining -= actual_score
            self.live_table.insert(
                "",
                tk.END,
                values=(
                    visit["visit_number"],
                    visit["player_name"],
                    remaining_before,
                    visit["score"],
                    visit["darts_thrown"],
                    visit["start_miss_doubles"],
                    visit["finish_miss_doubles"],
                    visit["checkout_value"],
                    visit["is_bust"],
                ),
            )
        self._update_live_labels()

    def finish_leg(self, auto: bool = False):
        self.live_leg_started = False
        self.live_leg_id = None
        self.live_players = []
        self.live_player_ids = []
        self.live_remaining = 0
        self.live_leg_format = 0
        self.current_turn_index = 0
        self.current_visit_number = 1
        self.live_status_var.set("No active leg")
        self._reset_visit_form()
        self._update_live_labels()
        self.refresh_all()
        if not auto:
            messagebox.showinfo(APP_TITLE, "Leg finished.")

    def finish_leg_manual(self):
        if not self.live_leg_started or not self.live_leg_id:
            messagebox.showerror(APP_TITLE, "No live leg is active.")
            return
        if not messagebox.askyesno(APP_TITLE, "Finish this leg now?"):
            return
        self.finish_leg(auto=False)

    def undo_last_leg(self):
        if self.live_leg_started:
            messagebox.showerror(APP_TITLE, "Finish the current live leg first.")
            return
        if not self.current_match_id:
            messagebox.showerror(APP_TITLE, "Select a match first.")
            return
        ok = self.db.delete_last_leg(self.current_match_id, self.selected_section_index)
        if not ok:
            messagebox.showinfo(APP_TITLE, "No saved leg found to remove.")
            return
        self.refresh_all()
        messagebox.showinfo(APP_TITLE, "Last saved leg removed.")

    def refresh_edit_tab(self):
        matches = self.db.get_matches()
        match_values = [f"{row['id']} | {row['match_date']} | {row['opponent']}" for row in matches]
        self.edit_match_combo["values"] = match_values

        if match_values:
            current = self.edit_match_var.get().strip()
            if current not in match_values:
                self.edit_match_var.set(match_values[0])
        else:
            self.edit_match_var.set("")
            self.edit_section_var.set("")
            self.edit_leg_var.set("")
            self.edit_section_combo["values"] = []
            self.edit_leg_combo["values"] = []
            self._clear_edit_visits_tree()
            self.clear_edit_visit_form()
            return

        section_values = [f"{i + 1}. {name}" for i, (name, _, _, _) in enumerate(MATCH_SECTIONS)]
        self.edit_section_combo["values"] = section_values
        if self.edit_section_var.get().strip() not in section_values:
            self.edit_section_var.set(section_values[0])

        self._on_edit_section_changed()

        player_names = [p["name"] for p in self.db.get_players()]
        self.edit_player_combo["values"] = player_names

    def _get_edit_match_id(self):
        value = self.edit_match_var.get().strip()
        if not value:
            return None
        return int(value.split("|", 1)[0].strip())

    def _get_edit_section_index(self):
        value = self.edit_section_var.get().strip()
        if not value:
            return None
        return int(value.split(".", 1)[0].strip()) - 1

    def _get_edit_leg_id(self):
        value = self.edit_leg_var.get().strip()
        if not value:
            return None
        return int(value.split("|", 1)[0].strip())

    def _on_edit_match_changed(self):
        self._on_edit_section_changed()

    def _on_edit_section_changed(self):
        match_id = self._get_edit_match_id()
        section_index = self._get_edit_section_index()
        if match_id is None or section_index is None:
            self.edit_leg_combo["values"] = []
            self.edit_leg_var.set("")
            self._clear_edit_visits_tree()
            self.clear_edit_visit_form()
            return

        legs = self.db.get_legs_for_match_section(match_id, section_index)
        leg_values = [
            f"{row['id']} | Leg {row['leg_number']} | {row['side_label'] or ''}"
            for row in legs
        ]
        self.edit_leg_combo["values"] = leg_values
        current = self.edit_leg_var.get().strip()
        if current not in leg_values:
            self.edit_leg_var.set(leg_values[0] if leg_values else "")
        self._load_edit_leg_visits()

    def _load_edit_leg_visits(self):
        self._clear_edit_visits_tree()
        self.clear_edit_visit_form()
        leg_id = self._get_edit_leg_id()
        self.edit_selected_leg_id = leg_id
        if leg_id is None:
            return

        visits = self.db.get_leg_visits(leg_id)
        for row in visits:
            self.edit_visits_tree.insert(
                "",
                tk.END,
                values=(
                    row["id"],
                    row["visit_number"],
                    row["player_name"],
                    row["score"],
                    row["darts_thrown"],
                    row["start_miss_doubles"],
                    row["finish_miss_doubles"],
                    row["start_double_hit"],
                    row["finish_double_hit"],
                    row["checkout_value"],
                    row["is_bust"],
                ),
            )

    def _clear_edit_visits_tree(self):
        for item in self.edit_visits_tree.get_children():
            self.edit_visits_tree.delete(item)

    def clear_edit_visit_form(self):
        self.edit_selected_visit_id = None
        self.edit_player_var.set("")
        self.edit_score_var.set("0")
        self.edit_darts_var.set("3")
        self.edit_start_miss_var.set("0")
        self.edit_finish_miss_var.set("0")
        self.edit_checkout_var.set("0")
        self.edit_start_hit_var.set(0)
        self.edit_finish_hit_var.set(0)
        self.edit_bust_var.set(0)

    def load_selected_visit_into_form(self):
        selected = self.edit_visits_tree.selection()
        if not selected:
            return
        values = self.edit_visits_tree.item(selected[0], "values")
        if not values:
            return

        self.edit_selected_visit_id = int(values[0])
        self.edit_player_var.set(values[2])
        self.edit_score_var.set(str(values[3]))
        self.edit_darts_var.set(str(values[4]))
        self.edit_start_miss_var.set(str(values[5]))
        self.edit_finish_miss_var.set(str(values[6]))
        self.edit_start_hit_var.set(int(values[7]))
        self.edit_finish_hit_var.set(int(values[8]))
        self.edit_checkout_var.set(str(values[9]))
        self.edit_bust_var.set(int(values[10]))

    def save_edited_visit(self):
        if self.edit_selected_visit_id is None:
            messagebox.showerror(APP_TITLE, "Select a saved throw to edit.")
            return

        player_name = self.edit_player_var.get().strip()
        player_id = self._player_id_by_name(player_name)
        if not player_id:
            messagebox.showerror(APP_TITLE, "Choose a valid player.")
            return

        try:
            score = int(self.edit_score_var.get())
            darts = int(self.edit_darts_var.get())
            start_miss = int(self.edit_start_miss_var.get())
            finish_miss = int(self.edit_finish_miss_var.get())
            checkout = int(self.edit_checkout_var.get())
            start_hit = int(self.edit_start_hit_var.get())
            finish_hit = int(self.edit_finish_hit_var.get())
            bust = int(self.edit_bust_var.get())
        except ValueError:
            messagebox.showerror(APP_TITLE, "All edit values must be whole numbers.")
            return

        if darts < 0 or darts > 3:
            messagebox.showerror(APP_TITLE, "Darts must be between 0 and 3.")
            return
        if score < 0 or checkout < 0:
            messagebox.showerror(APP_TITLE, "Score and checkout cannot be negative.")
            return

        leg_id = self._get_edit_leg_id()
        if leg_id is None:
            messagebox.showerror(APP_TITLE, "Select a leg first.")
            return

        leg = self.db.get_leg_by_id(leg_id)
        if leg is None:
            messagebox.showerror(APP_TITLE, "Could not load the selected leg.")
            return

        visits = self.db.get_leg_visits(leg_id)
        remaining_before = int(leg["format_points"])
        for row in visits:
            if int(row["id"]) == self.edit_selected_visit_id:
                break
            if not int(row["is_bust"]):
                remaining_before -= int(row["score"])

        if not bust and score > remaining_before:
            messagebox.showerror(APP_TITLE, "Score cannot exceed the remaining total unless marked as bust.")
            return

        remaining_after = remaining_before if bust else remaining_before - score
        if finish_hit and remaining_after != 0:
            messagebox.showerror(APP_TITLE, "Finish double hit is ticked, but the remaining score is not zero.")
            return
        if finish_hit and not bust and remaining_after == 0 and checkout == 0:
            checkout = score

        self.db.update_visit(
            self.edit_selected_visit_id,
            player_id,
            score,
            darts,
            start_miss,
            finish_miss,
            start_hit,
            finish_hit,
            checkout,
            bust,
        )
        if finish_hit and not bust and remaining_after == 0:
            self.db.update_leg_meta(
                leg_id,
                leg["side_label"] or "",
                1,
            )

        self.refresh_all()
        self.edit_selected_leg_id = leg_id
        self._load_edit_leg_visits()
        messagebox.showinfo(APP_TITLE, "Throw updated.")

    def delete_selected_visit(self):
        if self.edit_selected_visit_id is None:
            messagebox.showerror(APP_TITLE, "Select a saved throw to delete.")
            return
        leg_id = self._get_edit_leg_id()
        if leg_id is None:
            messagebox.showerror(APP_TITLE, "Select a leg first.")
            return
        if not messagebox.askyesno(APP_TITLE, "Delete this throw?"):
            return

        self.db.delete_visit_by_id(self.edit_selected_visit_id)
        self.db.renumber_visits(leg_id)
        self.refresh_all()
        self.edit_selected_leg_id = leg_id
        self._load_edit_leg_visits()
        messagebox.showinfo(APP_TITLE, "Throw deleted.")

    def delete_selected_leg(self):
        leg_id = self._get_edit_leg_id()
        if leg_id is None:
            messagebox.showerror(APP_TITLE, "Select a saved leg first.")
            return
        if not messagebox.askyesno(APP_TITLE, "Delete this whole leg and all its throws?"):
            return
        self.db.delete_leg(leg_id)
        self.refresh_all()
        self._on_edit_section_changed()
        messagebox.showinfo(APP_TITLE, "Leg deleted.")

    def export_player_stats_csv(self):
        output_path = filedialog.asksaveasfilename(
            title="Export Player Stats CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="darts_player_stats.csv",
        )
        if not output_path:
            return
        self.db.export_player_summary_csv(output_path)
        messagebox.showinfo(APP_TITLE, f"Exported player stats to:\n{output_path}")


if __name__ == "__main__":
    app = DartsStatsApp()
    app.mainloop()