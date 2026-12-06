# Patch research notes (2026-11-24)

These notes come from the parts research for Patch, checked against manufacturers' docs. Prices are US retail at
quantity 1, from SparkFun, Adafruit, DFRobot, Seeed and RobotShop. Parts are in `kit/parts.yaml`.

## Why XRP

The [SparkFun XRP kit](https://www.sparkfun.com/experiential-robotics-platform-xrp-kit.html) ($119.95) was the only
no-solder option found with all of these on one board (RP2350B):
- two encoder motors;
- four servo ports;
- a built-in gyro;
- two separate Qwiic buses;
- Wi-Fi and Bluetooth.

The snap-together chassis, a servo, an ultrasonic sensor and a line sensor come in the box. Kids code in XRPCode in
Chrome or Edge: blocks that turn into MicroPython. It's open source, from SparkFun and WPI, so it won't be orphaned
the way littleBits and LEGO SPIKE were.

## The order of the missions

The best moments land early: the claw (Mission 2), voice (Mission 3) and AI camera (Mission 6). Every box adds a
real part. The claw and sumo wedge swap on one front mount as "loadouts", and the pen drops in between the wheels,
so every skill stays usable. Two ideas were cut:
- a game controller, which likely uses Bluetooth Classic, and MicroPython can't pair with that;
- a $32 8×8 laser imager.

## Power

Six rechargeable AAs drive Patch, and a USB "nest" runs it at the desk. Four NiMH cells sit right at XRP's 4.8 V
minimum, and XRP's own FAQ names low batteries as the top cause of Bluetooth drops. So the default is a 6×AA holder
(7.2 V). Desk Pet Mode runs on the USB nest, so the batteries are only for driving.

## Computers

Patch works on Windows, Mac and Chromebook with Chrome or Edge, but not iPad. XRPCode needs Web Serial or Web
Bluetooth, which Safari doesn't have. School-managed Chromebooks may block both by policy, so test on a managed
device.

## Wiring

**XRP controller ports**

| Port | Used by | From |
|---|---|---|
| Motor L / R (encoders) | Drive motors | Mission 1 |
| Rangefinder port | Ultrasonic sensor | Mission 1 |
| Line port | Line sensor, also the table-edge detector | Mission 1 |
| Servo 1 (Box 1 servo) | Claw lift, or pen lift in Mission 5 | Mission 2 |
| Servo 2 | Claw grip | Mission 2 |
| Servo 3 | Laser scanner sweep | Mission 9 |
| Servo 4 (5 V only) | AI camera power | Mission 6 |
| Spare-pin harness (keyed) | RGB bar, IR receiver, IR blaster, bump switches | Missions 4–8 |

The spare pins (GPIO 12–19) are on a female 2×20 header. A keyed harness in Box 1 replaces loose jumper wires,
which a 10-year-old will knock out.

**Two Qwiic buses.** The laser distance sensor and the color sensor both use address 0x29, and the color sensor
can't be readdressed, so they go on different buses.

| Bus | Device | Address |
|---|---|---|
| Qwiic 0 | OLED eyes (Grove) | 0x3C |
| Qwiic 0 | Buzzer | to confirm |
| Qwiic 0 | Color sensor (TCS34725) | 0x29 |
| Qwiic 0 | Voice module (DF2301Q) | 0x64 |
| Qwiic 1 | Laser distance (VL53L1X) | 0x29 |
| Qwiic 1 | AI camera data (HuskyLens) | 0x32 |
| Qwiic 1 | Weather sensors (AHT20, VEML7700) | 0x38, 0x10 |

Gravity and Grove parts plug in through $1–2 adapter cables. Standardizing on Qwiic-native parts later would remove
the adapters.

## Similar products

Almost nobody does "one robot, a new skill every month":
- **GoBox (GoPiGo):** $219 up front, then $24 a month for 12 sensor boxes. Ages 13+, built on a Raspberry Pi.
- **CrunchLabs Hack Pack:** a separate robot every other month, about $400 a year, ages 14+.
- **mBot2 add-on packs** ($70–80) and **ROBOTIS DREAM** levels ($120 each) grow one robot in bigger steps.
- **LEGO SPIKE:** sales ended in June 2026.

## Rules, if anyone ever sells it

Open Crates doesn't sell kits. Families buy off-the-shelf parts themselves. If anyone ever sells Patch as a kit for
ages 12 and under, it becomes a children's product under US law:
- third-party testing at a CPSC-accepted lab;
- a Children's Product Certificate;
- tracking labels;
- ASTM F963 toy safety, including the printed parts.

Any account or leaderboard for kids under 13 falls under COPPA, which is why ghost races use shared codes instead of
accounts.

## Name

"Patch" fits because every month you patch in an upgrade. It needs a trademark check in toys and educational kits:
Patch is also a local-news site and a few software brands. Backup names: Sprocket, Cog.

## Bench tests to run on a real build

1. **Battery life on 6×AA.** Confirm the 6×AA holder fits the chassis (it's molded for 4×AA). Then run a fully
   loaded Mission 12 robot, time it, and confirm there are no brownouts or Bluetooth drops.
2. **USB nest.** Confirm XRP runs its logic, OLED and sensors on USB power alone for Desk Pet Mode, that the motors
   stay off on the nest, and that the 5 V servo rail powers the camera on USB.
3. **Computers.** Program it from a personal Chromebook, a school-managed one, Windows and Mac.
4. **AI camera power.** Power the HuskyLens from a 5 V servo header and talk to it over Qwiic. Measure the draw
   (about 320 mA) during face tracking.
5. **Part detector.** Scan both Qwiic buses at boot and trigger the "new part" reaction for every Qwiic module.
   Servo, IR and printed parts unlock with a code on the mission card.
6. **Voice while driving.** Motor noise defeats the voice module, so test the "stop, then listen" pattern, and how
   well trained words work for other family members.
7. **Front tool mount.** Swap the claw, pen and wedge in under a minute with no tools, and check the servo can lift
   a cube.
8. **Weight and balance.** Weigh the full Mission 12 robot and check the two small motors still climb the stunt ramp.
9. **Table-edge safety.** Confirm the line sensor stops Patch at a desk edge every time.
10. **Kid build times.** Time a 10-year-old on every box, and keep each build to about an hour.
