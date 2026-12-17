# VentureUp

Flask web application connecting startups, mentors, and investors.

## Local Setup

1. Create and activate the virtual environment, then install dependencies:
   ```powershell
   uv venv .venv --python 3.13
   uv pip install --python .venv\Scripts\python.exe -r requirements.txt
   ```
   *(Or with standard `python`/`pip`: `python -m venv .venv` and `.venv\Scripts\pip.exe install -r requirements.txt`.)*

2. Configure environment variables:
   Copy `.env.example` to `.env` and fill in secrets as needed.

3. Run the application locally:
   ```powershell
   .venv\Scripts\python.exe app.py
   ```
   The app runs on `http://127.0.0.1:5000`.

## Local Storage & Optional Services

- **Database**: By default `.env` targets `mongodb://localhost:27018/`.
  - To run a dedicated local MongoDB container (`mongo:7`), start Docker Desktop and run:
    ```powershell
    docker compose up -d
    ```
  - If local MongoDB is not running (or `MONGO_URI=local`), [models/__init__.py](models/__init__.py) automatically falls back to a local JSON store at `data/local_db.json`.
- **Image uploads**: When `CLOUD_NAME`, `API_KEY`, and `API_SECRET` in `.env` are left as placeholders (or `local`), [tools/image.py](tools/image.py) saves uploaded logos and profile pictures locally under `static/uploads/`.

