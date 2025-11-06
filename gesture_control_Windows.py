import cv2
import mediapipe as mp
import pyautogui
import time
from math import hypot
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import ctypes
import ctypes.wintypes


devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume = cast(interface, POINTER(IAudioEndpointVolume))

screen_width, screen_height = pyautogui.size()

def get_active_app():
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    hwnd = user32.GetForegroundWindow()
    pid = ctypes.wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)

    return buffer.value

def set_system_volume(volume_level):
   
    volume.SetMasterVolumeLevelScalar(volume_level, None)

def is_hand_open(hand_landmarks):
    lm = hand_landmarks.landmark
    return(
        lm[8].y < lm[5].y and
        lm[12].y < lm[9].y and
        lm[16].y < lm[13].y and
        lm[20].y < lm[17].y
    )
    


# Initialize webcam
cap = cv2.VideoCapture(0)


cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

# Initialize MediaPipe and hand tracking
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(min_detection_confidence=0.7, min_tracking_confidence=0.7)
mp_draw = mp.solutions.drawing_utils

# Variables
prev_y = None
prev_y_wr = None
prev_x_swish = None
prev_hand_state_left = None
prev_hand_state_right = None
prev_distance = None
in_window_choice_mode = False
ready_to_change = False
started_program = False
smooth_scroll = 0
last_scrol_time = time.time()
hand_extended_time_start = None
hand_extended_duration = 0
last_arrow = 0
last_close = 0
distance_time = 0
wave_history = []
last_wave_time = 0
last_app_check = time.time()
active_app = "Unknown"
CLOSE_COOLDOWN = 1
ARROW_COOLDOWN = 0.7
SCROLL_DELAY = .6
SCROLL_SENSITIVITY = 0.5
WAVE_HISTORY_LENGTH = 10
WAVE_DISTANCE_THRESHOLD = 200
WAVE_TIME_WINDOW = 0.5

