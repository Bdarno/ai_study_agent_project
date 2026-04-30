# AI 学习规划 + 作业辅导 Agent

这是一个可直接运行的多 Agent 学习助手 MVP，包含：

- Planner Agent：生成个性化学习路径
- Tutor Agent：逐步讲解难题
- Quiz Agent：自动出题、评分、诊断薄弱点
- Memory Agent：记录学习目标、学习进度、错题和对话摘要
- Streamlit Web 页面
- SQLite 长期记忆数据库

## 1. 安装

```bash
cd ai_study_agent_project
python -m venv .venv
```

Windows：

```bash
.venv\Scripts\activate
```

macOS / Linux：

```bash
source .venv/bin/activate
```

安装依赖：

```bash
pip install -r requirements.txt
```

## 2. 配置 API Key

复制环境变量文件：

```bash
copy .env.example .env
```

macOS / Linux：

```bash
cp .env.example .env
```

然后编辑 `.env`：

```env
OPENAI_API_KEY=你的_key
OPENAI_MODEL=gpt-5.5
DB_PATH=study_agent.db
```

## 3. 运行

```bash
streamlit run app.py
```

浏览器打开后，输入学生 ID、目标、基础水平，即可生成学习路径、辅导题目、出题评估和查看记忆。

## 4. 推荐答辩亮点

可以在作品说明中写：

- 使用 Planner/Tutor/Quiz/Memory 多 Agent 协作
- 支持连续多轮学习，能根据错题和进度动态调整学习路径
- 通过 SQLite 实现长期记忆，而不是只依赖单轮对话
- 学习规划具备知识点拆解、周计划、每日任务和检查点
- Quiz Agent 可自动生成题目、给出评分和薄弱点诊断

## 5. 项目结构

```text
ai_study_agent_project/
├── app.py
├── agents.py
├── memory.py
├── prompts.py
├── config.py
├── requirements.txt
├── .env.example
└── README.md
```
