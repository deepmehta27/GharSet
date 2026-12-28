# GharSet

**Say what your home needs. GharSet calls your cook, maid and driver in their language, works
out if they really said yes, and asks you before every call.**

![House ready. 3 of 3 confirmed.](docs/house.jpg)

You have 4 people coming for dinner. You keep putting off the calls to your helpers, because if one
can't come you have to start again with someone else. With GharSet you say it once:

> Kal 4 log dinner pe hain. Sunita 6 baje aaye, Lakshmi 4 baje safai kare, Ramesh 7 baje station
> jaaye.

GharSet lists all three with their day and time. You tap "Call Sunita" and it asks her in Marathi.
She can't come, so it asks you, "Call Rekha, your backup?" You tap yes, and Rekha is confirmed. Then
Lakshmi, then Ramesh. _House ready. 3 of 3 confirmed._

Built for the Sarvam Year-End Hackathon, Stop Procrastinating track.

> [!NOTE]
> On the site, calls are **simulated**. No phone rings. You hear the call in your browser and play the
> helper, by speaking or typing. Live Sarvam models read your request and judge the reply.
> [Real calls](#a-real-call) only work from your own computer, so a visitor can never ring anyone.

**Try it now: https://gharset.vercel.app** (turn your sound on)

**Watch the demo (under 3 minutes): https://youtu.be/7do2pBhueNE**

## Made for everyone at home

![Three screens in Hindi: one big microphone, the list to check, and the answer](docs/phone.jpg)

The person who runs the home may not want to type, or read English. So there is one big microphone,
one question on each screen, and a picture for every helper: a pot for the cook, a broom for the maid,
a car for the driver.

- **Speak, check, tap.** You say it, and GharSet shows who comes and when. It only asks for what is
  missing, with buttons to tap: "What time should Sunita come?"
- **Or tap a helper.** Your helpers are on the first screen. One tap, then you pick the time.
- **Hindi or English.** The screens start in the language of your phone. If you speak Hindi or
  English, they follow you. The button at the top changes them by hand, and that choice stays.
- **Who comes tomorrow?** Everyone who really said yes stays on the first screen, with the time, until
  the day is over. Their light in the house stays on too. Whoever comes today or tomorrow is also
  on a card at the top.

## 10 languages for the calls

Hindi, Marathi, Kannada, Tamil, Telugu, Bengali, Gujarati, Malayalam, Punjabi and Odia. Tap one on
the first screen, and GharSet plans an example in it. It then calls the helper in that language, you
answer in it, by voice or by typing, and you see the answer in English. To pick another language for a
call, tap "Change" before you approve it. A backup is called in their own.

All 10 examples ask the same thing: "4 people are coming tomorrow, ask the cook to come at 6 in
the evening." The last column is a reply that sounds like a yes and isn't one.

| Language | What you can say | Not a yes |
| --- | --- | --- |
| Hindi (हिन्दी) | कल 4 लोग डिनर पर आ रहे हैं, कुक को बोलो शाम 6 बजे आए | Haan, dekhti hoon |
| Marathi (मराठी) | उद्या 4 जण जेवायला येणार आहेत, कुकला संध्याकाळी 6 वाजता यायला सांगा | Ho, baghte |
| Kannada (ಕನ್ನಡ) | ನಾಳೆ 4 ಜನ ಊಟಕ್ಕೆ ಬರ್ತಿದ್ದಾರೆ, ಅಡುಗೆಯವರಿಗೆ ಸಂಜೆ 6 ಗಂಟೆಗೆ ಬರೋಕೆ ಹೇಳಿ | ಹೂಂ, ನೋಡ್ತೀನಿ |
| Tamil (தமிழ்) | நாளைக்கு 4 பேர் சாப்பிட வர்றாங்க, சமையல்காரரை சாயங்காலம் 6 மணிக்கு வரச் சொல்லுங்க | சரி, பார்க்கலாம் |
| Telugu (తెలుగు) | రేపు 4 మంది భోజనానికి వస్తున్నారు, వంటమనిషిని సాయంత్రం 6 గంటలకు రమ్మని చెప్పండి | సరే, చూద్దాం |
| Bengali (বাংলা) | কাল 4 জন খেতে আসছে, রান্নার লোককে সন্ধ্যা 6টায় আসতে বলো | আচ্ছা, দেখি |
| Gujarati (ગુજરાતી) | કાલે 4 જણ જમવા આવે છે, રસોઈયાને સાંજે 6 વાગ્યે આવવાનું કહો | હા, જોઈશ |
| Malayalam (മലയാളം) | നാളെ 4 പേർ ഭക്ഷണം കഴിക്കാൻ വരുന്നുണ്ട്, പാചകക്കാരിയോട് വൈകിട്ട് 6 മണിക്ക് വരാൻ പറയൂ | ആ, നോക്കാം |
| Punjabi (ਪੰਜਾਬੀ) | ਕੱਲ੍ਹ 4 ਜਣੇ ਖਾਣੇ 'ਤੇ ਆ ਰਹੇ ਹਨ, ਕੁੱਕ ਨੂੰ ਸ਼ਾਮ 6 ਵਜੇ ਆਉਣ ਲਈ ਕਹੋ | ਹਾਂ, ਦੇਖਦੇ ਹਾਂ |
| Odia (ଓଡ଼ିଆ) | କାଲି 4 ଜଣ ଖାଇବାକୁ ଆସୁଛନ୍ତି, ରୋଷେୟାକୁ ସନ୍ଧ୍ୟା 6ଟାରେ ଆସିବାକୁ କୁହ | ହଁ, ଦେଖିବି |

## A photo of the list on your fridge

Many homes already have a handwritten list. Tap **Photo** under the microphone, and GharSet writes it
into a box, next to your photo, for you to check and change. Nothing is planned or called from a photo until you
say so.

A 4 that is read as a 5 sends the cook at the wrong hour, and nobody would notice. So two models that
work in different ways read every photo: Document AI, and Gemma 4 on Sarvam's Token Factory. Plain
code compares every word, because an overlooked "साढ़े" (half past) or a "parso" for a "kal" is just as
wrong. Where they differ, GharSet asks you:

> "लक्ष्मी - 4 बजे, सफाई": is that 4 or 5?

That happened in our own test: Gemma 4 read this 4 as a 5, and Document AI got it right. If only one
of them can read your photo, GharSet says that too.

## It answers in your language too

Ask for dinner in Tamil, and GharSet tells you in Tamil how each call went: a yes, a no, another
time, no clear answer, or nobody picked up. Then it asks about the next step. After "हो, बघते" someone
who spoke Hindi hears:

> सुनीता ने पक्की हां नहीं कही। क्या मैं उन्हें एक बार फिर फोन करूं?
>
> _Sunita didn't give a clear yes. Should I call once more?_

- The same words are big on the screen, for when the sound is off. If your screens are in the other
  language, that is under them.
- If you speak, Dictate tells us the language. If you type, we go by the script and a few common
  words. You can pick another one next to the result, and GharSet keeps it until you reload.
- These are fixed sentences that we wrote, in [results.py](backend/app/results.py), in all 10
  languages and English. Plain code picks one, so no model can make up a result.
- If a helper can come at another time, GharSet asks "Is that OK?", and you can just say "haan,
  chalega". Plain code in [answers.py](backend/app/answers.py) only takes a clear yes, in all 10
  languages and English. "अच्छा" can also mean "oh, I see", so alone it isn't enough. Anything else
  books nobody, and you still have the buttons.
- That works for every offer that is clear. If they may be late, or it isn't clear, only the buttons
  can say yes.
- After "Should I call once more?" or "Should I call Rekha?" a plain "haan" is enough too. That only
  works in the simulation, and never for the first call. A phone that really rings will always need a
  tap, so a TV in the background can't call anyone.

## Run it yourself

You need [Docker](https://docs.docker.com/get-docker/).

```bash
docker compose up --build
```

Open http://localhost:3000 and tap the first sample request. Without a key, the first two sample
requests and the scripted answers work with answers saved from a real run, and are marked "saved
answer". You can hear those stories too, because their voices are saved as well.

To speak or type your own requests and replies, add a [Sarvam API key](https://dashboard.sarvam.ai):

```bash
cp backend/.env.example backend/.env    # then add your key
```

Then play Sunita, and try to get a "confirmed" out of a vague answer.

## One sentence, the whole house

Ask for up to four helpers at once. Every one of them is a call of its own:

- There is no "call everyone" button. One tap is one call, and only one call runs at a time.
- It is a house in the evening, and every real yes switches on that helper's own light: the front
  window for the cook, the side window for the maid, the car for the driver. A vague answer lights
  nothing. When everyone said yes, the festival lights go on.
- Nothing is guessed. If you didn't say when Ramesh should come, GharSet asks you, and he can't be
  called until you fill it in.
- The model has to quote the words that ask for each helper. In early runs it planned all four when
  only one was asked for, so code now drops everyone it can't quote.
- If you say a name that got no plan, or one time for two people, GharSet points it out.

## When is a yes really a yes?

"Haan, dekhti hoon" sounds like a yes. It isn't one. During a call the bricks of the 3D house come
apart. After it the house shows what GharSet understood: each check holds up one part of it. A real
yes puts it back together and lights it up. The numbers are behind "How I checked".

![Four replies and the house for each: unclear, another time, no, and a real yes](docs/answers.jpg)

_Real answers from Sarvam Prism, to replies typed in the app._

It says **confirmed** only when all three checks pass:

| Check | Who checks it | Part of the house |
| --- | --- | --- |
| No contradiction, like "haan aaungi... nahi, gaon jaana hai" | Sarvam Prism | Floor |
| At least 85% sure it is a clear yes, with no "I'll see", "maybe" or "if" | Sarvam Prism and a word list | Walls |
| They said the time back, or offered it themselves in the call before, and it is the right day and time | Sarvam 105B reads it, plain code compares it, Prism has to agree | Roof |

So a bare "haan haan" stays unclear, because no time was said back. A reply that asks
about the time, like "6 baje aa jaogi?", isn't a yes either. GharSet knows it by the question mark, so
a question written down without one can still slip through.

If only the time is missing, you decide: "Sunita said yes, but didn't say the time." You can press
**OK, 6 PM** or call once more. GharSet never accepts such a yes by itself, and an "I'll see" doesn't
get that button at all. If Sunita offered 7 PM herself and then says "yes, I can" to 7 PM, that is
a real yes. But "I'll come, a bit late" never is, not even with the time in it: GharSet knows words like
"late", "der se" and "उशीर" in all 10 languages, and leaves the decision to you.

"Not at 6, I'll come at 7" is partly a no, but only to 6. In Kannada, Prism gave that 62% yes and 35%
no, and just 3% unclear. So for another day or time, the second check looks at how unclear the answer
is. It still books nothing: GharSet asks you first.

Sometimes Prism hears only the no in it. It gave "7 नाही 8 वाजता येते" 80% no. So after a no, GharSet
still looks for another day or time. If "I'll come" stands right after it, you get **OK, at 8 PM**. If it
doesn't, like in "8 baje chalega?", you can call once more to settle it.

**We don't take the model's word for it.** In early runs, Sarvam 105B copied our own "6 baje"
into a bare "haan haan", and once read "8 बजे" as 6. Now it never sees the time we asked for, it
has to quote the words it read, and code drops anything that isn't in the reply. It also overlooked
the time in "ho 6 vajta jamel mala" ("yes, 6 works for me") once. If that happens after a clear yes,
plain code reads the time, but only if it knows every word of the reply and the time is the one we
asked for.

Prism was over 90% sure that "ok, let's see at 6" is a yes in Telugu, Malayalam and other languages.
So [maybe.py](backend/app/maybe.py) knows the common words for "I'll see" in all 10, in both scripts,
and a reply with one of them is never confirmed. A spelling it doesn't know is left to Prism. In
Tamil the same words can also mean "see you at 6". Then GharSet asks once more, because a wrong yes
costs you more than one extra call.

## How accurate is it?

We ran 30 new replies, 3 in each language, through the live site on 27 Dec 2026. They were never
used to tune anything, and we labelled them before any model saw them.

- **No wrong booking.** Of the 22 replies that were not a clear yes to 6 PM, none was confirmed.
- **7 of the 8 real yeses were confirmed.** A Telugu one was left as unclear, as if no time was said.
- **25 of 30 were read exactly as labelled.**

| Reply | We expected | GharSet read |
| --- | --- | --- |
| Marathi: "Tomorrow won't work, I'll come the day after" | another time | no |
| Tamil: "6 won't work, may I come at half past seven?" | another time | no |
| Telugu: "Sure, I'll be there tomorrow evening at 6" | yes | unclear |
| Telugu: "Not tomorrow, I'll come the day after" | another time | unclear |
| Odia: "I can't come before 7" | unclear | no |

In the first two, you would have been offered the backup and not seen the other time. We have changed
how GharSet looks for one since then, with other replies. We did not run these 30 again: we know them
now, so a better number would prove little.

This is one run of a small set. The replies are made up, not from real calls, and native speakers
have not checked them. See the [replies](backend/evals/replies_test.json),
[every answer](backend/evals/results_test.json) and the
[script](backend/scripts/check_accuracy.py).

## How it works

```mermaid
flowchart LR
    you([You]) -- "one sentence" --> plan["A plan for each helper<br/>sarvam-105b"]
    plan -- "you approve one call" --> phone["Call the helper<br/>simulated on the site"]
    phone -- "their reply" --> judge{"Really a yes?<br/>sarvam-prism + sarvam-105b"}
    judge -- "yes" --> done([Sorted])
    judge -- "no" --> ask["Call the backup?"]
    judge -- "unclear, or another time" --> choose["You decide"]
    ask -- "you approve" --> phone
    choose --> phone
    choose --> done
```

| Step | Sarvam service |
| --- | --- |
| Write down what you ask for, with your helpers' names spelled right, and notice your language | Dictate |
| Read a photo of a handwritten list | Document AI, and `gemma4` on Token Factory to check it |
| Turn your sentence into a plan for each helper | `sarvam-105b` |
| Speak as the caller and the helpers in 10 languages, and tell you the result in yours | Bulbul, `bulbul:v4-flash` |
| Write down a spoken reply, and your own spoken yes | Saaras, `saaras:v4` |
| Judge if they really agreed | `sarvam-prism` |
| Read the day and time in the reply | `sarvam-105b` |
| Show what the reply means, in English or Hindi | Mayura, `mayura:v1` |
| Call a real phone, only from your own computer | Voice Agents |
| Ask a helper, before the first real call, if an AI may phone them. Spoken once in Hindi, then dubbed into Marathi and Kannada | Bulbul, and Dubbing in Content Studio |

**How fast it is.** Measured on the live site on 28 Dec: the verdict is there 0.6 to 0.9 seconds after
the reply. What they said, in English or Hindi, follows 2 to 3 seconds later, because the verdict
doesn't wait for the translation. Every voice speaks 10% faster than normal. If a tap on the result
screen gets lost on a weak connection, the app sends it once more by itself. That can never call anyone twice, because each
tap carries the version of the task.

| Where | What |
| --- | --- |
| [backend/app/task.py](backend/app/task.py) | The call flow and the rules about calling people. No model or network code, so every path is tested |
| [backend/app/verdict.py](backend/app/verdict.py) | Is it really a yes? |
| [backend/app/phone.py](backend/app/phone.py) | Real calls, with Sarvam Voice Agents |
| [backend/scripts/dub_ask.py](backend/scripts/dub_ask.py) | Makes the voice message for helpers |
| [backend/app/plan.py](backend/app/plan.py) | One sentence to a plan for each helper |
| [backend/app/photo.py](backend/app/photo.py) | A photo of a list to text, and what you should check |
| [backend/app/results.py](backend/app/results.py) | What you hear after a call, in every language |
| [backend/app/voice.py](backend/app/voice.py) | Who sounds like what, and the saved voices |
| [backend/app/store.py](backend/app/store.py) | Tasks in Postgres, or in memory |
| [web/lib/talk.ts](web/lib/talk.ts) | Every word on the screens, in English and Hindi |
| [web/lib/hindi.ts](web/lib/hindi.ts) | Names, days, times and our own messages in Hindi |
| [web/lib/useHouse.ts](web/lib/useHouse.ts) | Everyone from one request, one open at a time |
| [web/lib/useFlow.ts](web/lib/useFlow.ts) | The calls for one helper, from the plan to "sorted" |
| [web/lib/scene.ts](web/lib/scene.ts) | What the house shows, and when |
| [web/lib/stage.ts](web/lib/stage.ts) | The brick house, in Three.js |

FastAPI, Postgres, Next.js, [Three.js](https://threejs.org) and [Motion](https://motion.dev).

## Rules for calling people

- You approve every call. A backup is never called on its own.
- Only helpers who agreed to calls are called. If one asks us to stop, we stop.
- At most 2 calls per helper for one task, and at most 4 real calls to one helper in a day.
- Real calls only between 8 AM and 10 PM, Indian time.
- The caller says it is an AI and who it is calling for.
- A double tap, a lost connection or a repeated result never places a second call.

## Safety and privacy

- Keys stay on the server. The page in your browser never gets them.
- The app's database login can't create tables, and can't take anyone off the "don't call me
  again" list. The owner's login is only used for setup, and the app refuses to start with it.
- Live requests are limited per visitor and per day. If we can't count, we don't ask Sarvam.
- We don't store visitor addresses, only a keyed code for each one.
- Who comes when on the first screen is only kept in your browser, until the day is over. During a real
  call it also remembers which one that is, so you find it again after a reload. If you pick
  a language for the screens, a cookie remembers it. We set no other cookie.
- With a database, tasks are deleted after 7 days, also those with real calls. If nobody has used the
  app for a while, that happens when it next wakes up. Without a database, they are gone after a
  restart.
- For a real call, your helper's phone number goes to Sarvam. We don't save it with the task or write it
  to a log. Sarvam records the call and keeps its words.
- Only our own scripts run in the page, and other websites can't frame it or send requests to it.
- Voice and translation have their own daily limit in rupees, and photos have one too. After that you
  can still type.
- Nobody can make the app say their own words. It only speaks the lines of the call and
  our own sentences about how it went.
- The microphone opens by itself after the question in a call, and after "Is that OK?". The first
  time, your browser asks if it may. If you say no, you can type or tap, and it doesn't ask by itself
  again until you reload the page. It closes when you stop talking or start typing. If nobody talks,
  nothing is sent. With the sound off it never opens by itself.
- Your browser makes a photo smaller before it is sent. That also removes the place where it was
  taken.
- Requests, replies, recordings and photos are sent to Sarvam. We don't keep recordings or photos.
  Sarvam's Document AI keeps a photo for up to 8 days. Please don't share real phone numbers or
  private things.

## Limits

- The site has one made-up home with four made-up helpers. A real call works for one helper, and only
  from your own computer. So far it has only called our own phone, not a real helper.
- The voice messages in Marathi and Kannada are dubbed by a model. No native speaker has checked them
  yet.
- GharSet can't hang up a real call. If you stop, it tells you to let your helper know yourself. It
  still listens for the answer, so a yes is shown and "don't call me again" counts.
- If GharSet itself is restarted during a real call, it only finds the answer once you open the page
  again, in the same browser.
- The [accuracy numbers](#how-accurate-is-it) come from only 30 made-up replies. The prompts were
  tuned on [18 replies](backend/evals/replies_dev.json) and
  [104 more in 10 languages](backend/evals/replies_languages.json).
- A no with another day or time in it can still be read as a plain no, if it is said in a way we don't
  know. Then GharSet offers the backup and you don't see the other time.
- No native speaker has checked our lines in any of the 10 languages yet, for the calls, the results or
  the Hindi screens. If something sounds odd in yours, please open an issue.
- The screens are only in Hindi and English. The numbers behind "How I checked" only show on the
  English screens.
- Photos were only tried on four lists that we made with handwriting fonts, not on real handwriting
  yet. If both models misread something in the same way, GharSet can't notice, so please check the text.
- A correction that you say below a list doesn't change the list. You get a plan for both times, or
  only for the old one. It is safer to change it in the box.
- Bengali, Gujarati and Punjabi have few voices, so there the caller is a man.

## Changed after people tried it

Other builders in the hackathon tried GharSet and told us what got in their way.

- **Slow after the ringing.** The verdict waited for the translation of the reply, so it came after
  2.1 to 2.5 seconds. Now it comes after 0.6 to 0.9 seconds, and the translation follows 2 to 3 seconds
  later. The phone also rings for a shorter time, and the voices speak a bit faster.
- **Hearing the counter-offer in your own language.** That was already possible, but the choice was at
  the bottom of the page. It is now right below the buttons, as "Hear this in".
- **On a phone** (our own test), a tap could get lost on a weak connection, and the language button
  scrolled away. A lost tap on the result screen is now sent once more, and the top row stays in sight.

## What's next

None of this is built yet.

1. **Your own helpers on the site.** You add them, and each one agrees to calls before the first one.
2. **The morning of the visit.** A reminder of who is coming, and if someone drops out, GharSet
   asks whether to call the backup.

## Connect a database

Without a database, tasks are gone after a restart. Any Postgres works. With
[Neon](https://neon.com):

1. Create a project with only Postgres switched on. From India, Singapore is the closest region.
2. Copy the address with connection pooling **off** into a new file, `backend/.env.owner`:

   ```bash
   DATABASE_OWNER_URL=postgresql://neondb_owner:...
   ```

3. Copy the address with connection pooling **on** into `backend/.env`. In it, change the name to
   `gharset_app` and the password to a new one from `openssl rand -hex 24`:

   ```bash
   DATABASE_URL=postgresql://gharset_app:NEW_PASSWORD@...
   ```

4. Run `docker compose up --build`. It makes the tables and the `gharset_app` login, and says
   "The database is ready."

To use a Postgres on your own computer instead, with nothing to set up:

```bash
docker compose -f compose.yaml -f compose.local-db.yaml up --build
```

## A real call

GharSet can call one real helper, with [Sarvam Voice Agents](https://docs.sarvam.ai). The agent only
asks our question and listens. If that was a real yes is decided by the same checks as on the site.

It works on your own computer only. On Vercel the backend refuses to start with a phone number in its
settings, or with demo mode off.

1. Ask your helper if an AI may call them for you, and tell them that Sarvam records it and
   writes it down. The first page has a voice message for this, in Hindi, Marathi and Kannada. Send
   it, and wait for their yes. GharSet never sends it by itself.
2. In the Voice Agents dashboard, rent a number and make an agent that speaks your helper's language.
   Tell it to listen to the answer, promise nothing, say thank you and end the call. GharSet sends the
   first line itself. Commit a version.
3. [Connect a database](#connect-a-database). Without one, "don't call me again" would be forgotten
   after a restart, so GharSet refuses to make real calls.
4. Fill in the lines under "Real calls" in `backend/.env`. [The example](backend/.env.example) has all
   of them. The organisation and the workspace are in the address of the dashboard, the agent's id is in
   its "..." menu, and the key is under Settings, API Key. The connection id is under Deploy, Phone
   Numbers.
5. Check them. This is free and rings nobody:

   ```bash
   cd backend && uv run python -m scripts.check_phone
   ```

6. Run `docker compose up --build`. The top of the page now says "Real phone calls".

The voice messages are already in [web/public/ask](web/public/ask). To make them again, run
`uv run python -m scripts.dub_ask` in `backend`. It costs about ₹20, and asks you first. It tells you
where the three files are. Turn them into `.m4a` files.

Try it with your own phone number first. If 4 calls a day are too few for that, raise `CALLS_PER_DAY`.
A call costs about ₹4 for every minute that starts, plus GST. The number has its own monthly price. To
go back, set `DEMO_MODE=true`.

## Put it online

[vercel.json](vercel.json) puts both parts in one [Vercel](https://vercel.com) project, in
Singapore. Only the web app gets a public address. The backend can only be reached through it.

1. [Connect a database](#connect-a-database) first.
2. Import the repository in Vercel. Keep the "Services" preset and the root directory as they are.
3. Add `SARVAM_API_KEY` and `DATABASE_URL` as secrets, for Production only. Use the `gharset_app`
   address, never `DATABASE_OWNER_URL`. Leave the system environment variables switched on, as they
   are for a new project. The safety check in the next step needs them.
4. Deploy. If one of them is missing, the backend refuses to start and its log says why.

Vercel also makes a preview of every pull request. It has no key and no database, so it can't spend
credits or touch the real tasks.

## Work on the code

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org) 22 or newer.

```bash
cd backend && uv run uvicorn app.main:app --reload      # http://localhost:8000/docs
cd web && npm install && npm run dev                    # http://localhost:3000
```

Both only accept requests from your own computer. To host the web app without Docker, use
`npm run start:hosted` and set `BACKEND_URL`. Never give the backend a public address of its own.

On any host other than Vercel, also set `VISITOR_HEADER`, so every visitor gets their own limit.
Hosts differ, so [web/.env.example](web/.env.example) lists the common ones. Until you set it,
everyone shares one visitor's limit.

```bash
cd backend && uv run pytest
cd web && npm test
```

Tests never call anyone and never spend credits. Set `TEST_DATABASE_URL` to an empty Postgres on
your own computer to test with that too. To try the real models on the example replies, which
spends a little credit: `uv run python -m scripts.check_live replies`, or `languages Tamil Odia`
instead of `replies`. If you change a line of the sample story, record its voice again with
`uv run python -m scripts.save_clips`.
