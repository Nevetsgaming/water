# Water Turret Build Journal

## First week

**Hardware:**

Crimped connectors onto the wires to connect the 12 V battery, switch, and fuse.

Soldered headers onto the buck converter and set its output to 6.8 V for the servos.

Set up the Raspberry Pi and camera, then wired the servos to the external power supply. Attached the servos to brackets so I could test panning and tilting together.

**Software:**

Used OpenCV to detect red objects and draw rectangles around them. Calculated how far the centre of the object was from the centre of the camera frame in the x and y directions.

## July 13

Tried using the object’s position to make the servos point the camera towards it. There was a lot of jitter, and the servos struggled to stay at a constant angle even when the duty cycle stayed the same.

Found out I had accidentally sent 12 V directly to the servos. This probably damaged them and could explain some of the jitter.

## July 15

The new servos arrived, so I attached them to the brackets and rebuilt the setup. Changed the bracket arrangement so it would not tip over with the camera taped onto it.

Also updated the PWM code for the new servos’ 180° range instead of the previous 270° range.

Got the camera to follow a red object. It still overshoots when I move the object out of frame, and the movement is not very smooth. It also takes longer than I want to centre on the object.

Things to try tomorrow:

- Low-pass filtering to smooth out the measured x and y errors.
- Updating the servo commands less often.
- Adding integral and derivative control to see whether PID improves tracking.

## July 16

Added filtering to smooth the position errors before using them to control the servos. Limited how often the servo commands update, which made a big difference in how smooth the tracking looked.

Added a minimum contour size so small red objects or patches of noise would not get selected as the target.

Finished soldering the connections for the 12 V-to-5 V USB-C supply.

Next:

- Try powering the Raspberry Pi from the battery.
- Test the MOSFET with an LED, then the pump.
- Test the pump.
- Start modelling the turret.
- Keep improving the tracking.

## July 17

Tested the MOSFET module by switching an LED on and off through code.

Soldered longer wires onto the pump and tested it. Still need to get a nozzle to see how far it can shoot water.

## July 20

Started modelling the turret in Onshape.

Parts to design or find models for:

- Camera case.
- Mount for the tube and nozzle.
- Bottom enclosure for the electronics.
- Bearing supports for tilting.
- Top section of the base with a gear for panning.

## July 21

Designed the bottom section of the base. Added pegs for the bearings and a hole for the wires to pass through.

## July 22

Designed the top section of the base, along with the gears and bearing holders for tilting.

## July 27

Finished the initial CAD parts in Onshape. Still needed to put everything together in the assembly.

## July 28

Started working on the tracking code again.

Added a dynamic dead zone instead of the fixed 30-pixel one. It now uses 10% of the target’s width or height, with a minimum of 15 pixels and a maximum of 40 pixels.

Also added opening and closing to clean up the red colour mask before selecting a contour. Opening removes small patches of noise, while closing fills small holes and gaps.

## July 29

Added derivative control and experimented with the proportional and derivative constants.

Also made it so the target has to stay inside the dead zone for two seconds before the MOSFET turns on. Used an LED in place of the pump to test this.

## July 30

Finished putting all the CAD parts together in the Onshape assembly.

## August 3

Cleaned up the code. It was mostly one giant while loop, so I split it into functions with names that made it easier to follow and change.

## August — Printing and assembly

Started printing the parts and assembling piece by piece. Had to find a better placement and design for the camera setup.
Assembled using nuts and bolts.
Also tested the pump mechanism with the mosfet and bought a nozzle which I designed around.

## August 27

Tested the assembled turret. The tracking worked well, but the water side still needs work.

Water sometimes dripped onto the base plate. For the next version, I want the nozzle to stick out past the front of the base.

The water also did not shoot as far as I wanted. I still need to work out what is limiting the range before deciding what to change.
