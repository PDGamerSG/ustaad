# What else belongs in Ustaad

Ideas are ranked by three questions. Does it use what Ustaad already knows? Does Renault have a reason to pay for it? Can a student team build it before Demo Day? Sources were read as search summaries, so open a link before quoting it.

## Built

| Idea | Why |
| --- | --- |
| The car answers its own checks | The car's data shortens the mechanic's work. Others read live car data too ([research](research.md#4-the-market-gap)). The new part is the full chain from the car to the workshop to the manufacturer |
| In-car alert with one action | Mahindra and Tesla already sell in-car assistants in India ([Autocar India](https://www.autocarindia.com/car-news/all-mahindra-born-evs-to-get-google-gemini-by-january-2027-440590)). Those talk. Ustaad diagnoses and hands over to a workshop |
| Monsoon case: water in the engine | Monsoon claim size rose about 33% between 2023 and 2025, and about 80% of owners have no engine cover ([The Hans India](https://thehansindia.com/business/rain-risk-repair-33-surge-in-claims-80-lack-engine-cover-non-metros-hit-hard-995773)). Restarting a wet engine causes the damage, so "do not start" at the right moment saves a car |
| Tap the warning light | Works without reading, talking or a network key |
| Service passport | About 6 million used cars were sold in India in FY26, nearly 80% of them in the unorganised market, and trust is named as a main problem ([Autocar Professional](https://www.autocarpro.in/news/india-used-car-market-to-hit-$70-bn-by-fy31-redseer-report-132625)). The record shows an odometer that went back and faults that were never fixed. It gives independent garages a reason to close jobs in Ustaad |
| Parts ready on arrival | The car or the owner tells a workshop what is coming. The workshop sees the likely fault and part, and the owner sees when the part is ready. Shorter waits, and the order goes to a genuine part |
| Notices from the manufacturer | The radar showed a rising fault, but nobody could act on it. Now the manufacturer tells every mechanic what to look at, and sees if repairs get better |
| Work without a network | More than 250 of Renault India's service points are mobile workshops, often far from a good signal |
| Skill record and practice | India has fewer than 45,000 certified high-voltage technicians against a target of 200,000 by 2027 ([Marqstats](https://marqstats.com/insights/india-high-voltage-technician-shortage-asdc/)). Mechanics can show what they have repaired and train on faults that they have not met yet. The next step is to ask the skills council if such a record can count toward training |
| Noise check | Many complaints are noises that are hard to describe. The phone names the type of noise and asks when it is heard, and that gives the engine one symptom. The sound stays on the phone |
| Fleet board | A cab or delivery fleet loses money on each car that stands still. The board shows which car must stop and sends it to a workshop with what the car has measured. It is also a way to earn: a price per car and month |
| Recalls | A rising fault becomes work on the right cars. The manufacturer names the model and the build months, and then sees how many known cars are done. A buyer of a used car sees a recall that was never done |

## Build next

1. **Noise matching against recordings.** The phone already names the type of a noise. Renault matches noises against recordings in France and plans an in-car noise recorder ([Journal de l'Automobile](https://journalauto.com/constructeurs/pour-ses-diagnostics-renault-a-lia-fine/)). With those recordings Ustaad could tell two similar noises apart.
2. **Photo of the dashboard or the part.** A vision model reads the warning lights, or checks if a hose is split. Same rule as for speech: it may only pick symptoms and answers that exist in the graph.

## Good, but later

3. **Genuine part check.** Scan the code on the box before fitting. Estimates of fake parts range from 36% in 2012 to about 5% in 2016 and disagree with each other, so find a current number first.
4. **Learning across brands without sharing data.** Each manufacturer keeps its own graph and shares only how the engine is tuned.

## Looked at and left out

- **A general in-car chat assistant.** Crowded, and not where Ustaad is strong.
- **Driver scoring for insurers.** Uses the same signals, but it turns a helper into a monitor. It would cost the trust of drivers.
- **Remote engine stop.** Safety risk, and nobody asked for it.
