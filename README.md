# Ustaad

A voice-first repair copilot for car mechanics in India. The mechanic says what is wrong in their own language. Ustaad asks one check at a time, finds the fault, and reads out the repair steps. Repairs that hold teach the graph, and the manufacturer sees which faults are rising.

Built for RENNOVERSITY 2026-27. Student prototype, not a Renault product.

| The mechanic gets one check at a time | and the repair steps |
| --- | --- |
| <img src="docs/images/check.png" width="300" alt="Phone screen in Hindi: check the hoses from turbo to intercooler, with the answers yes, no and cannot check"> | <img src="docs/images/repair.png" width="300" alt="Phone screen with numbered repair steps in Hindi and English"> |

The driver sees one headline and one action. Details appear when the car stands still:

<img src="docs/images/car.png" width="640" alt="In-car screen: the battery is not charging. Turn off the AC and drive straight to a workshop">

The manufacturer sees which fault is rising and can answer with a notice or a recall (demo data):

<img src="docs/images/console.png" width="640" alt="Field console: leaking turbo hose on the Kiger, 22 cases in the last 4 weeks where 0.2 were expected">

- [Research](docs/research.md): the hackathon, past winners, Renault in India, partners, market
- [Product plan](docs/product-plan.md): users, architecture, pilot, business model
- [Evidence](docs/evidence.md): the test on real complaints, with its limits
- [In the car](docs/in-car.md): signals, the bridge, driver rules, the way into a Renault
- [Ideas](docs/ideas.md): what to build next, ranked, and what was left out

## Run it

With Docker:

```bash
docker compose up --build
```

Open http://localhost:3000. Without Docker, use two terminals:

```bash
cd api && uv run uvicorn ustaad.main:app --port 8000
```

```bash
cd web && pnpm install && pnpm dev
```

| Page | For |
| --- | --- |
| `/workshop` | the mechanic |
| `/car` | the driver, on the dashboard display |
| `/owner` | the car owner |
| `/passport/…` | the service record of one car, for the owner and the next buyer |
| `/booking/…` | the owner, to see if the part is ready |
| `/fleet` | a person who looks after several cars. The example board works without a car |
| `/practice` | a mechanic who wants to train on virtual cars |
| `/skills/…` | the skill record of one mechanic, for that person only |
| `/console` | the manufacturer |

No keys are needed. Without them the app uses an in-memory graph, a built-in symptom matcher (English, Hindi, Tamil) and the browser's own speech.

## Without a network

Open `/workshop` once with a network. After that the app opens and diagnoses without one, in English, Hindi and Tamil. Jobs that are closed offline wait on the phone and are sent when the network is back and the workshop is signed in. Voice, bookings, the in-car screen and the console need a network.

Offline use needs `https` or `localhost`, and a production build (`docker compose up` or `pnpm build && pnpm start`).

The browser runs its own copy of the engine. After a change to the engine, the matcher or the seed, run this, or the tests fail:

```bash
cd api && uv run python -m ustaad.offline
```

## Add keys

Copy `.env.example` to `.env` and fill in what you have.

| Key | What it adds |
| --- | --- |
| `NEO4J_*` | A graph that keeps its data. The seed loads on the first start |
| `ANTHROPIC_API_KEY` | Understands free speech in any language; translation |
| `MUSE_API_KEY` | Second choice if Claude is not available |
| `SARVAM_API_KEY` | Speech recognition, speech output and translation in Indian languages |
| `GNANI_API_KEY` | Second choice for speech recognition |
| `PROXY_HOPS`, `PAID_CALLS_PER_HOUR` | Limits per person, and a ceiling for paid calls. Above it the built-in matcher answers |
| `WORKSHOP_CODES`, `BRAND_CODE`, `SECRET_KEY` | Real sign-in codes for workshops and the manufacturer instead of the demo code. The console is then private |

Hindi and Tamil repair steps are included. Store them in the other languages you need. This runs once and the result can be corrected by hand:

```bash
cd api && uv run python -m ustaad.translate_seed te kn ml
```

## How it decides

The graph decides and the language model only talks. Claude maps words to symptoms that exist in the graph. A deterministic engine ranks the faults, picks the check with the most information per minute, and needs at least one physical check to agree before it names a fault. If it stays unsure after eight checks, it hands over to a person with the full job card. High voltage steps stay locked on the server until each safety point is confirmed. A phone without a network does not hold them and says so.

