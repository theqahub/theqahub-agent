# UI Setup

## Backend

```bash
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

## Frontend

```bash
cd web
npm install
npm run dev
```

La UI asume por defecto que la API vive en `http://localhost:8000`.

