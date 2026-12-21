# Ustaad in the car

The car has the best view of its own faults. This part lets it use that view for two people: the driver, who needs one clear instruction, and the mechanic, who should not have to measure again what the car already knows.

## How it fits together

```
 Car signals                 Bridge                  In-car screen            API
 OBD-II adapter      ->  reads only, keeps    ->   /car, asks once    ->  /vehicle/assess
 or KUKSA broker         two minutes in memory     a second               rules + engine
 or Android vehicle                                     |
 API (next step)                                        v
                                              QR code opens the job in /workshop
```

Signal names follow the [COVESA Vehicle Signal Specification](https://github.com/COVESA/vehicle_signal_specification) 6.1. Each rule in [signals.yaml](../api/ustaad/knowledge/signals.yaml) gives a symptom, or answers a check that a mechanic would do by hand.

| The car measures | The mechanic no longer has to |
| --- | --- |
| Battery voltage while driving | test the charging system |
| Battery voltage while cranking | load test the battery |
| Brake pad wear sensor | remove a wheel to look at the pads |
| Highest and lowest cell voltage | read the cell values with a scan tool |

In a simulation of 6000 cars, checks by hand go from 1.94 to 1.72 per car, with about the same accuracy. The gain grows with each signal that the manufacturer adds.

## Rules for the driver

1. **Moving:** one headline and one action, read aloud. The API leaves out causes and details while the speed is above zero, so a screen cannot show them by mistake.
2. **Parked:** details, readings and the QR code.
3. **Advice fits the fault.** A hot engine means stop. A battery that does not charge means keep going to a workshop, because the car may not start again.
4. **Calm by default.** A rule for a value that can jump, such as temperature or voltage, must hold for a set time without a gap in the data before the driver hears anything. A worn brake pad and a stored fault code are shown at once.
5. **No data is not good news.** If the link to the car is lost, the screen says so. A car that sends no speed counts as moving.

## Try it

Without a car: open `/car` and pick a demo under "Signals from".

With an ELM327 adapter in the OBD-II port:

```bash
cd bridge && uv run ustaad-bridge obd --port /dev/ttyUSB0
```

A WiFi adapter uses an address such as `socket://192.168.0.10:35000`. With a KUKSA data broker:

```bash
cd bridge && uv run ustaad-bridge kuksa --host 127.0.0.1 --port 55555
```

Then pick "Real car through the bridge" on the screen. Add `--record drive.jsonl` to keep a drive, and `replay drive.jsonl` to play it again. Use a parked car, or let a passenger watch the screen.

## Three ways into a Renault

| Step | Car | What is needed | State |
| --- | --- | --- | --- |
| 1. Adapter | Any petrol car with OBD-II, so also Kwid, Triber and Kiger | An ELM327 adapter and a phone or tablet | Built. Tested with an emulator, not yet in a real car |
| 2. Data broker | Development cars and software-defined vehicle test benches | Access to a KUKSA broker, or a small adapter to Renault's own signal service | Built. Tested with a real broker and VSS 6.1 |
| 3. Built-in app | Cars with openR Link and Google built-in, such as the 2026 Duster ([Renault India](https://www.renault.co.in/cars/renault-duster/connectivity.html)) | Renault as partner, see below | Not built |

Step 3 needs Renault for two reasons. Google allows only some app types on the screen while the car moves, such as navigation, media and weather; general apps work only when parked ([Google car app quality](https://developer.android.com/docs/quality-guidelines/car-app-quality)). And the manufacturer controls which apps may read vehicle properties ([Android vehicle properties](https://source.android.com/docs/automotive/vhal/special-properties)). So the warning while driving belongs in Renault's own system app, with Ustaad as the service behind it. The parked screen can be a normal app. The API is the same for both.

ISO 17978 (SOVD), the new standard for diagnostics over a web-style interface, was published in 2026 ([ISO](https://www.iso.org/standard/86587.html)). A source for it would fit next to OBD and KUKSA in the bridge.

## Privacy and safety

- The bridge only reads. It never clears codes and never writes to the car.
- It listens on the same machine only, and answers only the web address it was started with.
- The API receives signals, the car variant and the language. It gets no vehicle number, name or position, and it does not store the signals.
- The QR code holds the variant, symptoms, codes and measured checks. It names no person.

## Before use on the road

- Set the limits in `signals.yaml` for each variant with the manufacturer. The current values are general engineering values.
- Test with real cars, including false alarms over long drives.
- Run a driver distraction study for the spoken alerts.
- Run the rules on the car itself, so that alerts work without a network. The rule code is small and has no state, which makes that move simple.
