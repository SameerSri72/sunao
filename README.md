# Sunao (सुनाओ, "tell it to me")

Most book apps explain the book to you. Sunao does the reverse: you explain the book to it,
by voice, and it checks your retelling against the page.

Built for the Sarvam Year-End Hackathon, Resolution 01: Read More Books.

## How it works

1. Photograph a page you just read, or start with the built-in scene from Premchand's *Idgah*.
2. Fix any reading mistakes in the text.
3. Sunao asks, aloud, "अच्छा, फिर क्या हुआ?" and you retell the page in your own words.
4. Everything you said is checked against the whole page, and each key point is marked got it, missed, mixed up or not sure. If you mixed something up, Sunao shows and
   reads out the book's own line. That line always comes from the page, never from a model.
5. What you missed or mixed up becomes up to 4 short questions, saved in your browser. Prism checks each answer
   against the book's line first.
6. Sunao asks one aloud the next day, and you answer by voice:
   - **Right:** it asks again after 3, then 7, then 16 days. After that, the point is remembered for good.
   - **Wrong, or "I don't remember":** it says "कोई बात नहीं" (no problem), reads out the book's own line, and asks
     again the next day.
   - **Not sure:** if Prism is not sure about your answer, Sunao does not mark it wrong. It reads out the line and asks
     again the next day.

**Try it without waiting:** retell the *Idgah* page but leave something out, press "Demo: skip ahead to that day",
then answer "मुझे याद नहीं" (I don't remember).

```mermaid
flowchart LR
  A[Page photo] -->|Document AI| B[Numbered lines]
  B -->|Sarvam 105B, checked by Prism| C[Key points]
  D[Your voice] -->|Saaras| E[Retelling]
  E -->|Sarvam 105B| F[Single claims]
  C --> G{Prism}
  E --> G
  F --> G
  B --> G
  G -->|Bulbul| H[Spoken reply with the book's line]
  G --> I[Questions for another day]
  I -->|Bulbul asks, Saaras hears, Prism checks| I
```

| Sarvam product | Job | Code |
|---|---|---|
| Document AI | Reads the page photo | `read_photo` |
| Sarvam 105B | Picks the facts worth remembering, citing line numbers | `write_key_points` |
| Prism | Drops key points the cited lines do not support, then checks the retelling | `check_points` |
| Sarvam 105B + Prism | Split the retelling into claims and check each one against the closest lines | `check_claims` |
| Sarvam 105B + Prism | Write and check the questions for later reviews | `write_questions`, `check_answer` |
| Saaras | Turns the spoken retelling and answers into text | `transcribe` |
| Bulbul | Asks the question and speaks the feedback | `speak` |

All of these calls live in `sarvam.py`.

## Does it work? Accuracy with planted mistakes

42 retellings of 7 Premchand pages, in Hindi, English and Hinglish: 21 with one planted mistake, 21 without any.
Two stories were used for tuning. These results are from the other five (30 retellings).

| | Sunao, typed | Sunao, by voice | 105B alone, typed |
|---|---|---|---|
| Planted mistakes caught | 15/15 | 15/15 | 15/15 |
| False alarms on retellings with no mistake | **0/15** | **1/15** | 11/15 |
| Read out the best line as proof | 11/15 | 11/15 | 13/15 |
| Left-out key points noticed | 19/20 | 20/20 | not asked |

- "105B alone" is one plain prompt with reasoning off. It catches mistakes but also accuses readers who were right,
  which is why Sunao splits the work into small questions for Prism.
- The one false alarm came from speech: "हीरा" was heard as "ईरा".
- This is a small test. We wrote the retellings and labels ourselves, and the voices are computer-generated.
- Known weakness: Sunao does not always pick the clearest line as proof.

Run it with `python -m eval.run` or `python -m eval.run --voice`. Cases and full results are in `eval/`.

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

If Sarvam is busy, Sunao waits and tries again by itself.

## Deploy

`render.yaml` describes a free Render web service. In Render choose New > Blueprint, pick this repo,
and enter `SARVAM_API_KEY` when asked. Free services lose saved pages when they restart.
The app limits how many requests each visitor, and everyone together, can make per day.
