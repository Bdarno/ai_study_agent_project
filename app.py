import streamlit as st

from config import settings
from agents import StudyAgentSystem


st.set_page_config(
    page_title="AI 学习规划 + 作业辅导 Agent",
    page_icon="🎓",
    layout="wide",
)


@st.cache_resource
def get_system():
    return StudyAgentSystem(settings.db_path)


system = get_system()

st.title("🎓 AI 学习规划 + 作业辅导 Agent")
st.caption("Planner Agent · Tutor Agent · Quiz Agent · Memory Agent")

with st.sidebar:
    st.header("学生信息")

    user_id = st.text_input("学生 ID", value="student_001")
    goal = st.text_area("学习目标", value="准备计算机考研，重点提升数据结构、操作系统和数学基础")
    level = st.selectbox(
        "当前基础",
        ["零基础", "入门", "有一定基础", "中等", "较好"],
        index=2,
    )
    daily_minutes = st.slider("每天学习时间（分钟）", 20, 300, 90, step=10)
    deadline = st.text_input("截止日期", value="3个月后")
    extra = st.text_area("额外要求", value="希望每天任务明确，有错题复盘机制")

    st.divider()
    if settings.openai_api_key:
        st.success("已检测到 OPENAI_API_KEY")
    else:
        st.warning("未检测到 OPENAI_API_KEY，当前为 mock 演示模式")

tab_plan, tab_tutor, tab_quiz, tab_memory = st.tabs([
    "🧭 学习规划",
    "🧑‍🏫 作业辅导",
    "📝 自动出题/评估",
    "🧠 学习记忆",
])


with tab_plan:
    st.subheader("Planner Agent：生成个性化学习路径")

    if st.button("生成学习计划", type="primary"):
        with st.spinner("正在生成学习路径..."):
            plan = system.planner.create_plan(
                user_id=user_id,
                goal=goal,
                level=level,
                daily_minutes=daily_minutes,
                deadline=deadline,
                extra_requirements=extra,
            )
        st.session_state["latest_plan"] = plan
        st.markdown(plan)

    latest_plan = system.memory.latest_plan(user_id)
    if latest_plan:
        with st.expander("查看最近一次学习计划", expanded=False):
            st.markdown(latest_plan)


with tab_tutor:
    st.subheader("Tutor Agent：逐步讲解难题")

    topic = st.text_input("题目主题", value="数据结构：二叉树遍历")
    question = st.text_area(
        "输入题目",
        value="给定一棵二叉树的前序遍历和中序遍历，如何重建这棵二叉树？请说明算法思路和复杂度。",
        height=150,
    )
    attempt = st.text_area("你的尝试或疑问（可选）", value="", height=100)

    if st.button("开始讲解", type="primary"):
        with st.spinner("Tutor Agent 正在讲解..."):
            explanation = system.tutor.explain_question(
                user_id=user_id,
                topic=topic,
                question=question,
                student_attempt=attempt,
            )
        st.session_state["latest_tutor"] = explanation
        st.markdown(explanation)

    if "latest_tutor" in st.session_state:
        if st.button("把本次讲解写入长期记忆"):
            data = system.memory_agent.summarize_learning(
                user_id=user_id,
                raw_text=st.session_state["latest_tutor"],
            )
            st.success("已写入长期记忆")
            st.json(data)


with tab_quiz:
    st.subheader("Quiz Agent：自动出题 + 批改评估")

    quiz_topic = st.text_input("测试主题", value="操作系统：进程与线程")
    difficulty = st.selectbox("难度", ["基础", "中等", "困难"], index=1)
    num_questions = st.slider("题目数量", 1, 10, 5)

    if st.button("生成小测", type="primary"):
        with st.spinner("Quiz Agent 正在出题..."):
            quiz = system.quiz.generate_quiz(
                user_id=user_id,
                topic=quiz_topic,
                difficulty=difficulty,
                num_questions=num_questions,
            )
        st.session_state["latest_quiz"] = quiz
        st.markdown(quiz)

    if "latest_quiz" in st.session_state:
        st.divider()
        st.markdown("### 当前小测")
        st.markdown(st.session_state["latest_quiz"])

        user_answer = st.text_area("提交你的答案", height=200)
        if st.button("批改答案"):
            with st.spinner("正在批改并诊断薄弱点..."):
                feedback = system.quiz.grade_quiz(
                    user_id=user_id,
                    topic=quiz_topic,
                    quiz_text=st.session_state["latest_quiz"],
                    user_answer=user_answer,
                )
            st.session_state["latest_feedback"] = feedback
            st.markdown(feedback)

        if "latest_feedback" in st.session_state:
            if st.button("把本次测评写入长期记忆"):
                data = system.memory_agent.summarize_learning(
                    user_id=user_id,
                    raw_text=st.session_state["latest_feedback"],
                )
                st.success("已写入长期记忆")
                st.json(data)


with tab_memory:
    st.subheader("Memory Agent：学习进度与错题记录")

    col1, col2 = st.columns([1, 1])
    with col1:
        manual_topic = st.text_input("手动记录主题", value="数学：极限")
        manual_status = st.selectbox("状态", ["未开始", "学习中", "已掌握", "需要复习"])
    with col2:
        manual_note = st.text_area("记录内容", value="今天完成了基础概念复习，但洛必达法则还不熟。")

    if st.button("保存学习进度"):
        system.memory.add_progress(
            user_id=user_id,
            topic=manual_topic,
            status=manual_status,
            note=manual_note,
        )
        st.success("已保存进度")

    st.divider()

    dashboard = system.memory.dashboard(user_id)

    st.markdown("### 学生画像")
    st.json(dashboard["student"])

    st.markdown("### 最近学习计划")
    if dashboard["latest_plan"]:
        st.markdown(dashboard["latest_plan"])
    else:
        st.info("暂无学习计划")

    st.markdown("### 进度记录")
    if dashboard["progress"]:
        st.dataframe(dashboard["progress"], use_container_width=True)
    else:
        st.info("暂无进度记录")

    st.markdown("### 错题记录")
    if dashboard["mistakes"]:
        st.dataframe(dashboard["mistakes"], use_container_width=True)
    else:
        st.info("暂无错题记录")

    st.markdown("### 测评记录")
    if dashboard["quizzes"]:
        st.dataframe(dashboard["quizzes"], use_container_width=True)
    else:
        st.info("暂无测评记录")
