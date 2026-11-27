import argparse
import sys
import time

import cv2
import numpy as np

try:
    from cvzone.HandTrackingModule import HandDetector
except ImportError:
    print("Missing package. Run: pip install cvzone mediapipe")
    sys.exit(1)

try:
    from pycaw.pycaw import AudioUtilities
except ImportError:
    print("Missing package. Run: pip install pycaw comtypes")
    sys.exit(1)

try:
    import screen_brightness_control as sbc
except ImportError:
    print("Missing package. Run: pip install screen-brightness-control")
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

from gesture_logger import init_log, log_event
from gesture_osd import OSD


try:
    devices = AudioUtilities.GetSpeakers()
    volume_ctrl = devices.EndpointVolume
    MIN_VOL, MAX_VOL, _ = volume_ctrl.GetVolumeRange()
except Exception as e:
    print("Could not access Windows audio control (pycaw). Volume gesture "
          "will not work. Try running as your normal user (not a restricted "
          "account) and make sure no other app has exclusive audio control.")
    print("Underlying error:", e)
    sys.exit(1)

VOLUME_KEY_STEP = 2     
MAX_KEY_PRESSES_PER_FRAME = 5 


def get_volume():
    current_db = volume_ctrl.GetMasterVolumeLevel()
    return int(np.interp(current_db, [MIN_VOL, MAX_VOL], [0, 100]))


