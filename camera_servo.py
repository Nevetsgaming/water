from picamera2 import Picamera2
from time import sleep, time
import cv2
import RPi.GPIO as GPIO
import numpy as np

top_servo = 12
bottom_servo = 13
mosfet_pin = 16

#Tuning constants
Kp = 0.012 #proportional factor
#Kd = 0.01  # derivative factor
P= 0.6

detected = False

mode = "manual"

filtered_dx = 0
filtered_dy = 0

#previous_dx = 0
#previous_dy = 0


GPIO.setmode(GPIO.BCM)
GPIO.setup(top_servo, GPIO.OUT)
GPIO.setup(bottom_servo, GPIO.OUT)
GPIO.setup(mosfet_pin, GPIO.OUT)

GPIO.output(mosfet_pin, GPIO.LOW)
pwm_t = GPIO.PWM(top_servo, 50)
pwm_b = GPIO.PWM(bottom_servo, 50)

pwm_t.start(0)
pwm_b.start(0)

shoot_delay = 1
shooting = False
persist_time = 2 #How long turret will keep shooting after object leaves boundary

pan_angle = 90
tilt_angle = 0

last_time = time()
#previous_time = time()
last_seen_time = None
shoot_start_time = None
manual_speed = 5

picam2 = Picamera2()

kernel = np.ones((6,6),np.uint8)

config = picam2.create_preview_configuration(
    main={"size": (640, 480)}
)

picam2.configure(config)
picam2.start()

lower_red1 = (0,100,100)
upper_red1 = (10,255,255)

lower_red2 = (170, 100,100)
upper_red2 = (180, 255, 255)



def pan(angle):
    
    duty = 2.5 + (angle / 180.0) * 10.0
    pwm_b.ChangeDutyCycle(duty)
    sleep(0.02)
    pwm_b.ChangeDutyCycle(0)
    
def tilt(angle):
    
    duty = 2.5 + (angle / 180.0) * 10.0
    pwm_t.ChangeDutyCycle(duty)
    sleep(0.02)
    pwm_t.ChangeDutyCycle(0)

def toggle_pump(shooting):
    
    if shooting:
        GPIO.output(mosfet_pin, GPIO.HIGH)
    else:
        GPIO.output(mosfet_pin, GPIO.LOW)
        
tilt(tilt_angle)

