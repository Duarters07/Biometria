"""Acquisition test logger: times each attempt and writes one CSV row per attempt.

Standard library only, runs on Windows 10 with Python 3 (python.org).

    py acq_logger.py run --log C:\\acq_data\\log.csv        # collect
    py acq_logger.py run --log C:\\acq_data\\log.csv --watch C:\\IriSmartEye_out --out C:\\acq_data\\iris
    py acq_logger.py summary --log C:\\acq_data\\log.csv    # results table (+ summary.md)

One attempt: press Enter when you say "go" (start), Enter again when the device
signals success (stop), then type the result. Rows are written immediately, so
closing the window never loses a finished attempt. See Acquisition_Guide.md.

--watch: the folder where the capture software (e.g. IriSmartEye 2000) saves its images. After
each usable attempt the newest image saved there since GO is moved to --out under the name of
the guide, <sensor>_<participant>_<session>_<condition>_<side>_<attempt>.<ext>, so nothing is
renamed by hand. If no new image is found, the logger says so and asks for the file name.
"""

import argparse
import csv
import datetime as dt
import math
import os
import time
from collections import defaultdict

COLUMNS = ["timestamp", "operator", "participant", "session", "sensor", "condition", "side",
           "lux", "attempt", "time_s", "usable", "fail_reason", "device_decision", "image_file", "notes"]
SENSORS = ["palm", "iris", "vault"]
CONDITIONS = ["normal", "free", "guided", "guided-wet", "glasses", "contacts", "dim"]
REASONS = ["nocapture", "pose", "blur", "reflection", "eyelid", "quality", "other"]
TIMEOUT_S = 10.0  # an attempt with no capture after 10 s is a failure


def ask(prompt: str, choices=None, default=None) -> str:
    """Ask until the answer is valid; Enter takes the default."""
    hint = f" [{'/'.join(choices)}]" if choices else ""
    hint += f" (Enter = {default})" if default is not None else ""
    while True:
        ans = input(f"{prompt}{hint}: ").strip()
        if not ans and default is not None:
            return str(default)
        if ans and (choices is None or ans in choices):
            return ans
        print("  invalid, try again")


def append_row(path: str, row: dict) -> None:
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)
        f.flush()


def new_image(watch: str, ext: str, since: float):
    """Newest file with this extension written in `watch` after `since` (epoch seconds), or None."""
    best = None
    for name in os.listdir(watch):
        path = os.path.join(watch, name)
        if name.lower().endswith("." + ext.lower()) and os.path.isfile(path):
            m = os.path.getmtime(path)
            if m >= since - 1 and (best is None or m > best[0]):
                best = (m, path)
    return None if best is None else best[1]


