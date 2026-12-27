# Sunao (सुनाओ, "tell it to me")

Most book apps explain the book to you. Sunao does the reverse: you explain the book to it,
by voice, and it checks your retelling against the page.

Built for the Sarvam Year-End Hackathon, Resolution 01: Read More Books. Work in progress.

## How it works

1. Photograph a page you just read, or start with the built-in scene from Premchand's *Idgah*.
2. Fix any reading mistakes in the text.
3. Sunao asks, aloud, "अच्छा, फिर क्या हुआ?" and you retell the page in your own words.
4. Everything you said is checked against the whole page, and each key point is marked got it, missed, mixed up or not sure. If you mixed something up, Sunao shows and
   reads out the book's own line. That line always comes from the page, never from a model.

| Sarvam product | Job | Code |
|---|---|---|
| Document AI | Reads the page photo | `read_photo` |
| Sarvam 105B | Picks the facts worth remembering, citing line numbers | `write_key_points` |
| Prism | Drops key points the cited lines do not support, then checks the retelling | `check_points` |
| Sarvam 105B + Prism | Split the retelling into claims and check each one against the closest lines | `check_claims` |
| Saaras | Turns the spoken retelling into text | `transcribe` |
| Bulbul | Asks the question and speaks the feedback | `speak` |

All of these calls live in `sarvam.py`.

## Languages

Hindi, Bengali, Marathi, Gujarati, Tamil, Telugu, Kannada, Malayalam, Punjabi, Odia and English.
Hindi has been tried with a real voice. The others were checked with one short translated story and
computer-generated speech, not yet with native speakers or page photos.

## Setup

Needs Python 3.12 or newer (built on 3.14).

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your Sarvam API key.
3. `python hello.py` checks the key by saving a WAV of Sunao's question.
4. `uvicorn app:app --reload`, then open http://localhost:8000 and allow the microphone.

`python check_decide.py` checks the rule that says "not sure" instead of guessing.

## Deploy

`render.yaml` describes a free Render web service. In Render choose New > Blueprint, pick this repo,
and enter `SARVAM_API_KEY` when asked. Free services lose saved pages when they restart.
The app limits how many requests each visitor, and everyone together, can make per day.
