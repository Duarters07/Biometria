"""Rakinda RD920 palm vein capture on Linux, without the vendor SDK.

The SDK has no Linux x86 library, so this script talks to the module over USB
directly (pyusb). The protocol below was read from the SDK's own library
(XRCommonVein V2.1.0, libXRCommonVeinAPI.so, functions PVDDriver / PVDController /
XRVeinCore); it covers capture and distance only. Recognition, liveness and the
SDK quality check need the vendor's neural networks and are not available here.

    USB id            a7a9:0619   (0x0617 + device type; RD920 = PV915/PV920 = type 2)
    open              claim interface 0
    config            control IN  0xC0, request 0x1E, 64 bytes; distance offset in bytes 10-11
    distance (mm)     control IN  0xC0, request 0x32, 2 bytes little endian, minus offset
    image             control OUT 0x40, request 0x1D (reset endpoint), then 0x10 (grab),
                      then bulk IN endpoint 0x81, 640 x 480 x 8 bit, rotated 90 deg clockwise

Usage (from work/Acquisition/, see Acquisition_Guide.md):
    python3 rd920_capture.py probe                     # check the device, save probe.bmp
    python3 rd920_capture.py preview                   # live values (window if OpenCV is installed)
    python3 rd920_capture.py run --log ~/acq_data/log.csv --out ~/acq_data/palm

Pose hints: when OpenCV is installed, every frame that passes the distance and image checks is
also cut into the palm ROI used for matching (work/Algorithms/Palm_Vein/src/palm_vault/roi_rd920.py,
finger valleys). A frame is only accepted when that works and the hand is not tilted more than
--max-angle; otherwise the script says what to change ("Spread your fingers", "Move closer", ...),
in the preview window and in the terminal during 'run'. --no-roi-gate turns this off.
Images are named palm_<participant>_<session>_<condition>_<L|R>_<k>.bmp (e.g. palm_P12_s1_guided_L_3.bmp).
"""

import argparse
import os
import sys
import time

import numpy as np
from PIL import Image

try:
    import usb.core
    import usb.util
except ImportError:
    raise SystemExit("pyusb missing: pip install pyusb   (and sudo apt install libusb-1.0-0)")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acq_logger import TIMEOUT_S, append_row, ask  # noqa: E402  (same folder)


