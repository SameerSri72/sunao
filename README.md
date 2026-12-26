# Sunao (सुनाओ, "tell it to me")

Most book apps explain the book to you. Sunao does the reverse: you explain the book to it,
by voice, and it checks your retelling against the page.

Built for the Sarvam Year-End Hackathon, Resolution 01: Read More Books. Work in progress.

## Setup

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your Sarvam API key.
3. `python hello.py` saves a WAV of Sunao asking "अच्छा, फिर क्या हुआ?"
4. `uvicorn app:app --reload`, then open http://localhost:8000 and allow the microphone.

## What works today

Retell a short scene from Premchand's *Idgah* aloud. Sunao checks four key points and shows the book's own line
when you mix one up.

| Sarvam product | Job |
|---|---|
| Bulbul | Asks the question and speaks the feedback |
| Saaras | Turns the spoken retelling into text (Hindi, English or Hinglish) |
| Prism | Marks each key point as got it, missed or mixed up, with probabilities |

The passage and key points are typed in for now. Reading them from a page photo comes next.