### On real complaints

[7931 complaints](docs/evidence.md) that car owners sent to the US road safety agency name the vehicle system at fault. From the words alone, with no key and no network model, Ustaad has to look at the right system. The words were tuned on seven models and tested on seven others:

| 4304 complaints about cars that were not used for tuning | Ustaad | Trained word classifier |
| --- | --- | --- |
| Right system first | 80% | 60% |
| The same, as an average over seven systems | 70% | 43% |
| Quiet when the fault is outside its graph | 91% | cannot stay quiet |

Ustaad understood 56% of these complaints and compares only on those. For the rest it asks. The texts are American English, so this is no proof for Indian languages or Renault cars.

```bash
cd api && uv run python -m ustaad.realworld
```

### On simulated cars

```bash
cd api && uv run python -m ustaad.evaluate
```

On 6000 simulated cars: 89% right fault, 2% wrong, 9% sent to the hotline. A mechanic does 1.94 checks per car, or 1.72 when the car sends its signals. The cars are simulated from the same graph and have one fault each, so this tests the logic and not accuracy on real cars.

### Safety

Four rules keep this safe:

- **A second danger stays visible.** If the found fault does not explain a sign such as a soft brake pedal, Ustaad says so in red and makes it the next job on the same car.
- **The engine stays off when it must.** After deep water or with an oil warning, checks that run the engine wait until the air filter or the dipstick is seen.
- **Learning never lowers a warning.** Closed jobs change which fault is likely. They can raise the urgency for a driver, never lower it.
- **Only repairs that hold teach.** If a car comes back within 30 days with a sign that the repaired fault explains, the first job does not count as fixed and the graph does not learn from it.

## What is real and what is not

- Fault codes follow the public OBD-II standard. Symptoms, checks and repair steps are general automotive knowledge, not Renault service data. They need a review by a qualified technician before anyone uses them on a car.
- The noise check was tested with computer-made sounds only, not with recordings of real cars. Expect to tune its limits in a workshop.
- The limits for car signals are general engineering values. The bridge was tested with an OBD-II emulator and a KUKSA broker, not in a real car.
- The app stores the first names of mechanics who agree to a skill record. Tell them what is stored, and follow the data protection law of India before real use.
- Recalls are a demo and not a legal recall process. They name a model and build months. A real one needs the chassis numbers from the manufacturer and the rules of the authorities.
- Anyone with the address of a fleet board can see and change it. A real service needs accounts for fleets.
- Workshops book no real parts. "Part is ready" is a button that a person presses, and there is no link to a stock system yet.
- Job history in the console is synthetic. One cluster is planted to show how the radar works. On real owner complaints the radar did no better than chance: it found 1 of 44 recalls early. [The reasons](docs/evidence.md#the-fault-radar-on-real-history-not-proven) are in the evidence.
- Prices are illustrative.
- All repair text is stored in Hindi and Tamil, so both work without a key. Tests check that numbers and warnings survive, but a native-speaking technician still has to review the wording before field use.
- Without `WORKSHOP_CODES` every workshop accepts the demo code 1234. Set long codes, a `BRAND_CODE` and a `SECRET_KEY` before others can reach the app, because closed jobs change what the graph learns.

## Layout

```
api/ustaad/knowledge   seed graph (YAML)
api/ustaad/store       Neo4j and in-memory stores
api/ustaad/engine.py   diagnosis
api/ustaad/signals.py  car signals to evidence
api/ustaad/passport.py service record of one car
api/ustaad/comebacks.py repairs that did not hold
api/ustaad/recalls.py  recalls that are still open on a car
api/ustaad/fleet.py    state of the cars of a fleet
api/ustaad/skills.py   skill record of one mechanic
api/ustaad/auth.py     workshop sign-in
api/ustaad/insights.py emerging-fault radar
api/ustaad/language.py understanding and translation
api/ustaad/realworld.py test on real complaints
api/ustaad/backtest.py  the radar on real history
api/ustaad/voice.py    speech
bridge/                reads a car (OBD-II, KUKSA) for the in-car screen
web/                   Next.js app
```

Tests:

```bash
cd api && uv run pytest
```

```bash
cd web && pnpm test
```

Browser tests start their own containers on other ports, with their own data, and remove them afterwards. They need Docker and Chrome:

```bash
cd web && pnpm e2e
```
