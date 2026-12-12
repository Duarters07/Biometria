# Acquisition Guide: Palm Vein (RD920) and Iris (IriShield MK 2120U)

Step-by-step guide to collect the real-sensor samples for Report 2, Section 3, on a Windows 10 laptop.

The test answers three questions that the public datasets cannot:

| Question | Requirement | Where it goes in Report 2 |
|---|---|---|
| How long does a real capture take? | Suite < 2 s | `tab:acq`, `tab:check` (Time) |
| How often does a capture fail (FTA)? | FTA adds to the FRR | `tab:acq` |
| Does it still work at 50 lux, with glasses, with a wet hand? | Vault at 50 lux, C-05 | `tab:acq`, `tab:check` (50 lux) |

It does **not** measure FMR/FAR: 10 persons give 45 impostor pairs. Error rates come from the public datasets.

---

## 1. Equipment

### 1.1 Palm vein: Rakinda RD920

Source: https://rakindaiot.com/product/palm_vein_authentication_system/ (product page, no datasheet).

| Item | Value |
|---|---|
| Model | Rakinda RD920 palm vein module |
| Capture | **Contactless**, 5-15 cm from the reader |
| Illumination | Own NIR LEDs, **850 nm** |
| Image | 960 x 720 |
| Pose tolerance | Rotation +/-20 deg, tilt +/-20 deg |
| Interface | JST-1.25 4-pin and FPC-1.0 7-pin connectors ("USB or serial") |
| Power | 4.8-6.3 V, < 150 mA (peak < 700 mA) |
| Matching | On board, 1:1 and 1:N, up to 10 000 palms |
| Vendor claims | FAR <= 0.0001 %, FRR <= 0.01 %, recognition < 500 ms (no protocol given) |
| Anti-spoofing | ToF (depth) sensor + IR, no detail |
| Environment | -15 to 55 C, 20-80 % humidity, indoor / semi-outdoor |
| OS | Windows, Linux, Android (Windows 10 not named) |

**Unknown, check before the test day (section 2.1):** the software you use, whether it shows and saves the raw NIR image, and how the module connects to the laptop.

### 1.2 Iris: IriTech IriShield-USB MK 2120U

Sources: https://store.fulcrumbiometrics.co.uk/products/irishield-usb-mk-2120u-iris-scanner and https://iritech.com/irishield-series/.

| Item | Value |
|---|---|
| Model | IriTech IriShield-USB MK 2120U |
| Capture | **Monocular** (one eye at a time), auto capture |
| Distance | 4.7-5.3 cm from the sensor (optimal 5 cm, depth of field 6 mm) |
| Illumination | Own infrared LED (wavelength not stated) |
| Image | 640 x 480, 8-bit grey, ISO/IEC 19794-6 (K1, K2, K3, K7) |
| Resolution | >= 16 pixels/mm |
| Eye safety | IEC 62471 |
| Interface / power | USB 2.0, bus powered, 5 V, max 250 mA |
| Size | 51.2 x 92.6 x 15.1 mm |
| Environment | 0 to 45 C, 10-90 % humidity; avoid direct sunlight |
| Software | Driver `driver_irishield`, IriTech CaptureUI / IDDK 2000 demo (downloads need an IriTech login) |
| OS | "Windows family" (Windows 10 not named) |

Note: our vault design uses a **binocular** camera. With the monocular MK 2120U we capture the left and right eyes one after the other, so the vault time we measure is an upper bound.

### 1.3 Other material

