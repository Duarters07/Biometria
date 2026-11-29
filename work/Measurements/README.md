# Measurements

Data from the acquisition tests on real sensors (Report 2, Section 3). Tools and protocol are in `work/Acquisition/`.

## Contents

| Path | What | In git |
|---|---|---|
| `palm_rd920/log_timed.csv` | Timed attempts: room light (`free`) and dark, 12 lux (`dim`), 10 each | yes |
| `palm_rd920/log_room_untimed_1.csv` | Room light, timer started with the hand already in place: failure rate only | yes |
| `palm_rd920/log_room_untimed_2.csv` | Same (labelled `guided`, done without a physical guide) | yes |
| `palm_rd920/summary.md` | `python3 work/Acquisition/acq_logger.py summary --log work/Measurements/palm_rd920/log_timed.csv` | yes |
| `images/` | NIR palm images (BMP, 480 x 640) and raw copies of each session | **no** (`.gitignore`) |

## Pilot (2026-11-25)

- Sensor: Rakinda RD920, captured on Ubuntu with `work/Acquisition/rd920_capture.py`.
- One volunteer from the group, both hands. Codes P01 to P04 in the logs are all the same person.
- Timed attempts start 1 m from the reader, hands down; the timer stops at the first frame that passes the quality gate.

| Condition | Attempts | Mean time | Worst | Failures |
|---|---|---|---|---|
| Room light | 10 | 1.66 s | 3.25 s | 0 (1 in the 20 untimed) |
| Dark, 12 lux | 10 | 2.08 s | 3.19 s | 0 |

## Images

Images of real people never go into git (GDPR, consent form). Keep them only in `images/`, and delete them at the end of the project.
