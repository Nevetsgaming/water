from picamera2 import Picamera2
from time import sleep, time
import cv2
import RPi.GPIO as GPIO
import numpy as np

top_servo = 12
bottom_servo = 13
mosfet_pin = 16

#Tuning constants
Kp = 0.011 #proportional factor
Kd = 0.001  # derivative factor
P= 0.6

detected = False

filtered_dx = 0
filtered_dy = 0

previous_dx = 0
previous_dy = 0

on_target = False
target_start_time = None

GPIO.setmode(GPIO.BCM)
GPIO.setup(top_servo, GPIO.OUT)
GPIO.setup(bottom_servo, GPIO.OUT)
GPIO.setup(mosfet_pin, GPIO.OUT)

pwm_t = GPIO.PWM(top_servo, 50)
pwm_b = GPIO.PWM(bottom_servo, 50)

pwm_t.start(0)
pwm_b.start(0)

pan_angle = 90
tilt_angle = 0

last_time = time()
previous_time = time()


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
   
        
    
while True:
    
    frame = picam2.capture_array()
    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    frame = cv2.flip(frame,1)
    
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    
    mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
    mask = mask1 + mask2
    #opening and closing
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    cam_cent_x = frame.shape[1] // 2
    cam_cent_y = frame.shape[0] // 2
        
    cv2.circle(frame, (cam_cent_x, cam_cent_y), 5, (0, 255, 255), -1)
    
    if len(contours) > 0:
        
        largest = max(contours, key = cv2.contourArea)
        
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
       
        current_time = time()
        
        dt = current_time - previous_time
        dx_rate = (filtered_dx - previous_dx)/dt
        dy_rate = (filtered_dy - previous_dy)/dt
        
        previous_dx = filtered_dx
        previous_dy = filtered_dy
        previous_time = current_time
        
        cv2.putText(frame, f"Error(dx,dy): ({dx},{dy})", (20,30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255),2)
        
        pan_move = Kp* filtered_dx + Kd * dx_rate
        tilt_move = Kp* filtered_dy + Kd * dy_rate
        #+ for the derivative portion, because as camera moves closer to object, dx would be negative, so this is telling the servos to move less when quickly approaching something
        #This helps avoid overshooting
        pan_angle += pan_move
        tilt_angle -= tilt_move
        
        pan_angle = max(0, min(180, pan_angle))
        tilt_angle = max(0, min(180, tilt_angle))
        
        #dynamic dead zone
        dead_zone_x = min(40, max(10,w/10))
        dead_zone_y = min(40, max(10, h/10))
        if time() - last_time > 0.1:
            if abs(filtered_dx) > dead_zone_x:
                pan(pan_angle)
                on_target = False
                target_start_time = None
                GPIO.output(mosfet_pin, GPIO.LOW)# change
            if abs(filtered_dy) > dead_zone_y:
                tilt(tilt_angle)
                on_target = False
                target_start_time = None
                
            last_time = time()
        on_target = (abs(filtered_dx) < dead_zone_x) and (abs(filtered_dy) < dead_zone_y)
        if on_target:
            if target_start_time is None:
                target_start_time = time()
            if time() - target_start_time > 2:
                GPIO.output(mosfet_pin, GPIO.HIGH)
            
        print(pan_angle, tilt_angle, pan_move, tilt_move, dx, dy)
        detected = True
    
    else:
        detected = False
    cv2.imshow("Camera", frame)
    cv2.imshow("Mask", mask)
    
    
    if cv2.waitKey(1) == ord("q"):
        break
    

    
cv2.destroyAllWindows()
picam2.stop()