# Career Source of Truth - Asha Verma

## Purpose

This file lists everything I have done. The job agent may only use facts that are written here.
This is a made-up example profile for class. Replace it with your own.

## Professional profile

- **Current positioning:** AI Engineer | LLM Apps | RAG | Agents
- **Experience range:** About 6 years across LLM applications, machine learning, and data analytics.
- **Core strengths:** Agent systems, RAG, LLM evaluation, production APIs, forecasting, search ranking, and data pipelines.
- **Working style:** Takes features from idea to production, including data, model, API, evaluation, and monitoring.
- **Looking for:** AI Engineer or Senior AI Engineer roles in India (Bangalore, Pune, Hyderabad, or remote).

## Career timeline

| Organization | Role | Location | Dates |
|---|---|---|---|
| Nimbus Analytics | Senior AI Engineer | Bangalore, India | Jan 2023 - Present |
| Kirana Commerce | Machine Learning Engineer | Pune, India | Jul 2021 - Dec 2022 |
| DataPeak Solutions | Data Analyst | Hyderabad, India | Jun 2019 - Jun 2021 |

## Nimbus Analytics

Nimbus Analytics sells a business intelligence product to mid-size companies.

### Scope

- Built InsightBot, a multi-agent assistant in LangGraph. Users ask business questions in plain English. A planner agent splits the question, a SQL agent writes and runs queries, a chart agent creates charts, and a writer agent gives an answer with sources.
- Added human approval before any query that touches more than 1 million rows.
- Designed a hybrid RAG pipeline on PostgreSQL with pgvector. It combines vector search, BM25 keyword search, and a reranker over more than 2 million support documents.
- Tested chunk sizes (256, 512, 1024 tokens) and three embedding models, and picked 512-token chunks with OpenAI text-embedding-3-small.
- Raised RAG answer accuracy from 71% to 89% on a golden dataset of 500 questions.
- Built and deployed two MCP servers with FastMCP. They expose the internal reporting APIs (revenue, usage, and customer health reports) as tools. Four internal agent products use them.
- Set up the evaluation pipeline: LLM-as-Judge with a written rubric, a 500-question golden dataset, and GitHub Actions checks that block a release when accuracy drops by more than 2 points.
- Traced every agent run in Langfuse and tracked latency, token use, cost, and tool errors in Prometheus and Grafana.
- Deployed FastAPI services on AWS ECS with Docker and GitHub Actions. The services handle about 50,000 requests a day with p95 latency under 2.5 seconds.
- Cut LLM cost by 40% with prompt caching, a small model for routing questions, and streaming responses.
- Mentored two junior engineers and ran weekly design reviews for the AI team.

### Outcomes

- InsightBot is used by more than 300 customer companies.
- Support tickets about reports dropped by 25% after the RAG assistant launched.
- LLM cost fell by 40% while answer accuracy went up.

### Technologies

- Python, FastAPI, PostgreSQL, pgvector, Redis
- LangGraph, CrewAI (internal prototypes), MCP, FastMCP
- OpenAI, Claude, Gemini
- Qdrant (tested), BM25, Cohere Reranker
- Langfuse, Prometheus, Grafana
- AWS ECS, S3, Lambda, Docker, GitHub Actions

## Kirana Commerce

Kirana Commerce is an online grocery company that works with local stores.

### Scope

- Built a demand forecasting model with XGBoost for more than 3,000 grocery stores, using sales history, holidays, weather, and promotions.
- Built the product search ranking model with learning-to-rank (LightGBM LambdaMART).
- Built a text classifier (fine-tuned DistilBERT) that routes customer support tickets to the right team.
- Built the feature pipelines in Airflow and served models with FastAPI.

### Outcomes

- Stock-outs fell by 18% after the forecasting model launched.
- Search conversion rose by 12% in an A/B test.
- 80% of support tickets are routed without manual review.

### Technologies

- Python, PyTorch, scikit-learn, XGBoost, LightGBM, Hugging Face Transformers
- Airflow, PostgreSQL, FastAPI, Docker, AWS S3

## DataPeak Solutions

DataPeak Solutions is a data consulting company.

### Scope

- Built SQL and Python ETL pipelines for retail and banking clients.
- Built Power BI and Metabase dashboards that replaced manual weekly Excel reports.
- Built a customer churn model (logistic regression and random forest) for a banking client.

### Outcomes

- The churn model identified 65% of churners one month before they left.
- Clients saved about 10 hours a week of manual reporting.

### Technologies

- Python, pandas, SQL, scikit-learn, Power BI, Metabase

## Projects

- **DocChat:** an open-source PDF question-answering app with citations. Built with FastAPI, Qdrant, and Claude. More than 400 GitHub stars.
- **Eval Kit:** a small Python library that runs LLM-as-Judge evals on CSV datasets and writes HTML reports.

## Education

- B.Tech in Computer Science, Sahyadri Institute of Technology, 2015 - 2019, CGPA 8.7.
- Final-year project: news article classification with LSTMs.

## Skill inventory

### Languages, backend, and data

- Python, SQL, FastAPI, PostgreSQL, Redis, pandas, Airflow, Docker, AWS (ECS, S3, Lambda), GitHub Actions.

### LLMs and agents

- OpenAI, Claude, Gemini, LangGraph, CrewAI, tool calling, structured outputs, multi-agent workflows, human approval steps.
- MCP: built and deployed MCP servers with FastMCP, and connected third-party MCP servers to agents.

### RAG and search

- pgvector, Qdrant, hybrid search, BM25, rerankers, chunking strategies, embedding model selection, learning-to-rank.

### Machine learning

- PyTorch, scikit-learn, XGBoost, LightGBM, Hugging Face Transformers, forecasting, text classification.

### Evaluation and production

- LLM-as-Judge, golden datasets, A/B testing, CI checks for model quality, Langfuse, Prometheus, Grafana.
