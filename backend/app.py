import os
import joblib
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Initialize app
app = FastAPI(title="AI Health Assistant API")

# Enable CORS (so frontend can talk to backend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------
# Load ML model (chatbot part)
# ---------------------------
MODEL_PATH = os.path.join(os.path.dirname(__file__), "model", "symptom_classifier.pkl")
pipeline = None
if os.path.exists(MODEL_PATH):
    pipeline = joblib.load(MODEL_PATH)

class ChatRequest(BaseModel):
    message: str

@app.get("/")
async def root():
    return {"message": "AI Health Assistant Backend is running!"}

@app.post("/chat")
async def chat(req: ChatRequest):
    user_message = req.message

    if pipeline:
        try:
            prediction = pipeline.predict([user_message])[0]
            reply = f"Our system thinks you may have: {prediction}"
        except Exception as e:
            reply = f"⚠️ Error during prediction: {str(e)}"
    else:
        reply = "⚠️ Model not loaded. Please train or place model file in backend/model/."

    return {"reply": reply}

# ---------------------------
# Signup & Login (auth part)
# ---------------------------
users = {}  # fake in-memory store, replace with DB later

class SignupRequest(BaseModel):
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

@app.post("/signup")
def signup(request: SignupRequest):
    if request.email in users:
        raise HTTPException(status_code=400, detail="User already exists")
    users[request.email] = request.password
    return {"message": "Signup successful"}

@app.post("/login")
def login(request: LoginRequest):
    if request.email not in users or users[request.email] != request.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"message": "Login successful"}