| Item | Use |
|---|---|
| Windows 10 laptop, Python 3 (python.org) | Software of both sensors, logger script |
| Phone with a lux meter app | Measure the light at the sensor (50 lux condition) |
| Tape and a tape measure | Mark the start line (1 m from the reader) and the reader height |
| Simple **hand guide** for the palm (cardboard box or a frame, open top) | Fixes the palm at ~10 cm above the RD920; tests the design choice of Report 2 |
| Bowl of water and a towel | Wet hand condition |
| Glasses (participants' own) | Glasses condition |
| Printed consent forms (Appendix A) | One per participant |
| Phone camera | Photos of the setup and of problems (no faces) |

---

## 2. Before the test day

### 2.1 Install and check the sensors (one evening, 1-2 h)

**IriShield MK 2120U**

1. Get the driver and the demo software (CaptureUI or IDDK 2000 demo): from whoever supplied the device, or ask IriTech (info@iritech.com) for the download login.
2. Install the driver, plug the device, check it in Device Manager (no yellow mark).
3. Open the demo, capture one eye, and **save the image**. Note:
   - the image format and size (expected 640 x 480),
   - whether a **quality score** is shown, and its scale,
   - whether the demo can **enrol and match** (on-board matching).

**RD920**

1. Check what came in the box: USB cable, or a cable for the JST/FPC connector (then a USB-to-serial adapter at 5 V is needed).
2. Get the Windows demo / SDK from the supplier or from Rakinda (contact@rakinda.com).
3. Connect, open the demo, and check:
   - does it **show the NIR palm image**, and can it **save** it?
   - can it **enrol** a palm and **identify** it (on-board 1:N)?
   - does it give a sound or screen signal on success? (used to stop the timer)

If the RD920 software gives only accept/reject and no image, the test is still valid: we record time, FTA and the device decision. We just cannot run CompCode on the images (section 6.2).

### 2.2 Prepare the laptop

1. Create a data folder **outside the git repo**, e.g. `C:\acq_data\`, with one subfolder per sensor: `palm\` and `iris\`.
2. Copy `work/Acquisition/acq_logger.py` to the laptop and test it once:
   ```
   py acq_logger.py run --log C:\acq_data\log.csv
   ```
3. Set the demo software to save images into `C:\acq_data\palm\` and `C:\acq_data\iris\` if it allows.

### 2.3 Prepare the room

1. A table with the RD920 at a fixed height (write it down), and the hand guide ready to place over it.
2. A tape line on the floor **1 m** in front of the table: the start position.
3. Check that the room can be dimmed to **50 lux** at the sensor (blinds closed, lights off, one lamp on). Measure with the phone held where the hand or the eye will be.

### 2.4 Participants

- **5-10 volunteers** (group members and friends). Try to include some with glasses and both left- and right-handed people.
- Each one signs the consent form (Appendix A) and receives a code **P01, P02, ...**
- The code-to-name list stays **on paper** with one group member, never on the laptop or in git.

---

## 3. Protocol

### 3.1 What one participant does (~20 min)

| # | Block | Condition | Light | Attempts | Total |
|---|---|---|---|---|---|
| 0 | Enrol | right palm on RD920; left and right eye on IriShield | normal | 1 each (as the demo requires) | - |
| 1 | Palm | free hand (contactless, as sold) | normal | 5 | 5 |
| 2 | Palm | with the hand guide | normal | 5 | 5 |
| 3 | Palm | with the hand guide, wet hand | normal | 5 | 5 |
| 4 | Palm | with the hand guide | **50 lux** | 5 | 5 |
| 5 | Iris | left eye, right eye | normal | 5 per eye | 10 |
| 6 | Iris | left eye, right eye, **with glasses** (if worn) | normal | 5 per eye | 10 |
| 7 | Iris | left eye, right eye | **50 lux** | 5 per eye | 10 |
| 8 | Vault sequence | palm (guided) + left eye + right eye, timed as one | **50 lux** | 3 | 3 |

Do blocks 4, 7 and 8 together, so the room is dimmed only once.

Change the order of the palm and iris blocks between participants (odd: palm first, even: iris first), so that learning does not always favour the same sensor.

10 participants give about 500 attempts (3-4 h of collection in total).

### 3.2 One attempt, step by step

1. The participant stands on the 1 m line, hands down, glasses as the condition requires.
2. The operator says **"go"** and presses **Enter** in the logger at the same moment (start).
3. The participant walks up and presents the palm, or brings the IriShield to the eye (~5 cm).
4. When the device signals success (sound or screen) the operator presses **Enter** again (stop).
5. If nothing is captured after **10 s**, stop and record a **failure**, with the reason.
6. The operator types the result in the logger:
   - usable image: yes / no (failure reason)
   - device decision, if the demo matches: accept / reject
   - image file name, if one was saved
7. The participant steps back to the 1 m line for the next attempt.

**A capture counts as usable only if:**
- the whole palm, or the whole iris, is in the image,
- it is in focus and not saturated (no white patches over the palm or the iris),
- and it passes the device quality score, if the device shows one.

**Pose hints (RD920).** `rd920_capture.py` only accepts a frame when the palm ROI can be cut
from it (finger valleys found, hand tilted less than 30 degrees) and prints what to change:
"Spread your fingers", "Move closer", "Straighten your hand (fingers up)", ... Read the hint out
to the participant. On the pilot images, open fingers and an upright hand cut the false rejects
from 43 % to 10-17 %.

**Failure reasons** (one code each): `nocapture` (timeout), `pose` (hand out of range or tilted), `blur`, `reflection` (glasses or wet skin), `eyelid` (iris covered), `quality` (rejected by the device), `other` (write a note).

### 3.3 Conditions, exactly

| Condition | How |
|---|---|
| Normal light | Office lighting; measure and write down the lux (expected 300-500) |
| 50 lux | Blinds closed, lights off, one lamp; 45-55 lux measured at the sensor |
| Wet hand | Dip the hand in water, shake it once, present it straight away |
| Glasses | The participant's own glasses, kept on |
| Contact lenses | The participant's own clear lenses, kept in (condition `contacts`). If the person can take them out, also do `normal` without lenses; write "contact lenses" in the notes of every iris attempt made with them |
| Free hand | No guide: the participant holds the palm over the RD920 at the distance they think is right |
| Hand guide | Palm resting on the guide, ~10 cm above the reader |

### 3.4 File names

Name the images as follows; the logger fills them in automatically if you press Enter:

```
<sensor>_<participant>_<session>_<condition>_<side>_<attempt>.<ext>
palm_P12_s1_guided-wet_R_2.bmp
iris_P12_s2_glasses_L_4.bmp
```

The pilot of 2026-11-25 used P01-P04 for one person and had no session in the name. The group
members of the Report 3 campaign are P11-P14, so the two never mix. `rd920_capture.py run` names
the palm images itself.

### 3.5 Photos

Take photos of:
- the setup (table, reader, hand guide, start line),
- the lux meter reading in the dim condition,
- 1-2 examples of each problem seen (a reflection, a hand out of range).

**No faces.** For the iris, the screenshot of the demo is enough.

---

## 4. During the session: checklist

- [ ] Consent signed, code assigned
- [ ] Logger started with the right participant code and block
- [ ] Lux measured and typed in the logger for each block
- [ ] 5 attempts per block, including failures (never repeat a failed attempt "to get a good one")
- [ ] Order of palm and iris blocks swapped for even participants
- [ ] Photos of problems taken
- [ ] At the end: `log.csv` copied to a USB key (backup)

---

## 5. After the sessions

1. Summary table:
   ```
   py acq_logger.py summary --log C:\acq_data\log.csv
   ```
   This prints, per sensor and condition: attempts, mean time, worst 5 % time, FTA, device rejects. It also writes `summary.md` next to the log.
2. Fill Report 2:
   - `tab:sensors`: section 1 of this guide, plus room lux and reader height;
   - `tab:acq`: the summary lines;
   - `tab:check`: suite time (palm, guided, normal) and vault 50 lux (block 8).
3. Copy `log.csv` and `summary.md` to `work/Measurements/palm_rd920/`, and the images to `work/Measurements/images/` (ignored by git). **Images never go into git.**
4. Delete all images at the end of the project, as promised in the consent form.

### 5.1 How to read the numbers

| Measure | Definition | Target |
|---|---|---|
| Capture time, mean | Mean of the "go" to "success" times, successful attempts only | Suite < 2 s |
| Capture time, worst 5 % | 95th percentile of all attempts (failures count as 10 s) | Suite < 2 s |
| FTA | Failed attempts / all attempts, per condition | As low as possible; adds to FRR |
| Device reject rate | Device rejects of usable captures / usable captures | Informative only: few persons, vendor algorithm |

The timer is started and stopped by hand (about 0.2 s of reaction error). Say so in the report. For a more exact value, film a few attempts with the phone and count the frames.

With 10 persons, the results are indicative (rule of 3: 0 failures in 50 attempts still means FTA up to 6 %). Report the counts, not only percentages.

---

## 6. Optional, if there is time

### 6.1 Second session

Repeat blocks 2 and 5 on another day. This gives cross-session genuine pairs, like PolyU.

### 6.2 Run our algorithms on the images

If the RD920 saves the NIR images:
- crop the palm ROI,
- run CompCode with the calibrated thresholds (`work/Algorithms/Palm_Vein/configs/recognizer.yaml`),
- count how many genuine pairs pass at the suite and the vault thresholds.

Do the same for the iris with ArcIris. This does not measure FMR, but it checks that our thresholds work on our own hardware.

### 6.3 Presentation attack check (PAD, Report 2 Table `tab:pad`)

Only with a group member's own images and consent:
- print the saved NIR palm image (or iris image) on paper,
- present it to the sensor 5 times,
- record whether it is captured and whether it is accepted.

The ToF sensor of the RD920 should reject a flat print.

---

## Appendix A: consent form (one page, print one per participant)

```
Biometric acquisition test - Biometrics course, MEI, <university>

Purpose: test the speed and reliability of two biometric sensors
(palm vein: Rakinda RD920; iris: IriTech IriShield MK 2120U).

What you do: present your palm and your eyes to the sensors about 50 times
(about 20 minutes). The iris sensor uses infrared light certified as eye-safe
(IEC 62471). You can stop at any moment, without giving a reason.

Your data:
- you are identified only by a code (P01, P02, ...); your name is kept on paper
  by one group member and is never stored with the images;
- images and templates stay on one laptop, are used only for this course
  project, are not published, and are deleted by <date>;
- only times and success counts, without your code, appear in the report;
- you can ask for your data to be deleted at any time before that date.

I agree to take part.

Name: ______________________   Code: P____

Signature: _________________   Date: ____/____/______
```

## Appendix B: log columns

`acq_logger.py` writes one row per attempt to `log.csv`:

| Column | Example | Meaning |
|---|---|---|
| `timestamp` | 2026-12-02T14:03:11 | When the attempt ended |
| `operator` | DS | Initials of the operator |
| `participant` | P03 | Participant code |
| `session` | S1 | Session (S2 for the optional second day) |
| `sensor` | palm / iris / vault | Sensor or vault sequence |
| `condition` | normal, free, guided, guided-wet, glasses, dim | Condition of the block |
| `side` | R / L / LR | Hand or eye |
| `lux` | 48 | Measured light at the sensor |
| `attempt` | 1-5 | Attempt number in the block |
| `time_s` | 1.42 | "go" to "success" (or to the failure) |
| `usable` | 1 / 0 | Usable capture |
| `fail_reason` | reflection | Code from section 3.2, empty if usable |
| `device_decision` | accept / reject / none | Decision of the device's own matcher |
| `image_file` | palm_P03_guided_R_1.bmp | Saved image, if any |
| `notes` | | Free text |