def nudge_volume_towards(target_percent):
  
    current = get_volume()
    diff = target_percent - current
    presses = min(abs(diff) // VOLUME_KEY_STEP, MAX_KEY_PRESSES_PER_FRAME)
    if presses:
        key = "volumeup" if diff > 0 else "volumedown"
        for _ in range(int(presses)):
            pyautogui.press(key)
    return get_volume()


def set_brightness(percent):
    percent = max(0, min(100, int(percent)))
    try:
        sbc.set_brightness(percent)
    except Exception as e:
        print("Brightness control failed:", e)


def get_brightness():
    try:
        return sbc.get_brightness()[0]
    except Exception:
        return 50


def is_powerpoint_slideshow_active():
    
    try:
        title = (gw.getActiveWindowTitle() or "").lower()
        return "powerpoint" in title
    except Exception:
        return False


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


def ema(prev, new, alpha=0.35):
    if prev is None:
        return float(new)
    return prev + alpha * (new - prev)



BRIGHTNESS_POSE = [0, 1, 0, 0, 0]
VOLUME_POSE = [1, 1, 1, 1, 1]
PLAYPAUSE_POSE = [0, 1, 0, 0, 1]


BRIGHTNESS_RANGE_HAND_WIDTHS = 1.2


VOLUME_RANGE_HAND_WIDTHS = 1.2


POSE_MISMATCH_GRACE_FRAMES = 4    
HAND_LOST_GRACE_SECONDS = 0.35     


def main():
    parser = argparse.ArgumentParser(description="Windows hand-gesture controller")
    parser.add_argument(
        "--debug", action="store_true",
        help="Show the camera preview window (off by default so nothing "
             "shows on screen — the camera runs quietly in the background).",
    )
    args = parser.parse_args()

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    if not cap.isOpened():
        print("Could not open webcam. Check Windows Settings -> Privacy -> Camera,")
        print("and make sure no other app is currently using the webcam.")
        return

    detector = HandDetector(detectionCon=0.8, maxHands=1)
    osd = OSD()

    vol_percent = get_volume()
    bright_percent = get_brightness()

    play_pressed = False
    next_pressed = False
    prev_pressed = False

    
    bright_anchor = None           
    bright_start_level = None
    bright_scale_ref = None        
    bright_smoothed_x = None
    bright_mismatch_count = 0

    
    vol_anchor_y = None             
    vol_start_level = None
    vol_scale_ref = None            
    vol_smoothed_y = None
    vol_mismatch_count = 0

    last_hand_seen_time = 0.0

    init_log()
    last_vol_log = 0.0
    last_bright_log = 0.0
    LOG_THROTTLE = 1.0  # seconds — avoid flooding the CSV while a slider is held

    # Terminal diagnostics — printed even with the camera window hidden.
    last_status_print = 0.0
    STATUS_THROTTLE = 0.5  # seconds
    frames_seen = 0
    hands_seen = 0

    if args.debug:
        print("Running with camera preview visible. Press 'q' in the video window to quit.")
    else:
        print("Running in the background (no camera window). Camera is still active.")
        print("Click this terminal and press 'q' to quit, or press Ctrl+C.")
    print("Watching for hands... (status prints below, ~2x/second)")

    try:
        while True:
            success, img = cap.read()
            if not success:
                print("Failed to read from webcam.")
                break

            img = cv2.flip(img, 1)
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

            hand_recently_seen = (now - last_hand_seen_time) < HAND_LOST_GRACE_SECONDS

            if not hand_present:
                play_pressed = False
                next_pressed = False
                prev_pressed = False
                if not hand_recently_seen:
                    # Hand has been gone longer than the grace period —
                    # now it's safe to fully reset both gestures.
                    bright_anchor = None
                    vol_anchor_y = None
                    bright_mismatch_count = 0
                    vol_mismatch_count = 0
                # else: hand just blipped out of frame for a moment —
                # keep everything as-is and pick back up when it returns.

            else:
                if is_powerpoint_slideshow_active():
                    # ---- Presentation mode ----
                    bright_anchor = None
                    vol_anchor_y = None

                    if fingers == [0, 1, 0, 0, 0]:
                        if not next_pressed:
                            pyautogui.press("right")
                            next_pressed = True
                            log_event("presentation", "index_only", "next_slide")
                        prev_pressed = False
                        cv2.putText(img, "NEXT SLIDE", (40, 60),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

                    elif fingers == [1, 0, 0, 0, 0]:
                        if not prev_pressed:
                            pyautogui.press("left")
                            prev_pressed = True
                            log_event("presentation", "thumb_only", "previous_slide")
                        next_pressed = False
                        cv2.putText(img, "PREVIOUS SLIDE", (40, 60),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

                    else:
                        next_pressed = False
                        prev_pressed = False

                else:
                    # ---- Normal desktop mode ----

                    # Debounce: only reset an anchor after several
                    # consecutive frames of a DIFFERENT pose, so a single
                    # flickered misread doesn't restart the gesture.
                    if fingers == BRIGHTNESS_POSE:
                        bright_mismatch_count = 0
                    else:
                        bright_mismatch_count += 1
                        if bright_mismatch_count > POSE_MISMATCH_GRACE_FRAMES:
                            bright_anchor = None

                    if fingers == VOLUME_POSE:
                        vol_mismatch_count = 0
                    else:
                        vol_mismatch_count += 1
                        if vol_mismatch_count > POSE_MISMATCH_GRACE_FRAMES:
                            vol_anchor_y = None

                    # BRIGHTNESS: index finger ONLY, horizontal movement
                    if fingers == BRIGHTNESS_POSE:
                        ix = lmlist[8][0]
                        bright_smoothed_x = ema(bright_smoothed_x, ix)

                        if bright_anchor is None:
                            bright_anchor = bright_smoothed_x
                            bright_start_level = bright_percent
                            bright_scale_ref = max(bbox_w, 1)

                        total_dx = bright_smoothed_x - bright_anchor
                        normalized_dx = total_dx / bright_scale_ref
                        delta = np.interp(
                            normalized_dx,
                            [-BRIGHTNESS_RANGE_HAND_WIDTHS, BRIGHTNESS_RANGE_HAND_WIDTHS],
                            [-50, 50],
                        )
                        bright_percent = int(np.clip(bright_start_level + delta, 0, 100))
                        set_brightness(bright_percent)
                        osd.show("BRIGHTNESS", bright_percent, kind="brightness")

                        now_log = time.time()
                        if now_log - last_bright_log > LOG_THROTTLE:
                            log_event("desktop", "index_only", "brightness", bright_percent)
                            print(f"[action] brightness gesture -> set_brightness({bright_percent})")
                            last_bright_log = now_log
                        cv2.putText(img, f"BRIGHTNESS: {bright_percent}%", (40, 60),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 215, 0), 2)

                    # VOLUME: open palm, move hand UP/DOWN
                    elif fingers == VOLUME_POSE:
                        # lmlist[9] is the middle-finger MCP joint, roughly
                        # the center of the palm — a stable point to track.
                        iy = lmlist[9][1]
                        vol_smoothed_y = ema(vol_smoothed_y, iy)

                        if vol_anchor_y is None:
                            vol_anchor_y = vol_smoothed_y
                            vol_start_level = vol_percent
                            vol_scale_ref = max(bbox_w, 1)

                        total_dy = vol_smoothed_y - vol_anchor_y
                        normalized_dy = total_dy / vol_scale_ref
                        # Image y-coordinates increase DOWNWARD, so moving
                        # the hand UP makes normalized_dy negative — negate
                        # it so "up" maps to "volume increases".
                        delta = np.interp(
                            -normalized_dy,
                            [-VOLUME_RANGE_HAND_WIDTHS, VOLUME_RANGE_HAND_WIDTHS],
                            [-50, 50],
                        )
                        target_percent = int(np.clip(vol_start_level + delta, 0, 100))
                        # Nudge via real volume-key presses so Windows shows
                        # its own native overlay automatically too.
                        vol_percent = nudge_volume_towards(target_percent)
                        osd.show("VOLUME", vol_percent, kind="volume")

                        now_log = time.time()
                        if now_log - last_vol_log > LOG_THROTTLE:
                            log_event("desktop", "open_palm_zoom", "volume", vol_percent)
                            print(f"[action] volume gesture -> target={target_percent} actual={vol_percent}")
                            last_vol_log = now_log
                        cv2.putText(img, f"VOLUME: {vol_percent}%", (40, 60),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 255), 2)

                    # PLAY / PAUSE: index + pinky
                    elif fingers == PLAYPAUSE_POSE:
                        if not play_pressed:
                            pyautogui.press("playpause")
                            play_pressed = True
                            log_event("desktop", "index_pinky", "play_pause")
                        cv2.putText(img, "PLAY / PAUSE", (40, 60),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

                    else:
                        play_pressed = False

            # Drive the on-screen popup's fade-out timer every frame,
            # whether or not it's currently showing anything.
            osd.pump()

            now_status = time.time()
            if now_status - last_status_print > STATUS_THROTTLE:
                if current_fingers is None:
                    print(f"[status] frames={frames_seen} hand detected={hands_seen}/{frames_seen}  "
                          f"-> NO HAND currently in frame (check lighting/distance/camera permission)")
                else:
                    print(f"[status] frames={frames_seen} hand detected={hands_seen}/{frames_seen}  "
                          f"fingers[thumb,idx,mid,ring,pinky]={current_fingers}")
                last_status_print = now_status

            if args.debug:
                cv2.imshow("Gesture Controller", img)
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