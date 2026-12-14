"""Talk2Post: turn a spoken video into ready-to-post Instagram captions.

Pipeline:  video -> Gemini (listens to the video, transcribes it and writes captions)
One free API key, no heavy local installs.
"""
import json
import os
import tempfile
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_UPLOAD_MB", "200")) * 1024 * 1024

# Model names change often. If you get a "model not found" error, run list_models.py
# and set GEMINI_MODEL in .env to one of the names it prints.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

MIME_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".avi": "video/x-msvideo",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpg",
    ".3gp": "video/3gpp",
    ".mp3": "audio/mp3",
    ".wav": "audio/wav",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
}
TONES = {
    "casual": "friendly and conversational, like talking to a friend",
    "professional": "clear, credible and polished, without sounding stiff",
    "funny": "light, witty and playful, with a touch of humour",
    "inspirational": "warm, uplifting and motivating",
}

CAPTION_RULES = """Write exactly 3 Instagram caption options, each with a different angle \
(for example: story-led, one-clear-tip, question-led). For each option provide:
- "angle": a 2-4 word label for the approach
- "hook": the first line. It must stop the scroll in under 12 words. No clickbait that the video does not deliver on.
- "body": 2-5 short paragraphs or lines, easy to read on a phone, ending with a natural call to action
- "hashtags": 5-8 relevant hashtags, mixing broad and niche

Rules:
- Spoken language is messy (fillers, repetition, run-on sentences). Never copy it word for word. \
Keep the speaker's meaning, facts and personality, and write it the way a person would write a post.
- Use only information from the speech. Do not invent facts, numbers or claims.
- Write in the same language the speaker uses.
- Use emojis sparingly (0-3 per caption) and only where they fit the tone.
- Keep hook + body under 1500 characters."""

VIDEO_PROMPT = """You are helping a creator turn a video of themselves talking into Instagram captions.

Step 1: Transcribe what the speaker says, accurately and in full. Leave out filler sounds like "um", but keep the words.
Step 2: Using that transcript, write the captions.

{rules}

{context}

Respond with JSON only, in this shape:
{{"transcript": "...", "captions": [{{"angle": "...", "hook": "...", "body": "...", "hashtags": ["#..."]}}]}}"""

TEXT_PROMPT = """You are helping a creator turn what they said in a video into Instagram captions.

{rules}

{context}

<transcript>
{transcript}
</transcript>

Respond with JSON only, in this shape:
{{"captions": [{{"angle": "...", "hook": "...", "body": "...", "hashtags": ["#..."]}}]}}"""


def build_context(tone: str, style_sample: str) -> str:
    parts = [f"Tone: {TONES.get(tone, TONES['casual'])}."]
    if style_sample:
        parts.append(
            "Match the voice of these earlier posts by the same creator (vocabulary, sentence "
            "length, emoji habits). Do not reuse their content:\n"
            f"<past_posts>\n{style_sample}\n</past_posts>"
        )
    return "\n\n".join(parts)


def parse_response(raw: str) -> dict:
    """Pull the JSON object out of the model reply and normalise it."""
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The model did not return JSON.")
    data = json.loads(raw[start : end + 1])
    captions = []
    for item in data.get("captions", []):
        hashtags = [
            "#" + str(h).strip().lstrip("#").replace(" ", "")
            for h in item.get("hashtags", [])
            if str(h).strip().lstrip("#")
        ]
        captions.append(
            {
                "angle": str(item.get("angle", "")).strip() or "Option",
                "hook": str(item.get("hook", "")).strip(),
                "body": str(item.get("body", "")).strip(),
                "hashtags": hashtags,
            }
        )
    if not captions:
        raise ValueError("No captions were returned.")
    return {"transcript": str(data.get("transcript", "")).strip(), "captions": captions}