pan(pan_angle)
while True:
    
    if mode == "auto":
        frame = picam2.capture_array()
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        frame = cv2.flip(frame,0) #flipping the frame due to camera being mounted upside down
        frame = cv2.flip(frame,1)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask = mask1 + mask2
        #opening and closing
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        filtered_contours = []
        for contour in contours:
                area = cv2.contourArea(contour)
                #Minimum size filter
                if area >= 1200:
                    filtered_contours.append(contour)
            
        cam_cent_x = frame.shape[1] // 2
        cam_cent_y = frame.shape[0] // 2
        #Adding the crosshair    
        cv2.circle(frame, (cam_cent_x, cam_cent_y), 5, (0, 255, 255), -1)
        
        if len(filtered_contours) > 0:
            
            
            largest = max(filtered_contours, key = cv2.contourArea)
            
            x, y, w, h = cv2.boundingRect(largest)
            
            M = cv2.moments(largest)
            
            if M["m00"] != 0:
                cx = int(M["m10"] / M["m00"])  # weighted x divided by area, to give x of centroid - just the red object
                cy = int(M["m01"] / M["m00"])
            else:
                cx = x + (w // 2)
                cy = y+(h //2)
            #cv2.putText(frame, f'{x} {y} {w} {h} {cx} {cy}', (50,50),cv2.FONT_HERSHEY_SIMPLEX,1,(0, 255, 0), 2)
            cv2.rectangle(frame, (x,y), (x+w, y+h), (0,255,0) ,2)
            cv2.circle(frame, (cx,cy),5, (255,0,0) , -1)
            
            
            
            cv2.circle(frame, (cam_cent_x, cam_cent_y), 5, (0, 255, 255), -1)
            
            dx = cx - cam_cent_x
            dy = cy - cam_cent_y
            
            if not detected:
                filtered_dx = dx
                filtered_dy = dy
                
            else:
                filtered_dx += P * (dx - filtered_dx)
                filtered_dy += P * (dy - filtered_dy)


            cv2.putText(frame, f"Error(dx,dy): ({dx},{dy})", (20,30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255),2)
            
            pan_move = max(-3,min(3,Kp* filtered_dx))
            tilt_move = max(-3,min(3,Kp* filtered_dy))
            
            pan_angle += pan_move
            tilt_angle -= tilt_move
            
            pan_angle = max(0, min(180, pan_angle))
            tilt_angle = max(0, min(150, tilt_angle)) #Tubing gets jammed if the angle is too large
            
            #dynamic dead zone
            dead_zone_x = min(60, max(30,w/5))
            dead_zone_y = min(60, max(30, h/5))
            if time() - last_time > 0.1:
                
                
                if abs(filtered_dx) > dead_zone_x:
                    pan(pan_angle)
                    
                
                if abs(filtered_dy) > dead_zone_y:
                    tilt(tilt_angle)
                    
                last_time = time()
            # #Checks if the cursor is inside dead zone, to stop moving
            # x_on_target = abs(filtered_dx) <= dead_zone_x
            # y_on_target = abs(filtered_dy) <= dead_zone_y
            # on_target = x_on_target and y_on_target

            cursor_in_box = (x <= cam_cent_x <= x+w and y<= cam_cent_y <= y+h)

            if cursor_in_box:
                #Cursor is inside bounding box
                last_seen_time = time()

                #Start 1 second confirmation
                if shoot_start_time is None:
                    shoot_start_time = time()

                if time() - shoot_start_time >= shoot_delay:
                    shooting = True

            else:
                if last_seen_time is not None:
                    shoot_start_time = None
                    if time() - last_seen_time >= persist_time:
                        shooting = False
                        last_seen_time = None

            toggle_pump(shooting)

            print(pan_angle, tilt_angle, pan_move, tilt_move, dx, dy)
            detected = True
        
        else:
            detected = False
            shoot_start_time = None
            if last_seen_time is not None:
                if time() - last_seen_time >= persist_time:
                    shooting = False
                    
                    last_seen_time = None
            toggle_pump(shooting)
            
        cv2.imshow("Camera", frame)
        cv2.imshow("Mask", mask)
        
        
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break

        elif key == ord("x"):
            mode = "manual"
            shooting = False
            toggle_pump(shooting)

    elif mode == "manual":
        frame = picam2.capture_array()
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        frame = cv2.flip(frame, 0)
        frame = cv2.flip(frame, 1)
        cam_cent_x = frame.shape[1] // 2
        cam_cent_y = frame.shape[0] // 2
        cv2.circle(frame, (cam_cent_x,cam_cent_y),5, (255,0,0) , -1)
        cv2.putText(
            frame,
            "MANUAL MODE",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2
        )

        cv2.putText(
            frame,
            "WASD: Move    SPACE: Pump    Q: Quit",
            (20, 75),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )

        cv2.putText(
            frame,
            f"Pan: {pan_angle}  Tilt: {tilt_angle}",
            (20, 110),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )

        cv2.imshow("Camera", frame)
    
        key = cv2.waitKey(1) & 0xFF

        if key == ord("a"):
            pan_angle += manual_speed
            pan_angle = max(0, min(180, pan_angle))
            pan(pan_angle)

        elif key == ord("d"):
            pan_angle -= manual_speed
            pan_angle = max(0, min(180, pan_angle))
            pan(pan_angle)

        elif key == ord("w"):
            tilt_angle += manual_speed
            tilt_angle = max(0, min(150, tilt_angle))
            tilt(tilt_angle)

        elif key == ord("s"):
            tilt_angle -= manual_speed
            tilt_angle = max(0, min(150, tilt_angle))
            tilt(tilt_angle)

        elif key == ord(" "):
            GPIO.output(mosfet_pin, GPIO.HIGH)

        elif key == ord("q"):
            break

        elif key == ord("x"):
            mode = "auto"
            shooting = False
            toggle_pump(shooting)
        else:
            GPIO.output(mosfet_pin, GPIO.LOW)

    
cv2.destroyAllWindows()
picam2.stop()

