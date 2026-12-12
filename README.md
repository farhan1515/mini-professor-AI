# MiniProfessorAI

AI teaching assistant where the professor controls the AI: upload course PDFs, set a teaching persona and limits, and students chat, take quizzes and make flashcards grounded in that material, with page citations.

**Live app:** https://mini-professor-ai.vercel.app
(The backend runs on a free tier and sleeps when idle, so the first request can take about a minute.)

**Stack:** Next.js 14, FastAPI, PostgreSQL (Neon), Qdrant, OpenAI, ElevenLabs.
More detail: [MINIPROFESSORAI.md](MINIPROFESSORAI.md)

## Run locally

Create `backend/.env` with at least `OPENAI_API_KEY`, `DATABASE_URL`, `QDRANT_URL` and `SECRET_KEY` (16+ characters).

```bash
docker compose up -d
cd backend && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt && uvicorn app.main:app --reload
cd frontend && npm install && npm run dev   # second terminal
```
