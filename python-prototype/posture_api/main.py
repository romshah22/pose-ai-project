from typing import Optional

from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .posture_logic import analyze_frame, Stage


app = FastAPI(title="Posture / Squat Form API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/analyze")
async def analyze(
    image: UploadFile = File(...),
    counter: int = Form(0),
    stage: Optional[Stage] = Form(None),
):
    """
    Analyze a single frame from the client.

    - `image`: JPEG/PNG frame captured from webcam (multipart/form-data)
    - `counter`: current squat count on the client
    - `stage`: current stage ("up" or "down") on the client
    """
    try:
        contents = await image.read()
        result = analyze_frame(contents, counter=counter, stage=stage)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Serve the frontend (static files) from the "static" directory in this package.
app.mount(
    "/", StaticFiles(directory=str(__file__).rsplit("/", 1)[0] + "/static", html=True), name="static"
)

