# Talk2Post

![Talk2Post screenshot](screenshot.png)
Turn a video of you talking into ready-to-post Instagram captions.

Upload a video and Gemini listens to it, transcribes what you said and writes three caption options (hook, body and hashtags) in your tone. You edit, copy and post.

```
video  ->  Gemini (transcribes and writes captions in one request)  ->  3 captions
```

No heavy installs: just Flask and the Google GenAI library, with a free API key.

## Quick start

You need Python 3.10+ and a free Gemini API key from https://aistudio.google.com/apikey.

```bash
python -m venv .venv
.venv\Scripts\activate           # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

copy .env.example .env           # macOS/Linux: cp .env.example .env
# open .env and paste your GEMINI_API_KEY

python app.py
```

Open http://localhost:5000.

**Windows shortcut:** after the one-time setup, double-click `start.bat` to launch the app and open your browser. It uses the virtual environment if it finds one in this folder or the folder above.

If you see "model not found", run `python list_models.py`, pick a name from the list and set `GEMINI_MODEL` in `.env`. Model names change often.

## Configuration (.env)

| Variable | Default | Notes |
|---|---|---|
| `GEMINI_API_KEY` | none | Required |
| `GEMINI_MODEL` | `gemini-3.6-flash` | Run `list_models.py` to see options |
| `MAX_UPLOAD_MB` | `200` | Upload size limit |
| `PORT` | `5000` | |

## Project layout

```
app.py                Flask server and prompts
start.bat             Windows double-click launcher
list_models.py        Lists the Gemini models your key can use
templates/index.html  The whole front end (no build step)
```

## Notes

- Free tiers have rate limits. If you hit one, wait a minute and try again.
- Videos are uploaded to Google's servers for processing and deleted again right after the request. Don't use private footage.
- Captions are written in the language the speaker uses, so Hindi, Kannada, Tamil and other Indian languages can be tried without code changes. Test Hinglish and mixed speech yourself, quality varies.
- Never commit `.env`. It is already in `.gitignore`.

## Roadmap

- [ ] Saved voice profile, so you don't paste past captions every time
- [ ] Other platforms: LinkedIn, X, YouTube Shorts descriptions
- [ ] Carousel and Stories versions from the same video
- [ ] Hosted demo (for example on Hugging Face Spaces)
- [ ] Direct posting through the Instagram Graph API (Business and Creator accounts only)

## License

MIT