def friendly_error(exc: Exception) -> str:
    """Turn common Gemini errors into messages a beginner can act on."""
    text = str(exc)
    low = text.lower()
    if "api key" in low or "api_key_invalid" in low or "permission_denied" in low:
        return "Gemini rejected the API key. Check GEMINI_API_KEY in your .env file."
    if "429" in text or "resource_exhausted" in low or "quota" in low:
        return "You've hit the free usage limit for now. Wait a minute and try again."
    if "404" in text or "not_found" in low or "not found" in low:
        return (
            f"The model '{GEMINI_MODEL}' isn't available. Run list_models.py and set "
            "GEMINI_MODEL in .env to one of the names it prints."
        )
    return text


def get_client():
    from google import genai

    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def ask_gemini(client, contents) -> dict:
    from google.genai import types

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    if not response.text:
        raise ValueError("Gemini returned no text. The video may have been blocked or have no speech.")
    return parse_response(response.text)


def process_media(path: str, mime_type: str, tone: str, style_sample: str) -> dict:
    """Upload the file, wait until Gemini has processed it, then transcribe and caption."""
    from google.genai import types

    client = get_client()
    uploaded = client.files.upload(file=path, config=types.UploadFileConfig(mime_type=mime_type))
    try:
        deadline = time.time() + 300
        while getattr(uploaded.state, "name", str(uploaded.state)) == "PROCESSING":
            if time.time() > deadline:
                raise TimeoutError("Gemini took too long to process this video.")
            time.sleep(2)
            uploaded = client.files.get(name=uploaded.name)
        if getattr(uploaded.state, "name", str(uploaded.state)) == "FAILED":
            raise ValueError("Gemini could not process this file.")

        prompt = VIDEO_PROMPT.format(rules=CAPTION_RULES, context=build_context(tone, style_sample))
        return ask_gemini(client, [uploaded, prompt])
    finally:
        try:
            client.files.delete(name=uploaded.name)
        except Exception:  # noqa: BLE001
            pass


def captions_from_text(transcript: str, tone: str, style_sample: str) -> dict:
    prompt = TEXT_PROMPT.format(
        rules=CAPTION_RULES, context=build_context(tone, style_sample), transcript=transcript
    )
    return ask_gemini(get_client(), prompt)


def require_key():
    if not os.getenv("GEMINI_API_KEY"):
        return jsonify(error="GEMINI_API_KEY is not set. Add it to your .env file."), 500
    return None


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/generate")
def api_generate():
    missing = require_key()
    if missing:
        return missing
    upload = request.files.get("video")
    if not upload or not upload.filename:
        return jsonify(error="Choose a video file first."), 400
    ext = Path(upload.filename).suffix.lower()
    if ext not in MIME_TYPES:
        return jsonify(error=f"{ext or 'That'} files aren't supported. Try MP4, MOV, WebM or MP3."), 400

    tone = request.form.get("tone", "casual")
    style_sample = request.form.get("style_sample", "").strip()[:4000]

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    try:
        upload.save(tmp)
        tmp.close()
        result = process_media(tmp.name, MIME_TYPES[ext], tone, style_sample)
    except Exception as exc:  # noqa: BLE001
        app.logger.exception("Generation failed")
        return jsonify(error=friendly_error(exc)), 500
    finally:
        tmp.close()
        os.unlink(tmp.name)

    if not result["transcript"]:
        return jsonify(error="No speech was found in this video."), 422
    return jsonify(result)


@app.post("/api/captions")
def api_captions():
    missing = require_key()
    if missing:
        return missing
    body = request.get_json(silent=True) or {}
    transcript = (body.get("transcript") or "").strip()
    if not transcript:
        return jsonify(error="The transcript is empty."), 400
    tone = body.get("tone", "casual")
    style_sample = (body.get("style_sample") or "").strip()[:4000]
    try:
        result = captions_from_text(transcript, tone, style_sample)
    except Exception as exc:  # noqa: BLE001
        app.logger.exception("Caption generation failed")
        return jsonify(error=friendly_error(exc)), 500
    return jsonify(captions=result["captions"])


@app.errorhandler(413)
def too_large(_err):
    limit = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
    return jsonify(error=f"That file is too large. The limit is {limit} MB."), 413


if __name__ == "__main__":
    app.run(debug=False, port=int(os.getenv("PORT", "5000")))
