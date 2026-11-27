import argparse
import math
import sys
import time

import cv2

try:
    from cvzone.HandTrackingModule import HandDetector
except ImportError:
    print("Missing package. Run: pip install cvzone mediapipe")
    sys.exit(1)

try:
    import pyautogui
except ImportError:
    print("Missing package. Run: pip install pyautogui")
    sys.exit(1)

try:
    import pygetwindow as gw
except ImportError:
    print("Missing package. Run: pip install pygetwindow")
    sys.exit(1)

try:
    import msvcrt  
except ImportError:
    msvcrt = None 

from gesture_osd import OSD


try:
    from gesture_logger import init_log, log_event
except ImportError:
    def init_log():
        pass

    def log_event(*args, **kwargs):
        pass



POSE_MISMATCH_GRACE_FRAMES = 4     
HAND_LOST_GRACE_SECONDS = 0.6      


POSE_CONFIRM_FRAMES = 4


ACTION_COOLDOWN_SECONDS = 0.6


THUMB_EXTEND_RATIO = 1.35

AUTOZOOM_MIN = 1.0             
AUTOZOOM_MAX = 2.4           
IDEAL_HAND_FRACTION = 0.30     
HAND_FRACTION_LOW = 0.20       
HAND_FRACTION_HIGH = 0.42      
ZOOM_FACTOR_SMOOTHING = 0.12   
ZOOM_CENTER_SMOOTHING = 0.25  

PROXIMITY_MIN_FRACTION_DEFAULT = 0.16


def ema(prev, new, alpha=0.35):
    if prev is None:
        return float(new)
    return prev + alpha * (new - prev)


def compute_crop_rect(raw_w, raw_h, zoom_factor, center):
    zoom_factor = max(zoom_factor, AUTOZOOM_MIN)
    crop_w = max(int(raw_w / zoom_factor), 1)
    crop_h = max(int(raw_h / zoom_factor), 1)

    if center is None:
        cx, cy = raw_w / 2, raw_h / 2
    else:
        cx, cy = center

    x0 = int(cx - crop_w / 2)
    y0 = int(cy - crop_h / 2)
    x0 = max(0, min(x0, raw_w - crop_w))
    y0 = max(0, min(y0, raw_h - crop_h))
    return x0, y0, crop_w, crop_h


def crop_to_raw_coords(px, py, crop_rect, raw_w, raw_h):
    x0, y0, crop_w, crop_h = crop_rect
    raw_x = x0 + px * (crop_w / raw_w)
    raw_y = y0 + py * (crop_h / raw_h)
    return raw_x, raw_y




def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hand_scale(lmlist):
    return max(_dist(lmlist[0][:2], lmlist[9][:2]), 1.0)


def is_palm_shape(fingers):
    _thumb, index, middle, ring, pinky = fingers
    return index == 1 and middle == 1 and ring == 1 and pinky == 1


def is_fist_shape(fingers, lmlist, scale):
    _thumb, index, middle, ring, pinky = fingers
    if not (index == 0 and middle == 0 and ring == 0 and pinky == 0):
        return False
    thumb_reach = _dist(lmlist[4][:2], lmlist[0][:2])
    return thumb_reach <= scale * THUMB_EXTEND_RATIO


def is_thumb_shape(fingers, lmlist, scale):
    _thumb, index, middle, ring, pinky = fingers
    if not (index == 0 and middle == 0 and ring == 0 and pinky == 0):
        return False
    thumb_reach = _dist(lmlist[4][:2], lmlist[0][:2])
    return thumb_reach > scale * THUMB_EXTEND_RATIO


def thumb_points_up(lmlist):
    return lmlist[4][1] < lmlist[0][1]


def is_victory_shape(fingers):
    _thumb, index, middle, ring, pinky = fingers
    return index == 1 and middle == 1 and ring == 0 and pinky == 0


class Hold:

    def __init__(self):
        self.fired = False
        self.mismatch = 0
        self.confirm = 0

    def update(self, matched):
        if matched:
            self.mismatch = 0
            self.confirm += 1
        else:
            self.mismatch += 1
            self.confirm = 0
            if self.mismatch > POSE_MISMATCH_GRACE_FRAMES:
                self.fired = False

    def ready(self):
        return not self.fired and self.confirm >= POSE_CONFIRM_FRAMES

    def reset(self):
        self.fired = False
        self.mismatch = 0
        self.confirm = 0


