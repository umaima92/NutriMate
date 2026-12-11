from fastapi import FastAPI, HTTPException
import requests

from tools.nutrition_api import search_food

app = FastAPI(
    title="NutriMate API",
    description="API for NutriMate AI Nutrition Coach",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to NutriMate API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/nutrition/{food_name}")
def get_nutrition(food_name: str):
    try:
        result = search_food(food_name)

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Food not found"
            )

        return result

    except ValueError as error:
        raise HTTPException(status_code=500, detail=str(error))

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="USDA nutrition service is unavailable"
        )