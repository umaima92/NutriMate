# NutriMate – AI Nutrition Coach

An AI-powered nutrition assistant that helps users track food intake, understand nutrition and plan meals through conversational AI.

## Features

- AI-powered nutrition chatbot
- Food logging and daily nutrition tracking
- Calorie and macronutrient summaries
- Personalized meal-planning assistance
- Voice input and spoken responses
- User profiles and food-log storage
- Retrieval-Augmented Generation (RAG)

## Technology Stack

- **Python** – Main programming language
- **Streamlit** – User interface
- **LangChain** – LLM integration
- **LangGraph** – Workflow orchestration
- **Groq** – LLM access and speech transcription
- **USDA FoodData Central API** – Nutrition data
- **Hugging Face** – Text embeddings
- **FAISS** – Vector similarity search
- **SQLite** – Database
- **Docker** – Containerization
- **Railway** – Cloud deployment

## Project Structure

```text
NutriMate/
├── agents/
├── database/
├── rag/
├── tests/
├── tools/
├── .streamlit/
├── app.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Installation

Clone the repository:

```bash
git clone https://github.com/umaima92/NutriMate.git
cd NutriMate
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file and add the required API credentials.

Run the application:

```bash
streamlit run app.py
```

## Docker

Build the image:

```bash
docker build -t nutrimate .
```

Run the container:

```bash
docker run -p 8501:8501 --env-file .env nutrimate
```

## Deployment

The application is deployed on Railway.

## API Documentation

NutriMate includes a REST API built using FastAPI.

### Available Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API information |
| GET | `/health` | Health check |
| GET | `/nutrition/{food_name}` | Retrieve food nutrition information |

### Live API Links

- [Swagger Documentation](https://lovely-determination-production-7f97024d.up.railway.app/docs)
- [Health Check](https://lovely-determination-production-7f97024d.up.railway.app/health)
- [OpenAPI Schema](https://lovely-determination-production-7f97024d.up.railway.app/openapi.json)


**Live Demo:**  
https://nutrimate-production-88c02d38.up.railway.app

## Repository

[GitHub – NutriMate](https://github.com/umaima92/NutriMate)
