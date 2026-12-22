# Ustaad: product plan

**One line:** a voice-first repair copilot that lets any mechanic in India diagnose a car in their own language, and turns every repair into field data for the manufacturer.

Background and sources are in [research.md](research.md).

## 1. Problem

A Renault owner in a small town reports "the car jerks when I accelerate". The technician has a phone, a basic scan tool and a manual written in English. They swap the part they suspect. If it is the wrong part, the car comes back, the owner loses trust, and under a 7-year service promise Renault pays for the second visit.

Three facts make this worse each year:

1. Cars are getting harder to diagnose: turbo petrol engines, hybrids, then EVs. Fewer than 1% of India's 5 million mechanics hold a high-voltage certification.
2. Renault is growing its network toward 500 showrooms and already has more than 250 mobile workshop locations, far from any expert.
3. After warranty, many owners move to independent garages. Renault then loses the parts sale and stops learning how its cars fail.

## 2. Users

| User | What they need | What Ustaad gives them |
| --- | --- | --- |
| Technician (dealer, Workshop on Wheels, independent garage) | The right fault, fast, in a language they speak, hands-free | A spoken conversation that asks which check to run next and reads out the repair steps |
| Car owner | To know if the car is safe to drive, what is wrong and what it should cost | A helpline that triages the problem in their language and explains the repair afterwards |
| Manufacturer (aftersales, quality, parts) | Fewer repeat repairs, fewer hotline calls, early sight of new faults | A console with first-time-fix rate, emerging fault clusters by model and region, and parts demand |

## 3. How it works