def is_presentation_app_active():
    try:
        title = (gw.getActiveWindowTitle() or "").lower()
        return "powerpoint" in title or "keynote" in title
    except Exception:
        return True


def check_terminal_quit_key():
    if msvcrt is None:
        return False
    try:
        while msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch in (b"q", b"Q"):
                return True
    except Exception:
        pass
    return False


def open_camera(width, height):
    candidates = []
    if sys.platform.startswith("win"):
        candidates = [
            (cv2.CAP_MSMF, "Media Foundation (MSMF)"),
            (cv2.CAP_DSHOW, "DirectShow (DSHOW)"),
        ]
    candidates.append((None, "OS default backend"))

    for backend_flag, label in candidates:
        cap = cv2.VideoCapture(0, backend_flag) if backend_flag is not None else cv2.VideoCapture(0)

        if not cap.isOpened():
            print(f"[camera] {label}: device did not open.")
            cap.release()
            continue

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass

       
        ok, frame = False, None
        for _ in range(5):
            ok, frame = cap.read()
            if ok and frame is not None:
                break

        if ok and frame is not None:
            print(f"[camera] Using {label} — confirmed a real frame "
                  f"({frame.shape[1]}x{frame.shape[0]}).")
            return cap

        print(f"[camera] {label}: opened but never delivered a real frame — trying next backend.")
        cap.release()

    return None  


