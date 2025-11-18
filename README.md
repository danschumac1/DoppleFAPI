# Dopplebot (FastAPI Version)

This project runs the Dopplebot social-deduction chat game using FastAPI, SQLite databases, and OpenAI models.

## SETUP INSTRUCTIONS
------------------

1. Create a virtual environment:
   python -m venv venv

2. Activate the environment:
   source venv/bin/activate

3. Install dependencies:
   pip install -r resources/requirements.txt

4. Create your environment file:
   touch resources/.env

5. Add your OpenAI API key to resources/.env:
   OPENAI_API_KEY=sk-proj-...

6. Run the FastAPI app:
   uvicorn src.main:app --reload

Open your browser to:
   http://127.0.0.1:8000
