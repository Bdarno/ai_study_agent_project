import sqlite3
import json
from datetime import datetime
from typing import Any


class MemoryStore:
    """
    SQLite 长期记忆层。
    用 user_id 区分不同学生，保存画像、计划、错题、测验结果和对话摘要。
    """

    def __init__(self, db_path: str = "study_agent.db"):
        self.db_path = db_path
        self.init_db()

    def connect(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        with self.connect() as conn:
            cur = conn.cursor()

            cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                user_id TEXT PRIMARY KEY,
                goal TEXT,
                level TEXT,
                daily_minutes INTEGER,
                deadline TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS study_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                plan_text TEXT,
                created_at TEXT
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS progress_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                topic TEXT,
                status TEXT,
                note TEXT,
                created_at TEXT
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS mistakes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                topic TEXT,
                question TEXT,
                user_answer TEXT,
                correct_answer TEXT,
                analysis TEXT,
                created_at TEXT
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS quiz_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                topic TEXT,
                score REAL,
                feedback TEXT,
                created_at TEXT
            )
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS memory_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                summary_json TEXT,
                created_at TEXT
            )
            """)

            conn.commit()

    @staticmethod
    def now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    def upsert_student(
        self,
        user_id: str,
        goal: str,
        level: str,
        daily_minutes: int,
        deadline: str,
    ):
        now = self.now()
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO students(user_id, goal, level, daily_minutes, deadline, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                goal=excluded.goal,
                level=excluded.level,
                daily_minutes=excluded.daily_minutes,
                deadline=excluded.deadline,
                updated_at=excluded.updated_at
            """, (user_id, goal, level, daily_minutes, deadline, now, now))
            conn.commit()

    def get_student(self, user_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT * FROM students WHERE user_id = ?", (user_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    def save_plan(self, user_id: str, plan_text: str):
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO study_plans(user_id, plan_text, created_at) VALUES (?, ?, ?)",
                (user_id, plan_text, self.now()),
            )
            conn.commit()

    def latest_plan(self, user_id: str) -> str:
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute("""
            SELECT plan_text FROM study_plans
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 1
            """, (user_id,))
            row = cur.fetchone()
            return row[0] if row else ""

    def add_progress(self, user_id: str, topic: str, status: str, note: str):
        with self.connect() as conn:
            conn.execute("""
            INSERT INTO progress_logs(user_id, topic, status, note, created_at)
            VALUES (?, ?, ?, ?, ?)
            """, (user_id, topic, status, note, self.now()))
            conn.commit()

    def add_mistake(
        self,
        user_id: str,
        topic: str,
        question: str,
        user_answer: str,
        correct_answer: str,
        analysis: str,
    ):
        with self.connect() as conn:
            conn.execute("""
            INSERT INTO mistakes(user_id, topic, question, user_answer, correct_answer, analysis, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, topic, question, user_answer, correct_answer, analysis, self.now()))
            conn.commit()

    def add_quiz_result(self, user_id: str, topic: str, score: float, feedback: str):
        with self.connect() as conn:
            conn.execute("""
            INSERT INTO quiz_results(user_id, topic, score, feedback, created_at)
            VALUES (?, ?, ?, ?, ?)
            """, (user_id, topic, score, feedback, self.now()))
            conn.commit()

    def save_memory_summary(self, user_id: str, summary: dict[str, Any] | str):
        if not isinstance(summary, str):
            summary = json.dumps(summary, ensure_ascii=False)
        with self.connect() as conn:
            conn.execute("""
            INSERT INTO memory_summaries(user_id, summary_json, created_at)
            VALUES (?, ?, ?)
            """, (user_id, summary, self.now()))
            conn.commit()

    def get_context(self, user_id: str, limit: int = 8) -> str:
        """
        给 Agent 注入的记忆上下文。
        注意：这里故意做成纯文本，方便直接拼进模型输入。
        """
        student = self.get_student(user_id)
        latest_plan = self.latest_plan(user_id)

        with self.connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            cur.execute("""
            SELECT topic, status, note, created_at FROM progress_logs
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """, (user_id, limit))
            progress = [dict(r) for r in cur.fetchall()]

            cur.execute("""
            SELECT topic, question, analysis, created_at FROM mistakes
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """, (user_id, limit))
            mistakes = [dict(r) for r in cur.fetchall()]

            cur.execute("""
            SELECT topic, score, feedback, created_at FROM quiz_results
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """, (user_id, limit))
            quizzes = [dict(r) for r in cur.fetchall()]

            cur.execute("""
            SELECT summary_json, created_at FROM memory_summaries
            WHERE user_id = ?
            ORDER BY id DESC LIMIT ?
            """, (user_id, limit))
            summaries = [dict(r) for r in cur.fetchall()]

        context = {
            "student_profile": student,
            "latest_plan": latest_plan[:3000] if latest_plan else "",
            "recent_progress": progress,
            "recent_mistakes": mistakes,
            "recent_quizzes": quizzes,
            "recent_memory_summaries": summaries,
        }
        return json.dumps(context, ensure_ascii=False, indent=2)

    def dashboard(self, user_id: str) -> dict[str, Any]:
        with self.connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            cur.execute("SELECT * FROM students WHERE user_id = ?", (user_id,))
            student = dict(cur.fetchone()) if cur.fetchone() else None

        # 重新查一次，避免上面 fetchone 消耗游标的问题
        student = self.get_student(user_id)

        with self.connect() as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            cur.execute("""
            SELECT topic, status, note, created_at FROM progress_logs
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 20
            """, (user_id,))
            progress = [dict(r) for r in cur.fetchall()]

            cur.execute("""
            SELECT topic, question, analysis, created_at FROM mistakes
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 20
            """, (user_id,))
            mistakes = [dict(r) for r in cur.fetchall()]

            cur.execute("""
            SELECT topic, score, feedback, created_at FROM quiz_results
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 20
            """, (user_id,))
            quizzes = [dict(r) for r in cur.fetchall()]

        return {
            "student": student,
            "progress": progress,
            "mistakes": mistakes,
            "quizzes": quizzes,
            "latest_plan": self.latest_plan(user_id),
        }