def _load_roi_module():
    """palm_vault.roi_rd920 loaded from its file (needs only OpenCV and numpy), or None."""
    try:
        import importlib.util
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Algorithms", "Palm_Vein",
                            "src", "palm_vault", "roi_rd920.py")
        spec = importlib.util.spec_from_file_location("roi_rd920", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:  # noqa: BLE001  (no OpenCV or file missing: capture works without hints)
        return None


ROI = _load_roi_module()
HINTS = {  # RoiError reason or gate code -> what the participant should do
    "far": "Move closer", "near": "Move away", "moving": "Hold still",
    "hand_too_small": "Move closer", "palm_too_small": "Move closer", "no_hand": "Place your hand",
    "palm_at_border": "Center your hand", "fingers_closed": "Spread your fingers",
    "tilted": "Straighten your hand (fingers up)", "quality": "More light / closer",
    "reflection": "Dry your hand / move away", "blur": "Hold still",
}

VID, PID_BASE = 0xA7A9, 0x0617
RAW_W, RAW_H = 640, 480
EP_IMG = 0x81
REQ_OUT, REQ_IN = 0x40, 0xC0
CMD_CFG, CMD_DIST, CMD_RESET_EP, CMD_GRAB, CMD_CTL = 0x1E, 0x32, 0x1D, 0x10, 0x22
USB_TIMEOUT_MS = 500


class RD920:
    def __init__(self, ctl: bool = False):
        self.dev = None
        for dev_type in (2, 1, 0):
            dev = usb.core.find(idVendor=VID, idProduct=PID_BASE + dev_type)
            if dev is not None:
                self.dev, self.type = dev, dev_type
                break
        if self.dev is None:
            raise SystemExit("RD920 not found: 'lsusb' should show a7a9:0619. Check the cable and the udev rule.")
        if self.type != 2:
            raise SystemExit(f"Found a7a9:{PID_BASE + self.type:04x}: an older module (2 bytes/pixel), not supported here.")
        try:
            if self.dev.is_kernel_driver_active(0):
                self.dev.detach_kernel_driver(0)
        except (NotImplementedError, usb.core.USBError):
            pass
        try:
            usb.util.claim_interface(self.dev, 0)
        except usb.core.USBError as e:
            raise SystemExit(f"Cannot open the RD920 ({e}). Permission? See the udev rule in the guide, or run with sudo once to test.")
        self.cfg = bytes(self.dev.ctrl_transfer(REQ_IN, CMD_CFG, 0, 0, 64, timeout=USB_TIMEOUT_MS))
        self.offset = self.cfg[11] if self.cfg[10] == 0xEC else self.cfg[10] - 50
        if ctl:  # what the SDK's PalmDevice path sends after opening a PV920; try it if images stay black
            self.dev.ctrl_transfer(REQ_OUT, CMD_CTL, 1, 0, None, timeout=USB_TIMEOUT_MS)

    def distance(self) -> int:
        b = self.dev.ctrl_transfer(REQ_IN, CMD_DIST, 0, 0, 2, timeout=USB_TIMEOUT_MS)
        return int(min(max((b[0] | b[1] << 8) - self.offset, 30), 400))  # same clamp as the SDK

    def image(self) -> np.ndarray:
        """One NIR frame, 640 rows x 480 columns (palm upright), as the SDK returns it."""
        self.dev.ctrl_transfer(REQ_OUT, CMD_RESET_EP, 0, 0, None, timeout=USB_TIMEOUT_MS)
        self.dev.ctrl_transfer(REQ_OUT, CMD_GRAB, 0, 0, None, timeout=USB_TIMEOUT_MS)
        data = self.dev.read(EP_IMG, RAW_W * RAW_H, timeout=USB_TIMEOUT_MS)
        if len(data) != RAW_W * RAW_H:
            raise IOError(f"short image: {len(data)} bytes")
        return np.rot90(np.frombuffer(bytes(data), np.uint8).reshape(RAW_H, RAW_W), k=-1).copy()

    def close(self) -> None:
        try:
            usb.util.release_interface(self.dev, 0)
        finally:
            usb.util.dispose_resources(self.dev)


def metrics(img: np.ndarray) -> dict:
    """Brightness, saturation and sharpness of the central half of the frame (where the palm is)."""
    h, w = img.shape
    c = img[h // 4:3 * h // 4, w // 4:3 * w // 4].astype(np.float32)
    lap = 4 * c[1:-1, 1:-1] - c[:-2, 1:-1] - c[2:, 1:-1] - c[1:-1, :-2] - c[1:-1, 2:]
    return {"mean": float(c.mean()), "sat": float((c >= 250).mean()), "sharp": float(lap.var())}


def check(dist: int, prev_dist, m: dict, a, img=None) -> tuple:
    """("", "") if the frame passes our quality gate, else (failure code of the guide, hint key)."""
    if dist > a.dmax:
        return "pose", "far"
    if dist < a.dmin:
        return "pose", "near"
    if prev_dist is None or abs(dist - prev_dist) > a.dmove:
        return "pose", "moving"
    if m["mean"] < a.min_mean:
        return "quality", "quality"        # too dark
    if m["sat"] > a.max_sat:
        return "reflection", "reflection"  # saturated (too close, wet skin)
    if m["sharp"] < a.min_sharp:
        return "blur", "blur"
    if img is not None and ROI is not None and not a.no_roi_gate:
        try:
            _, info = ROI.extract_roi(img)
        except ROI.RoiError as e:
            return "pose", e.reason
        if abs(info.angle_deg) > a.max_angle:
            return "pose", "tilted"
    return "", ""


def hint(key: str) -> str:
    return HINTS.get(key, key) if key else "OK"


def save_bmp(path: str, img: np.ndarray) -> None:
    Image.fromarray(img, mode="L").save(path)


def describe(dist, m) -> str:
    return f"dist {dist:3d} mm  mean {m['mean']:5.1f}  sat {100 * m['sat']:4.1f} %  sharp {m['sharp']:7.1f}"


def probe(a) -> None:
    dev = RD920(a.ctl)
    print(f"RD920 found (a7a9:{PID_BASE + dev.type:04x}), distance offset {dev.offset}")
    print("config:", dev.cfg.hex(" "))
    print("Move a hand over the reader (5-15 cm). 20 readings:")
    for _ in range(20):
        t = time.perf_counter()
        d = dev.distance()
        img = dev.image()
        print(f"  {describe(d, metrics(img))}   frame {1000 * (time.perf_counter() - t):.0f} ms")
    save_bmp("probe.bmp", img)
    dev.close()
    print("Saved probe.bmp (last frame). Veins should be dark lines on a light palm.")


def preview(a) -> None:
    dev = RD920(a.ctl)
    try:
        import cv2
    except ImportError:
        cv2 = None
        print("OpenCV not installed (pip install opencv-python): values only. Ctrl+C to stop.")
    prev, n = None, 0
    try:
        while True:
            d, img = dev.distance(), dev.image()
            m = metrics(img)
            why, key = check(d, prev, m, a, img)
            prev = d
            line = f"{describe(d, m)}  {'OK' if not why else why}"
            if cv2 is None:
                print(f"{line}  {hint(key)}")
                continue
            view = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            colour = (0, 255, 0) if not why else (0, 0, 255)
            if ROI is not None and not why:
                _, info = ROI.extract_roi(img)
                for p in info.valleys:
                    cv2.circle(view, p, 6, (0, 0, 255), -1)
                box = cv2.boxPoints((info.center, (info.side, info.side), -info.angle_deg))
                cv2.polylines(view, [box.astype(np.int32)], True, (0, 255, 0), 2)
            cv2.putText(view, line, (5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.42, colour, 1)
            cv2.putText(view, hint(key), (10, view.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX, 1.0, colour, 2)
            cv2.imshow("RD920 (S save, Q quit)", view)
            k = cv2.waitKey(1) & 0xFF
            if k == ord("q"):
                break
            if k == ord("s"):
                n += 1
                save_bmp(f"preview_{n}.bmp", img)
                print(f"saved preview_{n}.bmp  {line}")
    except KeyboardInterrupt:
        pass
    finally:
        dev.close()


def attempt(dev: RD920, a):
    """Poll frames from 'go' until one passes the gate or the timeout. Returns (time, img, reason, last metrics)."""
    if not a.no_guard and dev.distance() <= a.dmax:
        return None            # hand already over the reader at 'go': the time would not include the approach
    print("\a\n  >>>>>>>>>>  GO!  <<<<<<<<<<   (say 'go' out loud)\n", flush=True)
    t0 = time.perf_counter()
    prev, img, reason, m, d, shown = None, None, "nocapture", {}, 0, ""
    while time.perf_counter() - t0 < TIMEOUT_S:
        d, img = dev.distance(), dev.image()
        m = metrics(img)
        why, key = check(d, prev, m, a, img)
        prev = d
        if not why:
            return time.perf_counter() - t0, img, "", m, d
        if d < 400:            # a hand is there: remember why it was not good enough, say what to do
            reason = why
            if key != shown and key != "moving":
                print(f"     -> {hint(key)}", flush=True)
                shown = key
    return time.perf_counter() - t0, img, reason, m, d


def run(a) -> None:
    import datetime as dt
    os.makedirs(a.out, exist_ok=True)
    dev = RD920(a.ctl)
    print(f"RD920 ready. Images in {a.out}, log {a.log}. Ctrl+C at any prompt to quit.\n")
    operator = ask("Operator initials")
    b = {}
    try:
        while True:
            print("\n--- New block (sensor: palm) ---")
            b["participant"] = ask("Participant code (e.g. P03)", default=b.get("participant")).upper()
            b["session"] = ask("Session", default=b.get("session", "S1")).upper()
            b["condition"] = ask("Condition", ["free", "guided", "guided-wet", "dim"], default=b.get("condition"))
            b["side"] = ask("Hand", ["L", "R"], default=b.get("side", "R"))
            b["lux"] = ask("Lux measured at the sensor", default=b.get("lux"))
            n = int(ask("Attempts in this block", default=5))
            for k in range(1, n + 1):
                print(f"\n[{b['participant']} {b['condition']} {b['side']}] attempt {k}/{n}")
                while True:
                    input("  Participant on the 1 m line, hands down? Press Enter to start (GO) ...")
                    res = attempt(dev, a)
                    if res is not None:
                        break
                    print("  Hand already over the reader: not timed. Participant back to the 1 m line, then Enter again.")
                t, img, reason, m, d = res
                usable = "1" if not reason else "0"
                print(f"  {'OK' if usable == '1' else 'FAIL ' + reason}  {t:.2f} s  {describe(d, m) if m else ''}")
                if usable == "1" and ask("  Operator check: image usable?", ["y", "n"], default="y") == "n":
                    usable, reason = "0", ask("  Failure reason", ["pose", "blur", "reflection", "quality", "other"])
                name = ""
                if img is not None and (usable == "1" or a.save_fail):
                    name = (f"palm_{b['participant']}_{b['session'].lower()}_{b['condition']}_{b['side']}_{k}"
                            f"{'' if usable == '1' else '_fail'}.bmp")
                    save_bmp(os.path.join(a.out, name), img)
                append_row(a.log, {
                    "timestamp": dt.datetime.now().isoformat(timespec="seconds"), "operator": operator,
                    "participant": b["participant"], "session": b["session"], "sensor": "palm",
                    "condition": b["condition"], "side": b["side"], "lux": b["lux"], "attempt": k,
                    "time_s": f"{t:.3f}", "usable": usable, "fail_reason": reason, "device_decision": "none",
                    "image_file": name, "notes": describe(d, m) if m else ""})
            if ask("\nAnother block?", ["y", "n"], default="y") == "n":
                break
    except KeyboardInterrupt:
        print("\nStopped. Finished attempts are in the log.")
    finally:
        dev.close()
    print(f"\nSummary: python3 acq_logger.py summary --log {a.log}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["probe", "preview", "run"])
    p.add_argument("--log", default=os.path.expanduser("~/acq_data/log.csv"))
    p.add_argument("--out", default=os.path.expanduser("~/acq_data/palm"))
    p.add_argument("--ctl", action="store_true", help="send the PV920 control command after opening (try if images are black)")
    p.add_argument("--no-guard", action="store_true", help="time even if something is already over the reader (e.g. a guide the ToF sensor sees)")
    p.add_argument("--save-fail", action="store_true", help="also save the last frame of failed attempts")
    g = p.add_argument_group("quality gate (tune with 'probe' / 'preview' on the first participant)")
    g.add_argument("--dmin", type=int, default=50, help="min distance, mm (datasheet 5-15 cm)")
    g.add_argument("--dmax", type=int, default=150, help="max distance, mm")
    g.add_argument("--dmove", type=int, default=10, help="max distance change between frames, mm (hand still)")
    g.add_argument("--min-mean", type=float, default=40, help="min mean grey of the palm area")
    g.add_argument("--max-sat", type=float, default=0.05, help="max fraction of saturated pixels")
    g.add_argument("--min-sharp", type=float, default=20, help="min Laplacian variance (focus)")
    g.add_argument("--max-angle", type=float, default=30, help="max hand tilt from fingers-up, degrees")
    g.add_argument("--no-roi-gate", action="store_true", help="accept frames even if the palm ROI cannot be cut (no hints)")
    a = p.parse_args()
    {"probe": probe, "preview": preview, "run": run}[a.command](a)


if __name__ == "__main__":
    main()