def run(log: str, watch: str = "", out: str = "") -> None:
    if watch:
        out = out or watch
        os.makedirs(out, exist_ok=True)
        print(f"Watching {watch} for new images, moved to {out} with the guide's names.")
    print("Acquisition logger. Ctrl+C at any prompt to quit (finished attempts are saved).\n")
    operator = ask("Operator initials")
    block = {}
    while True:
        print("\n--- New block ---")
        block["participant"] = ask("Participant code (e.g. P03)", default=block.get("participant")).upper()
        block["session"] = ask("Session", default=block.get("session", "S1")).upper()
        block["sensor"] = ask("Sensor", SENSORS, default=block.get("sensor"))
        block["condition"] = ask("Condition", CONDITIONS, default=block.get("condition"))
        side_choices = ["LR"] if block["sensor"] == "vault" else ["L", "R"]
        block["side"] = ask("Side (hand or eye)", side_choices, default=side_choices[0] if len(side_choices) == 1 else None)
        block["lux"] = ask("Lux measured at the sensor", default=block.get("lux"))
        n = int(ask("Attempts in this block", default=3 if block["sensor"] == "vault" else 5))
        ext = ask("Image extension (none = no image saved)", default=block.get("ext", "bmp"))
        block["ext"] = ext

        for k in range(1, n + 1):
            print(f"\n[{block['participant']} {block['sensor']} {block['condition']} {block['side']}] attempt {k}/{n}")
            input("  Participant ready? Press Enter to start (GO) ...")
            print("\a  >>>>>>>>>>  GO!  <<<<<<<<<<   (say 'go' out loud)", flush=True)
            t0, wall0 = time.perf_counter(), time.time()
            input("  Enter when the device signals success (or at the 10 s timeout) ...")
            t = time.perf_counter() - t0
            print(f"  time {t:.2f} s" + ("  (over 10 s: counts as a failure)" if t > TIMEOUT_S else ""))
            usable = "0" if t > TIMEOUT_S else ask("  Usable capture? 1 = yes, 0 = no", ["1", "0"])
            reason = "" if usable == "1" else ask("  Failure reason", REASONS, default="nocapture" if t > TIMEOUT_S else None)
            decision = ask("  Device decision", ["accept", "reject", "none"], default="none")
            image = ""
            if ext != "none" and usable == "1":
                auto = (f"{block['sensor']}_{block['participant']}_{block['session'].lower()}_"
                        f"{block['condition']}_{block['side']}_{k}.{ext}")
                src = None
                if watch:
                    input("  Save the image in the capture software, then press Enter ...")
                    src = new_image(watch, ext, wall0)
                if src:
                    dst = os.path.join(out, auto)
                    if os.path.exists(dst):
                        print(f"  WARNING: {auto} already exists, kept as {auto}.dup")
                        dst += ".dup"
                    os.replace(src, dst)
                    print(f"  image: {os.path.basename(src)} -> {auto}")
                    image = auto
                else:
                    if watch:
                        print(f"  No new .{ext} in {watch} since GO.")
                    image = ask("  Image file", default=auto)
            notes = input("  Notes (Enter = none): ").strip()
            append_row(log, {
                "timestamp": dt.datetime.now().isoformat(timespec="seconds"), "operator": operator,
                "participant": block["participant"], "session": block["session"], "sensor": block["sensor"],
                "condition": block["condition"], "side": block["side"], "lux": block["lux"], "attempt": k,
                "time_s": f"{t:.3f}",
                "usable": usable, "fail_reason": reason, "device_decision": decision,
                "image_file": image, "notes": notes})
            print("  saved")
        if ask("\nAnother block?", ["y", "n"], default="y") == "n":
            break
    print(f"\nLog: {log}")


def pct(values, q: float) -> float:
    """Nearest-rank percentile (with few attempts the 95th is close to the maximum)."""
    v = sorted(values)
    return v[max(0, math.ceil(q * len(v)) - 1)]


def summary(log: str) -> None:
    groups = defaultdict(list)
    with open(log, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            groups[(r["sensor"], r["condition"])].append(r)
    head = ["Sensor", "Condition", "Persons", "Attempts", "Mean time (ok)", "Worst 5 %", "FTA", "Device rejects", "Main failure"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for (sensor, cond), rows in sorted(groups.items()):
        ok = [r for r in rows if r["usable"] == "1"]
        t_ok = [float(r["time_s"]) for r in ok]
        # failures count as the full timeout in the worst-case time
        t_all = [float(r["time_s"]) if r["usable"] == "1" else TIMEOUT_S for r in rows]
        fails = len(rows) - len(ok)
        decided = [r for r in ok if r["device_decision"] in ("accept", "reject")]
        rej = sum(r["device_decision"] == "reject" for r in decided)
        reasons = defaultdict(int)
        for r in rows:
            if r["usable"] != "1":
                reasons[r["fail_reason"]] += 1
        main = max(reasons, key=reasons.get) if reasons else "-"
        lines.append("| " + " | ".join([
            sensor, cond, str(len({r["participant"] for r in rows})), str(len(rows)),
            f"{sum(t_ok) / len(t_ok):.2f} s" if t_ok else "-",
            f"{pct(t_all, 0.95):.2f} s",
            f"{fails}/{len(rows)} ({100 * fails / len(rows):.1f} %)",
            f"{rej}/{len(decided)}" if decided else "-",
            main]) + " |")
    lines += ["", f"Failures are attempts with no usable capture within {TIMEOUT_S:.0f} s; they count as {TIMEOUT_S:.0f} s in the worst 5 %.",
              "Times started and stopped by hand (about 0.2 s reaction error)."]
    text = "\n".join(lines)
    print(text)
    out = os.path.join(os.path.dirname(os.path.abspath(log)), "summary.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(f"\n[OK] {out}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["run", "summary"])
    p.add_argument("--log", required=True, help="CSV file, e.g. C:\\acq_data\\log.csv")
    p.add_argument("--watch", default="", help="folder where the capture software saves images (run only)")
    p.add_argument("--out", default="", help="where renamed images go (default: the --watch folder)")
    a = p.parse_args()
    try:
        run(a.log, a.watch, a.out) if a.command == "run" else summary(a.log)
    except KeyboardInterrupt:
        print("\nStopped. Finished attempts are in the log.")


if __name__ == "__main__":
    main()
