import json
from typing import Any
from openai import OpenAI

from config import settings
from prompts import (
    PLANNER_SYSTEM_PROMPT,
    TUTOR_SYSTEM_PROMPT,
    QUIZ_SYSTEM_PROMPT,
    MEMORY_SYSTEM_PROMPT,
)
from memory import MemoryStore


class LLMClient:
    """
    OpenAI 调用封装。
    如果没有配置 OPENAI_API_KEY，会返回 mock 文本，方便课堂演示 UI。
    """

    def __init__(self, model: str | None = None):
        self.model = model or settings.model
        self.client = OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    def generate(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str:
        if not self.client:
            return self.mock_response(system_prompt, user_prompt)

        response = self.client.responses.create(
            model=self.model,
            instructions=system_prompt,
            input=user_prompt,
            temperature=temperature,
        )
        return response.output_text

    @staticmethod
    def mock_response(system_prompt: str, user_prompt: str) -> str:
        """
        没有 API Key 时的演示返回。
        真正运行时请配置 OPENAI_API_KEY。
        """
        if "Planner Agent" in system_prompt:
            return """# 学习路径示例

## 阶段 1：基础诊断
- 明确目标和考试范围
- 列出已掌握和未掌握知识点
- 每天完成 30 分钟基础复习

## 阶段 2：知识点拆解
- 把目标拆成模块
- 每个模块建立概念卡片、例题和错题记录

## 阶段 3：专项训练
- 每天 3 道基础题 + 1 道综合题
- 每周一次小测

## 阶段 4：复盘提升
- 统计错题类型
- 针对薄弱点重新生成练习

今天建议：先完成目标领域的知识点清单，并做一次基础测评。
"""
        if "Tutor Agent" in system_prompt:
            return """## 题目讲解示例

1. 先识别知识点：这题主要考察概念理解和步骤拆解。
2. 把题目条件列出来。
3. 找到核心公式或核心思路。
4. 按步骤推导，不要直接跳答案。
5. 易错点：忽略边界条件、混淆概念、计算过程不完整。

同类题模板：
- 读题
- 找条件
- 选方法
- 分步求解
- 检查结果

变式题：请你把原题中的一个条件改变，再尝试重新求解。
"""
        if "Quiz Agent" in system_prompt:
            return """# 小测示例

## 题目 1
请用自己的话解释当前主题的核心概念。

## 题目 2
给出一个该知识点的实际应用例子。

## 题目 3
设计一道同类型题，并写出解题思路。

提交答案后，我会根据正确性、完整性和表达清晰度评分。
"""
        if "Memory Agent" in system_prompt:
            return json.dumps({
                "summary": "本次学习完成了一次演示交互。",
                "mastered_points": ["理解了多 Agent 学习系统的基本流程"],
                "weak_points": ["还需要接入真实模型和真实学习数据"],
                "mistakes": [],
                "next_actions": ["配置 OPENAI_API_KEY 后进行真实测试"]
            }, ensure_ascii=False, indent=2)
        return "这是一个演示响应。请配置 OPENAI_API_KEY 获取真实模型输出。"


class BaseAgent:
    def __init__(self, memory: MemoryStore, llm: LLMClient):
        self.memory = memory
        self.llm = llm


class PlannerAgent(BaseAgent):
    def create_plan(
        self,
        user_id: str,
        goal: str,
        level: str,
        daily_minutes: int,
        deadline: str,
        extra_requirements: str = "",
    ) -> str:
        self.memory.upsert_student(user_id, goal, level, daily_minutes, deadline)
        context = self.memory.get_context(user_id)

        user_prompt = f"""
请为学生生成学习路径。

学生 ID：{user_id}
学习目标：{goal}
当前基础：{level}
每天学习时间：{daily_minutes} 分钟
截止日期：{deadline}
额外要求：{extra_requirements}

历史记忆：
{context}
"""
        plan = self.llm.generate(PLANNER_SYSTEM_PROMPT, user_prompt, temperature=0.3)
        self.memory.save_plan(user_id, plan)
        return plan


class TutorAgent(BaseAgent):
    def explain_question(
        self,
        user_id: str,
        question: str,
        student_attempt: str = "",
        topic: str = "",
    ) -> str:
        context = self.memory.get_context(user_id)
        user_prompt = f"""
请逐步讲解这道题。

主题：{topic}
题目：
{question}

学生已有尝试：
{student_attempt}

学生长期记忆：
{context}
"""
        answer = self.llm.generate(TUTOR_SYSTEM_PROMPT, user_prompt, temperature=0.35)

        if topic or question:
            self.memory.add_progress(
                user_id=user_id,
                topic=topic or "题目辅导",
                status="tutored",
                note=f"完成题目讲解：{question[:100]}",
            )
        return answer


class QuizAgent(BaseAgent):
    def generate_quiz(
        self,
        user_id: str,
        topic: str,
        difficulty: str,
        num_questions: int,
    ) -> str:
        context = self.memory.get_context(user_id)
        user_prompt = f"""
请生成一次小测。

主题：{topic}
难度：{difficulty}
题目数量：{num_questions}

学生长期记忆：
{context}
"""
        quiz = self.llm.generate(QUIZ_SYSTEM_PROMPT, user_prompt, temperature=0.5)
        self.memory.add_progress(
            user_id=user_id,
            topic=topic,
            status="quiz_generated",
            note=f"生成 {num_questions} 道 {difficulty} 难度题目",
        )
        return quiz

    def grade_quiz(
        self,
        user_id: str,
        topic: str,
        quiz_text: str,
        user_answer: str,
    ) -> str:
        context = self.memory.get_context(user_id)
        user_prompt = f"""
请批改学生答案，并输出评分和薄弱点诊断。

主题：{topic}

题目：
{quiz_text}

学生答案：
{user_answer}

学生长期记忆：
{context}

请给出：
1. 总分，满分 100
2. 每题点评
3. 错因分析
4. 薄弱知识点
5. 下一步练习建议
"""
        feedback = self.llm.generate(QUIZ_SYSTEM_PROMPT, user_prompt, temperature=0.25)

        score = self._extract_score(feedback)
        self.memory.add_quiz_result(user_id, topic, score, feedback)

        # 把本次错误粗略记入错题库，真实项目可进一步结构化每道题
        if score < 80:
            self.memory.add_mistake(
                user_id=user_id,
                topic=topic,
                question=quiz_text[:1000],
                user_answer=user_answer[:1000],
                correct_answer="见模型反馈",
                analysis=feedback[:1500],
            )

        return feedback

    @staticmethod
    def _extract_score(text: str) -> float:
        """
        简单提取分数。真实项目可要求模型输出 JSON。
        """
        import re
        patterns = [
            r"总分[:：]\s*(\d+(?:\.\d+)?)",
            r"得分[:：]\s*(\d+(?:\.\d+)?)",
            r"(\d+(?:\.\d+)?)\s*/\s*100",
        ]
        for p in patterns:
            m = re.search(p, text)
            if m:
                return float(m.group(1))
        return 0.0


class MemoryAgent(BaseAgent):
    def summarize_learning(
        self,
        user_id: str,
        raw_text: str,
    ) -> dict[str, Any]:
        context = self.memory.get_context(user_id)
        user_prompt = f"""
请将本次学习内容整理成长期记忆 JSON。

本次内容：
{raw_text}

已有记忆：
{context}
"""
        result = self.llm.generate(MEMORY_SYSTEM_PROMPT, user_prompt, temperature=0.2)

        try:
            data = json.loads(result)
        except json.JSONDecodeError:
            data = {
                "summary": result,
                "mastered_points": [],
                "weak_points": [],
                "mistakes": [],
                "next_actions": [],
            }

        self.memory.save_memory_summary(user_id, data)
        return data


class StudyAgentSystem:
    """
    对外统一入口。
    Streamlit 或后端 API 都可以调用这一层。
    """

    def __init__(self, db_path: str):
        self.memory = MemoryStore(db_path)
        self.llm = LLMClient()
        self.planner = PlannerAgent(self.memory, self.llm)
        self.tutor = TutorAgent(self.memory, self.llm)
        self.quiz = QuizAgent(self.memory, self.llm)
        self.memory_agent = MemoryAgent(self.memory, self.llm)