1. The technician picks the car (model and variant) and describes the complaint by voice, in any supported Indian language. Fault codes are added from a scan tool or typed in.
2. Speech becomes text (Sarvam, with Gnani and the browser as fallbacks). A language model maps the words to symptom nodes in the knowledge graph. It does not diagnose.
3. The diagnosis engine ranks fault modes from the graph: prior probability from past cases on that variant, multiplied by how strongly each reported symptom and code points to each fault.
4. The engine picks the check that would split the remaining candidates best (highest expected information gain) and asks it aloud: "Is there white smoke at start-up?" The technician answers. Ranking updates. This repeats until one fault is clear.
5. Ustaad reads out the repair procedure from the graph: steps, tools, labour time, the genuine part, and a remanufactured alternative with its price. For high-voltage work it will not show the steps until the isolation checks are confirmed.
6. The technician closes the job as fixed or not fixed. The case is written to the graph. Priors shift, unless the car comes back within 30 days with the same trouble: then the repair did not hold and it does not count. The next technician with the same car gets a better answer.
7. Across thousands of cases, the console shows the manufacturer which faults are rising on a given model, and in which region. This works on the planted demo data. On real complaints it is [not proven yet](evidence.md#the-fault-radar-on-real-history-not-proven).

### Design rule: the graph decides, the language model talks

Repair steps come only from the graph. The language model translates, phrases questions and explains. If the graph holds no procedure for a fault, Ustaad says so and hands over to the hotline with the full case attached. This keeps the system auditable, which a manufacturer needs before it will let software guide a repair.

## 4. What is in the product

### Technician copilot (phone-first web app)

- Vehicle picker and voice or text complaint in 11 languages
- Fault code entry by voice, text or list. A connected car sends its codes by itself
- Ranked hypotheses with the evidence for each
- Guided checks chosen by information gain
- Repair procedure, tools, labour time, parts (new and remanufactured)
- High-voltage safety gate for EV and hybrid work
- Job close-out that feeds the graph
- Hand-over to hotline with the case attached

- Works without a network after the first visit, for mobile workshops in places with a weak signal. Closed jobs are sent later

### In the car

- Watches standard car signals and warns the driver with one headline and one action
- Answers checks by itself, so that the mechanic has fewer to do
- QR code that opens the job in a workshop with everything known so far
- Details in [in-car.md](in-car.md)

### Owner helpline

- Describe the problem in your language, by voice or text
- Safe to drive or not, likely causes in plain words, cost range
- Hand-over to a workshop with the pre-diagnosis attached
- Plain-language repair summary after the job

### Noise check

- The phone listens for five seconds and names the type of noise: a steady tone, a hum, a knock, a hiss or a grind. Then it asks when the noise is heard, because the same tone means brakes when braking and a leak when accelerating
- The result is one symptom. It never names a fault by itself, and a physical check must still confirm the fault
- If the noise is not clear, the app says so
- The sound is not stored and not sent

### Recalls

- The manufacturer starts a recall from a rising fault: the model, how soon, the message and, if needed, the months in which the cars were built
- It reaches the in-car screen, the owner page, the service passport, the fleet board and the workshop. While driving, only "do not drive this car" is shown, and only if it is for every car of the model
- The workshop records the work in the service passport. The console shows how many known cars are done
- Recall work is kept apart from the jobs. It is preventive, so it must not teach the engine that the fault is common or raise an alarm on the radar
- Ustaad stores no chassis number. The person with the car compares the build month with the registration certificate

### Fleet board

- Each car of a fleet reports its own problems from the in-car screen. The board shows first which car must stop
- One tap sends the car to a workshop, with the symptoms, the codes and the checks that the car has measured. The workshop can have the part ready
- A problem stays on the board until a workshop confirms the repair, or the fleet marks it as repaired. A car that has not reported for three days does not count as healthy
- The fleet does not get speed, place, driving style or the name of a driver. The driver sees on the screen who gets the data and can stop it

### Skill record and practice

- Each confirmed repair can count for the mechanic who did it. The record shows repairs by system and which faults are still new
- It belongs to the mechanic: the workshop sees names only, the record moves to a new workshop, and the mechanic can delete it. No score and no ranking
- Practice on virtual cars: one hidden fault, four checks to choose from, and feedback on which check tells most. Works without a network. Virtual cars do not count for the record
- Neither is a certificate. High voltage work still needs the official one

### Service passport

- Every closed job goes into the record of that car, across workshops
- The owner gets it as a QR code. It holds no name and no number plate
- It warns a buyer about an odometer that went back and faults that were never fixed
- Only signed-in workshops can add to it

### Cars on the way

- The owner or the car tells a workshop that it is coming and gets a short code
- The workshop sees the likely fault, the parts and whether high voltage skills are needed
- The owner sees when the part is ready

### Manufacturer console

- First-time-fix rate, time to diagnosis, hotline hand-overs
- Emerging fault radar: clusters that are growing faster than the baseline
- Notices: one line from the manufacturer that every mechanic sees when that fault is likely on that car, with first-time-fix numbers before and after. A notice never changes the ranking
- Parts demand by region
- Knowledge graph explorer

### Platform

- Neo4j knowledge graph: models, variants, systems, components, symptoms, fault codes, fault modes, checks, procedures, parts, cases
- Diagnosis engine (deterministic, tested)
- Language layer with provider failover: Claude for understanding, with Meta Muse as second choice; Sarvam for speech and translation; Gnani as the second speech provider; browser speech as the last fallback
- Runs with no API keys in an offline mode, so the demo cannot fail on a network call

## 5. Architecture

```
 Phone / browser (Next.js)
   technician copilot | owner helpline | manufacturer console
            |
            v
 API (FastAPI)
   /understand  words to symptoms
   /diagnose    ranked faults, next check
   /repair      steps, parts, safety gate
   /cases       close a job, teach the graph
   /triage      owner helpline
   /insights    console metrics
   /voice       speech in, speech out
            |
   +--------+-----------+----------------+
   |                    |                |
 Diagnosis engine   Language layer    Voice layer
 (ranking, next     (Claude; offline  (Sarvam, Gnani,
  best check)        fallback)         browser fallback)
   |
   v
 Neo4j knowledge graph  <- seed data, closed cases
```

### Graph model

```
(Model)-[:HAS_VARIANT]->(Variant)
(System)-[:HAS_COMPONENT]->(Component)
(Symptom)-[:INDICATES {p}]->(Fault)
(FaultCode)-[:INDICATES {p}]->(Fault)
(Fault)-[:AFFECTS]->(Component)
(Fault)-[:OCCURS_IN]->(Variant)
(Fault)-[:CONFIRMED_BY {p_yes}]->(Check)
(Fault)-[:FIXED_BY]->(Procedure)-[:REQUIRES]->(Part)
(Case)-[:ON]->(Variant), (Case)-[:REPORTED]->(Symptom), (Case)-[:LOGGED]->(FaultCode)
(Case)-[:RESOLVED_AS]->(Fault), (Case)-[:AT]->(Workshop)-[:IN]->(Region)
```

### Data honesty

The seed graph uses the public OBD-II fault code standard and general automotive engineering knowledge for the petrol, turbo petrol and EV systems found in cars of this class. It is not Renault service data. Case history in the demo is synthetic and labelled as such. In a pilot, Renault's own service information and warranty records replace the seed.

## 6. Why Renault can use it

- **Problem owner:** Renault India aftersales, with RNTBCI aftersales engineering.
- **Pilot:** 20 Workshop on Wheels units in Tamil Nadu for 12 weeks, in Tamil and English, on Kiger and Triber.
- **Measures:** first-time-fix rate, minutes to diagnosis, hotline calls per 100 jobs (Renault's own French tool targets a 10% cut), genuine parts ordered per job.
- **Fit with what exists:** fault codes arrive through the standard interface the current diagnosis tool uses. Ustaad adds the reasoning and the language. It can sit on top of Diag Predict when that reaches India.
- **Low cost to try:** software only, runs on phones technicians already carry.

## 7. Impact

- **Owners:** fewer repeat visits, honest explanation in their language, lower cost of ownership.
- **Mechanics:** a path from apprentice knowledge to documented skill, and a safe way into EV work.
- **Renault:** lower warranty cost, parts revenue retained after warranty, and a field data loop that reaches independent garages.
- **Environment:** a remanufactured part is offered on every eligible repair; right-first-time repairs avoid scrapping good parts.

## 8. Business model beyond the hackathon

- **Manufacturers:** yearly fee per workshop, plus the console. Start with Renault; the graph model is brand-neutral, so Nissan and others can be added as separate graphs.
- **Independent garages:** free copilot. Revenue comes from a margin on genuine and remanufactured parts ordered through it.
- **Insurers and fleet operators:** repair verification and downtime prediction, later.
- **Why it scales:** each new language is one translation run and a review by a native speaker, each new brand is a new graph, and each closed job makes the product better. Markets with the same pattern (many informal mechanics, many languages) include Indonesia, Brazil and much of Africa.

## 9. Build plan

Each step lands as its own pull request.

1. Research and product plan (these documents)
2. Graph schema, seed knowledge and loader
3. Diagnosis engine and session API, with tests
4. Language and voice layer with provider failover and offline mode
5. Technician copilot interface
6. Owner helpline and manufacturer console
7. Continuous integration, container setup, run instructions

## 10. Risks

| Risk | Answer |
| --- | --- |
| Wrong advice on a safety-critical repair | Steps come only from the graph; safety gate for high-voltage work; hand-over to hotline when confidence is low |
| Seed data is not manufacturer data | Stated openly; tested on 4304 real complaints; the pilot replaces it; the engine does not change |
| Speech recognition fails in a noisy workshop | Three speech providers in a chain; text entry always available; checks are yes or no questions |
| Technicians do not adopt it | Voice-first and hands-free; shorter jobs mean more jobs per day |
| Manufacturer data confidentiality | One graph per manufacturer; no cross-brand sharing |
