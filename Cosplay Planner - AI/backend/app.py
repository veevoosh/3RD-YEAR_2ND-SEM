from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

for m in genai.list_models():
    if "generateContent" in m.supported_generation_methods:
        print(m.name)

app = FastAPI()

# Allow local browser requests during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] ,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



# YOUUUUUUUU DUDE YOUUUUUUUUUUU
model = genai.GenerativeModel("gemini-flash-latest")
print(f"Model loaded: {model.model_name}")  

print(os.getenv("GEMINI_API_KEY"))

class GenerateRequest(BaseModel):
    character: str

@app.get("/")
def home():
    return {"message": "Cosplay Planner API running"}

@app.post("/generate")
def generate(request: GenerateRequest):
    character = request.character.strip()
    if not character:
        return {"result": "Please provide a character name."}

    prompt = f"""
    You are a cosplay crafting assistant.

    Generate a cosplay build guide for the character: {character}

    The guide must be suitable for cosplayers in the Philippines.

    Follow these STRICT formatting rules.

    Return the response using the exact sections below:

    CHARACTER
    {character}

    DIFFICULTY
    (beginner / intermediate / advanced)
  
    MATERIALS
    - material name
    - material name
    - material name

    ALTERNATIVE MATERIALS
    - original material → cheaper alternative

    TOOLS
    - tool
    - tool

    SAFETY WARNINGS
    - warning
    - warning

    SEARCH KEYWORDS
    - keyword for image search
    - keyword for image search

    PHILIPPINE SHOPPING TIPS
    - suggestion
    - suggestion
    """

    try:
      response = model.generate_content(prompt)
      text_result = getattr(response, "text", None) or str(response)
    except Exception as e:
        text_result = f"Gemini API error: {str(e)}"

    return {
        "character": character,
        "guide": response.text
        }

# Example usage in JavaScript
# const response = await fetch("http://127.0.0.1:8000/generate", {
#   method: "POST",
#   headers: { "Content-Type": "application/json" },
#   body: JSON.stringify({ character
# });


