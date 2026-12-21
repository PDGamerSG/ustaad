# Evidence

Most student prototypes are tested on data that their own authors made. The simulation in `ustaad.evaluate` is such a test: it shows that the logic is sound, not that it knows cars. This page describes a test on text that was written by car owners who have never heard of Ustaad.

## The question

A person says in their own words what is wrong. Does Ustaad look at the right part of the car first? And does it stay quiet when the problem is outside its graph?

## The data

The US road safety agency NHTSA publishes complaints of car owners through a [public API](https://www.nhtsa.gov/nhtsa-datasets-and-apis). Each complaint has a free text and the vehicle system that is filed with it. We use

- small cars and small SUVs, built 2014 to 2022,
- only complaints with one system, because the others have no single right answer,
- 12 names of vehicle systems, joined into seven areas: engine, gearbox, electrical, brakes, steering, suspension, wheels,
- complaints about airbags, seat belts, doors or lane keeping as "outside the graph". The right answer there is no answer.

The name of the system can appear in the text when an official has added a recall number. That part is removed. The texts are not in this repository. The command downloads them.

## Tuning cars and test cars

| | Models | Complaints |
| --- | --- | --- |
| Tuning | Nissan Versa, Nissan Sentra, Kia Rio, Honda Fit, Ford Fiesta, Chevrolet Spark, Hyundai Accent | 3627 |
| Test | Nissan Kicks, Nissan Rogue, Mitsubishi Mirage, Hyundai Venue, Toyota Yaris, Chevrolet Trax, Ford EcoSport | 4304 |

New words were chosen by reading complaints about the tuning cars only.

## What the first run showed

The first run was bad, and that was useful:

- The graph had no automatic gearbox, although Renault sells the Kwid, Triber and Kiger with one. All 259 gearbox complaints that it understood went to the wrong place.
- It had no steering faults, no dead instrument display and no key that is not found.
- "No check engine light" counted as a check engine light.
- "Failure mileage 48,000" counted as poor fuel economy.

So the graph got ten more faults, the matcher learned to read "no" and "not", and phrases may now have words in between ("brakes did suddenly not work").

## Result on the test cars

| | First run | Now | Trained word classifier |
| --- | --- | --- | --- |
| Words understood | 50% | 56% | every text |
| Right system first | 70% | **80%** (95% range 78 to 81) | 60% |
| Right system in the first two | 76% | **94%** | |
| Average over the seven systems | 38% | **70%** | 43% |
| Quiet when outside the graph | 83% | **91%** | never |

The classifier is a naive Bayes model on words. It learned from the tuning cars. It is compared on the complaints that Ustaad understood. Always naming the usual system of the tuning cars gives 20%.

| System | Right first | Of understood |
| --- | --- | --- |
| Engine | 95% | 1096 |
| Wheels | 86% | 21 |
| Suspension | 83% | 59 |
| Brakes | 74% | 86 |
| Steering | 63% | 54 |
| Gearbox | 45% | 346 |
| Electrical | 41% | 109 |

Gearbox and electrical are weak for a reason: "it hesitates" and "it does not start" fit the engine as well. Words alone cannot settle that. This is why Ustaad asks for a check before it names a fault.

## Limits

- **The classifier wins at home.** On the tuning cars it is right in 87% of cases and Ustaad in 69%. With thousands of labelled complaints about the same models, learning from data is better. Ustaad needs no such data, and holds up better on models it has not seen.
- **44% of the test complaints were not understood** by the built-in matcher. Many hold no symptom, only a recall number or a letter to the maker. In the app the mechanic then picks a symptom from the list. A language model reads more, but was not part of this test.
- We saw the scores per system of the first run on the test cars before we added faults. The gaps were the same on the tuning cars, but the test cars were not fully unseen.
- The filed system is the choice of the owner or the agency, not of a mechanic. Some are wrong.
- The texts are American English. This says nothing about Hindi, Tamil, workshop noise or Renault cars.
- It tests the first step only, not the final fault. That needs mechanics and cars.

## Run it again

```bash
cd api && uv run python -m ustaad.realworld
```

The first run downloads about 13 MB.

## The fault radar on real history: not proven

The console warns the manufacturer when a fault rises on one model. In the demo it finds a cluster that we planted. We also replayed it on real history: 13,143 dated complaints about the same 14 models, one week at a time, with the same limits. A recall counts as found if the radar raised an alarm for that model and vehicle system in the year before. The rules were fixed before the first run.

**It found 1 of 44 recalls. Chance alone gives 0.5, so this proves nothing.**

- The one hit: an alarm for the engine of the Ford EcoSport on 1 October 2023. The recall for its oil pump followed on 22 December 2023. One case can be luck.
- The radar was quiet: 8 alarms in ten years over 14 models. A person can look at that few.
- Two of the other alarms came shortly after a recall, when owners heard about it.

Why so few? These models get about two complaints per week and model, and the radar needs at least five in four weeks for one system. It looks for a sudden rise, while many faults grow over years. And many recalls start in a test at the maker, before any owner writes. A network of workshops closes far more jobs than owners write complaints, but we cannot show that it is enough until there is such data.

```bash
cd api && uv run python -m ustaad.backtest
```

## The test that is still missing

Eight to ten mechanics, two cars and six planted faults. Half of the jobs with Ustaad and half without. Measure the time to the right fault, wrong parts and checks. No software test can replace this one.