def main():
    parser = argparse.ArgumentParser(description="Hand-gesture presentation controller")
    parser.add_argument(
        "--debug", action="store_true",
        help="Show the camera preview window (off by default so nothing "
             "shows on screen — the camera runs quietly in the background).",
    )
    parser.add_argument(
        "--any-window", action="store_true",
        help="Let gestures act no matter which window is focused, instead "
             "of only when PowerPoint/Keynote is the active window.",
    )
    parser.add_argument("--width", type=int, default=960, help="Camera capture width (default 960)")
    parser.add_argument("--height", type=int, default=540, help="Camera capture height (default 540)")
    parser.add_argument(
        "--no-autozoom", action="store_true",
        help="Disable autozoom. Normally the script digitally zooms in on "
             "a hand that looks far away, and zooms back out when the hand "
             "gets close again, so gestures keep detecting reliably at any "
             "distance from the camera. Pass this to always use the raw, "
             "un-cropped camera frame instead.",
    )
    parser.add_argument(
        "--test-camera", action="store_true",
        help="Skip hand detection and gestures entirely — just show the "
             "raw camera feed. Run this FIRST when nothing seems to work, "
             "to check whether the camera itself is the problem before "
             "troubleshooting gestures. Press 'q' to quit.",
    )
    parser.add_argument(
        "--proximity", type=float, default=PROXIMITY_MIN_FRACTION_DEFAULT,
        help=f"How close your hand must genuinely be to the camera (as a "
             f"fraction of the raw frame width, 0-1) for gestures to fire — "
             f"a hand detected farther away than this is shown but ignored. "
             f"Default {PROXIMITY_MIN_FRACTION_DEFAULT}. Raise it if gestures "
             f"still fire from too far away; lower it if you have to lean "
             f"in uncomfortably close.",
    )
    args = parser.parse_args()
    PROXIMITY_MIN_FRACTION = args.proximity

    cap = open_camera(args.width, args.height)

    if cap is None:
        print()
        print("Could not get a working video stream from the camera on ANY backend.")
        print("This is a camera/driver problem, not a gesture-detection problem. Check:")
        print("  1) Windows Settings -> Privacy & security -> Camera:")
        print("     - 'Camera access' is ON")
        print("     - 'Let apps access your camera' is ON")
        print("     - 'Let desktop apps access your camera' is ON")
        print("  2) No other app is currently holding the camera (Teams, Zoom, the")
        print("     Windows Camera app, a browser tab with a video call, etc.) —")
        print("     close them and re-run this script.")
        print("  3) Open the built-in Windows 'Camera' app by itself. If THAT also")
        print("     shows nothing/black, it's a driver or hardware issue, not this")
        print("     script — update the camera driver via Device Manager -> Cameras")
        print("     (or Acer's support site) and check if 'Windows Studio Effects'")
        print("     is turned on for the camera; some versions of it block other")
        print("     apps (including OpenCV) from reading frames. Try turning it off.")
        print("  4) Try: python presentation.py --test-camera")
        print("     to isolate this from the gesture-detection code entirely.")
        return

    if args.test_camera:
        print("Test mode: showing the raw camera feed only, no hand detection.")
        print("Press 'q' in the video window to quit.")
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                print("Frame read failed mid-stream.")
                break
            frame = cv2.flip(frame, 1)
            cv2.imshow("Camera Test (raw feed, no detection)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
        cap.release()
        cv2.destroyAllWindows()
        return

    detector = HandDetector(maxHands=1, modelComplexity=0, detectionCon=0.65, minTrackCon=0.6)
    osd = OSD()

   
    holds = {
        "palm": Hold(),
        "fist": Hold(),
        "thumb": Hold(),
        "victory": Hold(),
    }

   
    slideshow_running = False

 
    next_action_allowed_at = 0.0

    last_hand_seen_time = 0.0

    autozoom_enabled = not args.no_autozoom
    zoom_factor = AUTOZOOM_MIN
    zoom_center = None  

    init_log()

    
    last_status_print = 0.0
    STATUS_THROTTLE = 0.5  
    frames_seen = 0
    hands_seen = 0

    if args.debug:
        print("Running with camera preview visible. Press 'q' in the video window to quit.")
    else:
        print("Running in the background (no camera window). Camera is still active.")
        print("Click this terminal and press 'q' to quit, or press Ctrl+C.")
    if not args.any_window:
        print("Gestures only act while PowerPoint or Keynote is the active window.")
        print("(Use --any-window to change this.)")
    if autozoom_enabled:
        print("Autozoom is on: the view will digitally zoom in/out to keep your hand at a")
        print("reliable detection size, whether you're close to or far from the camera.")
        print("(Use --no-autozoom to always use the raw camera frame.)")
    print("Watching for hands... (status prints below, ~2x/second)")

    def fire(action_label, key_fn, gesture_name):
        nonlocal next_action_allowed_at

        if args.any_window or is_presentation_app_active():
            key_fn()
            if hasattr(osd, "flash_text"):
                osd.flash_text(action_label)
            else:
                print("[warning] gesture_osd.py is missing flash_text() — "
                      "update it to see the on-screen popup for this action.")
            log_event("presentation", gesture_name, action_label)
            print(f"[action] {gesture_name} -> {action_label}")
        else:
            print(f"[skipped] {gesture_name} -> {action_label} "
                  f"(no presentation app focused)")

        
        next_action_allowed_at = time.time() + ACTION_COOLDOWN_SECONDS
        for hold in holds.values():
            hold.reset()

    try:
        while True:
            success, raw_img = cap.read()
            if not success:
                print("Failed to read from webcam.")
                break

            raw_img = cv2.flip(raw_img, 1)
            raw_h, raw_w = raw_img.shape[:2]

       
            if autozoom_enabled and zoom_factor > 1.01:
                crop_rect = compute_crop_rect(raw_w, raw_h, zoom_factor, zoom_center)
                x0, y0, crop_w, crop_h = crop_rect
                cropped = raw_img[y0:y0 + crop_h, x0:x0 + crop_w]
                img = cv2.resize(cropped, (raw_w, raw_h))
            else:
                crop_rect = (0, 0, raw_w, raw_h)
                img = raw_img

            hands, img = detector.findHands(img, flipType=False)
            frames_seen += 1
            now = time.time()

            current_fingers = None
            hand_present = bool(hands)

            if hand_present:
                hands_seen += 1
                last_hand_seen_time = now
                hand = hands[0]
                lmlist = hand["lmList"]
                fingers = detector.fingersUp(hand)
                bbox_w = hand["bbox"][2]
                current_fingers = fingers
                scale = hand_scale(lmlist)

            hand_recently_seen = (now - last_hand_seen_time) < HAND_LOST_GRACE_SECONDS

            if not hand_present:
             
                if autozoom_enabled:
                    zoom_factor = ema(zoom_factor, AUTOZOOM_MIN, alpha=ZOOM_FACTOR_SMOOTHING * 0.5)

                if not hand_recently_seen:
                    for hold in holds.values():
                        hold.reset()
                    zoom_center = None  

            else:
                if now < next_action_allowed_at:
                    cv2.putText(img, "COOLDOWN...", (40, 60),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (150, 150, 150), 2)
                else:
                    raw_hand_fraction = (bbox_w / raw_w) / max(zoom_factor, AUTOZOOM_MIN)
                    hand_close_enough = raw_hand_fraction >= PROXIMITY_MIN_FRACTION

                    if not hand_close_enough:
                        for hold in holds.values():
                            hold.update(False)
                        cv2.putText(img, "MOVE HAND CLOSER", (40, 60),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                    else:
                        shapes = {
                            "palm": is_palm_shape(fingers),
                            "fist": is_fist_shape(fingers, lmlist, scale),
                            "thumb": is_thumb_shape(fingers, lmlist, scale),
                            "victory": is_victory_shape(fingers),
                        }
                        for name, hold in holds.items():
                            hold.update(shapes[name])

                        if holds["palm"].ready():
                            holds["palm"].fired = True
                            fire("NEXT SLIDE", lambda: pyautogui.press("right"), "palm_hold")
                            cv2.putText(img, "PALM POSE (NEXT)", (40, 60),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

                        elif holds["fist"].ready():
                            holds["fist"].fired = True
                            fire("PREVIOUS SLIDE", lambda: pyautogui.press("left"), "fist_hold")
                            cv2.putText(img, "FIST POSE (PREVIOUS)", (40, 60),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)

                        elif holds["thumb"].ready():
                            holds["thumb"].fired = True
                            if thumb_points_up(lmlist):
                                fire("FIRST SLIDE", lambda: pyautogui.press("home"), "thumb_up")
                            else:
                                fire("LAST SLIDE", lambda: pyautogui.press("end"), "thumb_down")
                            cv2.putText(img, "THUMB POSE", (40, 60),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 255), 2)

                        elif holds["victory"].ready():
                            holds["victory"].fired = True
                            if not slideshow_running:
                                slideshow_running = True
                                fire("START SLIDESHOW", lambda: pyautogui.press("f5"), "victory_hold")
                                label, color = "VICTORY POSE (START)", (0, 200, 255)
                            else:
                                slideshow_running = False
                                fire("EXIT SLIDESHOW", lambda: pyautogui.press("esc"), "victory_hold")
                                label, color = "VICTORY POSE (EXIT)", (0, 0, 255)
                            cv2.putText(img, label, (40, 60),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

                   
                    if autozoom_enabled:
                        bbox_x, bbox_y, bbox_wd, bbox_ht = hand["bbox"]
                        hand_center_img = (bbox_x + bbox_wd / 2, bbox_y + bbox_ht / 2)
                        hand_frac = bbox_wd / raw_w

                        if hand_frac < HAND_FRACTION_LOW:
                            target_zoom = zoom_factor * (IDEAL_HAND_FRACTION / max(hand_frac, 0.04))
                        elif hand_frac > HAND_FRACTION_HIGH:
                            target_zoom = zoom_factor * (IDEAL_HAND_FRACTION / hand_frac)
                        else:
                            target_zoom = zoom_factor

                        target_zoom = max(AUTOZOOM_MIN, min(AUTOZOOM_MAX, target_zoom))
                        zoom_factor = ema(zoom_factor, target_zoom, alpha=ZOOM_FACTOR_SMOOTHING)

                        raw_center = crop_to_raw_coords(
                            hand_center_img[0], hand_center_img[1], crop_rect, raw_w, raw_h)
                        if zoom_center is None:
                            zoom_center = raw_center
                        else:
                            zoom_center = (
                                ema(zoom_center[0], raw_center[0], alpha=ZOOM_CENTER_SMOOTHING),
                                ema(zoom_center[1], raw_center[1], alpha=ZOOM_CENTER_SMOOTHING),
                            )
            osd.pump()

            if autozoom_enabled:
                cv2.putText(img, f"zoom x{zoom_factor:.2f}", (40, 100),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)

            now_status = time.time()
            if now_status - last_status_print > STATUS_THROTTLE:
                zoom_note = f"  zoom=x{zoom_factor:.2f}" if autozoom_enabled else ""
                if current_fingers is None:
                    print(f"[status] frames={frames_seen} hand detected={hands_seen}/{frames_seen}  "
                          f"-> NO HAND currently in frame (check lighting/distance/camera permission)"
                          f"{zoom_note}")
                else:
                    print(f"[status] frames={frames_seen} hand detected={hands_seen}/{frames_seen}  "
                          f"fingers[thumb,idx,mid,ring,pinky]={current_fingers}{zoom_note}")
                last_status_print = now_status

            if args.debug:
                cv2.imshow("Presentation Gesture Controller", img)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            else:
                if check_terminal_quit_key():
                    break

    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()
        osd.destroy()
        print("Stopped.")


if __name__ == "__main__":
    main()