while True:
    success, frame = cap.read()
    if not success:
        break

    frame = cv2.flip(frame, 1)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    results = hands.process(rgb_frame)

    if results.multi_hand_landmarks:
        
        two_hands_detected = len(results.multi_hand_landmarks) == 2
        left_extended = False
        right_clenched = False
        rigth_hand_coords = (0,0)
        
        for hand_landmarks, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
            
            hand_label = handedness.classification[0].label
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

            h, w, _ = frame.shape
            lm = hand_landmarks.landmark

            # Get fingertips and MCPs and PIPs
            coords = lambda id: (int(lm[id].x * w), int(lm[id].y * h))
            
            x_thumb, y_thumb = coords(4)
            x_index, y_index = coords(8)
            x_middle, y_middle = coords(12)
            x_ring, y_ring = coords(16)
            x_pinky, y_pinky = coords(20)

            x_thumb_mcp, y_thumb_mcp = coords(2)
            x_index_mcp, y_index_mcp = coords(5)
            x_middle_mcp, y_middle_mcp = coords(9)
            x_ring_mcp, y_ring_mcp = coords(13)
            x_pinky_mcp, y_pinky_mcp = coords(17)
            
            x_thumb_pip,y_thumb_pip = coords(3)
            x_index_pip,y_index_pip = coords(6)
            x_middle_pip,y_middle_pip = coords(10)
            x_ring_pip,y_ring_pip = coords(14)
            x_pinky_pip,y_pinky_pip = coords(18)

            x_wrist, y_wrist = coords(0)
            
            
            # Z index of fingers
            z_thumb = lm[4].z
            z_index = lm[8].z
            z_middle = lm[12].z
            z_pinky = lm[20].z


            # Check if fingers are up
            thumb_up = y_thumb < y_thumb_mcp
            index_up = y_index < y_index_mcp
            middle_up = y_middle < y_middle_mcp
            ring_up = y_ring < y_ring_mcp
            pinky_up = y_pinky < y_pinky_mcp

            clenched_fist = (
                y_index > y_index_mcp and
                y_middle > y_middle_mcp and
                y_ring > y_ring_mcp and
                y_pinky > y_pinky_mcp
            )
            
            extended_hand = (
                y_index < y_index_mcp and
                y_middle < y_middle_mcp and
                y_ring < y_ring_mcp and
                y_pinky < y_pinky_mcp
            )

            if time.time() - last_app_check > 0.5:
                active_app = get_active_app()
                last_app_check = time.time()

            distance_thumb_index = hypot(x_thumb - x_index, y_thumb - y_index)
            distance_thumb_middle = hypot(x_thumb - x_middle, y_thumb - y_middle)
            
            if hand_label == "Right":

                if index_up and middle_up:

                    avg_index_middle = (x_index + x_middle // 2)
                    current_time = time.time()
                    wave_history.append((avg_index_middle,current_time))

                    wave_history = [(x,t) for (x,t) in wave_history if current_time - t <= WAVE_TIME_WINDOW]

                    if len(wave_history) >=2:
                        x_start = wave_history[0][0]
                        x_end = wave_history[-1][0]
                        delta_x = x_end - x_start

                        if delta_x > WAVE_DISTANCE_THRESHOLD and (current_time - last_wave_time > 1):
                            started_program = not started_program
                            last_wave_time = current_time
                            print(f"Detected toggling started program = {started_program}")



            if started_program:

                if results.multi_hand_landmarks and len(results.multi_hand_landmarks) == 2:
                    
                    if hand_label == "Left":
                        left_index_bent = lm[8].y>lm[6].y
                        if left_index_bent:
                            pyautogui.click()
                        if extended_hand:
                            left_extended = True
                            
                    if hand_label == "Right":
                        if clenched_fist:
                            right_clenched = True
                        rigth_hand_coords = (x_index,y_index)
                        
                    if left_extended and right_clenched:
                        cursor_x = int((rigth_hand_coords[0] / w) * screen_width)
                        cursor_y = int((rigth_hand_coords[1] / h) * screen_height)
                        pyautogui.moveTo(cursor_x,cursor_y)
                        print(f"Cursor moved")
                        
                    
                    open_hands = [is_hand_open(h) for h in results.multi_hand_landmarks]
                    if all(open_hands):
                        if hand_extended_time_start is None:
                            
                            hand_extended_time_start = time.time()
                        hand_extended_duration = time.time() - hand_extended_time_start
                        
                        if hand_extended_duration > 2:
                            
                            pyautogui.hotkey("win" , "tab")
                            print("Opened mission control")
                            hand_extended_time_start = None
                    else:
                        
                        if hand_extended_time_start and (time.time() - hand_extended_time_start) > 0.2:
                            hand_extended_time_start = None
                            hand_extended_duration = 0
                else:
                    hand_extended_time_start = None
                    hand_extended_duration = 0

                if not two_hands_detected:

                    if hand_label == "Left":
                        
                        x_diff_thumb_pinky = abs(x_thumb - x_pinky)
                        if x_diff_thumb_pinky < 60:
                            min_dist, max_dist = 20, 100
                            new_volume = max(0.0, min(1.0, (distance_thumb_index - min_dist) / (max_dist - min_dist)))
                            
                            set_system_volume(new_volume)
                            
                            
                        elif x_diff_thumb_pinky > 100:
                            
                            if clenched_fist:
                                hand_state = "clenched"
                            elif extended_hand:
                                hand_state = "extended" 
                            else:
                                hand_state = "neutral"
                            
                            if prev_hand_state_left == "clenched" and hand_state == "extended":
                                pyautogui.press("space")

                            prev_hand_state_left = hand_state
                            
                            scroll_zone_treshold = h // 3 
                        
                            if index_up and middle_up and not ring_up and not pinky_up:
                                if y_middle < scroll_zone_treshold:
                                    
                                    pyautogui.scroll(80)
                                    print("Double Scroll UP")
                                elif y_middle > (2* scroll_zone_treshold):
                                    
                                    pyautogui.scroll(-80)
                                    print("Double Scroll DOWN")
                                else:
                                    
                                    print("Neutral Zone")
                            
                            
                            elif index_up and not pinky_up and not ring_up and not middle_up:
                                if y_index < scroll_zone_treshold:
                                    
                                    pyautogui.scroll(40)
                                    print("Scrolling UP")
                                elif y_index > (2 * scroll_zone_treshold):
                                    
                                    pyautogui.scroll(-40)
                                    print("Scrolling DOWN")
                                else:
                                    
                                    print("Neutral zone")
                            
                    
                    

                    if hand_label == "Right":
                        
                        
                        if "Safari" in active_app or "Google Chrome" in active_app or "Firefox" in active_app:
                            
                            change_zone_treshold = w // 3
                            
                            if index_up and not pinky_up and not ring_up and not middle_up:
                                if x_index < change_zone_treshold and ready_to_change == True:
                                    
                                    pyautogui.hotkey("ctrl","shift","tab")
                                    print("Changed Left")
                                    ready_to_change = False
                                elif x_index > (2 * change_zone_treshold) and ready_to_change == True:
                                    
                                    pyautogui.hotkey("ctrl","tab")
                                    print("Changed Right")
                                    ready_to_change = False
                                elif change_zone_treshold <= x_index <= (2* change_zone_treshold):
                                    ready_to_change = True
                                    print("Neutral zone")
                            else:
                                ready_to_change = False
                                
                        if distance_thumb_middle < 10:
                            
                            pyautogui.press("f")
                            print("Entered/exited fullscreen")
                        
                        if distance_thumb_index < 10 and not in_window_choice_mode:
                            pyautogui.keyDown("alt")
                            pyautogui.press("tab")
                            print("Pinched fingers,Entered windows choice mode")
                            in_window_choice_mode = True

                        if in_window_choice_mode == True:
                            avg_x = (x_index + x_middle) // 2
                            if prev_y_wr is not None:
                                
                                if clenched_fist:
                                    hand_state = "clenched"
                                elif extended_hand:
                                    hand_state = "extended"
                                else:
                                    hand_state = "neutral"
                                    
                                if prev_hand_state_right == "clenched" and hand_state == "extended":
                                    pyautogui.keyUp("alt")
                                    print("Clenched fist")
                                    in_window_choice_mode = False
                                prev_hand_state_right = hand_state
                            prev_y_wr = y_wrist

                            
                            
                            change_zone_treshold = w // 3
                            
                            if index_up and not pinky_up and not ring_up and not middle_up:
                                if x_index < change_zone_treshold and ready_to_change == True:
                                    
                                    pyautogui.keyDown("shift")
                                    pyautogui.press("tab")
                                    pyautogui.keyUp("shift")
                                    print("Changed Left")
                                    ready_to_change = False
                                elif x_index > (2 * change_zone_treshold) and ready_to_change == True:
                                    
                                    pyautogui.press("tab")
                                    print("Changed Right")
                                    ready_to_change = False
                                elif change_zone_treshold <= x_index <= (2* change_zone_treshold):
                                    ready_to_change = True
                                    print("Neutral zone")
                            else:
                                ready_to_change = False

                        if (not index_up and middle_up and not ring_up and not pinky_up and 
                            not in_window_choice_mode and (time.time() - last_close) > CLOSE_COOLDOWN):
                            pyautogui.hotkey("altleft", "f4")
                            last_close = time.time()

    cv2.imshow("Motion Control", frame)
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
cv2.destroyAllWindows()
