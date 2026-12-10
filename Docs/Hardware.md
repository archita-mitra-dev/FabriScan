
# MARUTI FABRISCAN
## Hardware Engineering & Industrial Vision Hardware Specification

**Project:** Maruti FabriScan — Edge Automated Optical Inspection System  
**Document Type:** Hardware Engineering Specification  
**System Domain:** Industrial Machine Vision / Automated Optical Inspection / Edge Computing / Production-Line Rejection  
**Primary Environment:** Automotive Press Shop / Steel Sheet Inspection  
**Deployment Model:** On-premise, industrial LAN, air-gapped operation  
**Document Status:** Engineering Design Specification  
**Basis:** Maruti FabriScan Software Requirements Specification (SRS)

---

# 1. Document Purpose

This document defines the complete physical hardware architecture for the **Maruti FabriScan** automated optical inspection system.

The objective is not merely to specify a camera and a computer. The hardware system must be engineered as a complete industrial inspection chain:

```text
                    MATERIAL / PANEL
                           │
                           ▼
                 ┌──────────────────┐
                 │ OPTICAL FIELD     │
                 │ OF VIEW           │
                 └────────┬─────────┘
                          │
                ┌─────────▼─────────┐
                │ INDUSTRIAL CAMERA │
                └─────────┬─────────┘
                          │
                    USB 3.0 / RTSP
                          │
                          ▼
                ┌───────────────────┐
                │ EDGE COMPUTE HOST │
                │ PANEL PC / PC     │
                └─────────┬─────────┘
                          │
                  AI / IMAGE PROCESSING
                          │
                          ▼
                ┌───────────────────┐
                │ QUALITY DECISION  │
                └─────────┬─────────┘
                          │
                    Ethernet / USB
                          │
                          ▼
                ┌───────────────────┐
                │ CONTROL GATEWAY   │
                │ PLC / MCU / GPIO  │
                └─────────┬─────────┘
                          │
                    24 VDC DIGITAL
                          │
                          ▼
                ┌───────────────────┐
                │ RELAY / SOLENOID  │
                └─────────┬─────────┘
                          │
                          ▼
                  PNEUMATIC EJECTOR
                          │
                          ▼
                   DEFECTIVE PANEL
```

The hardware design must therefore satisfy five major engineering objectives:

1. **Acquire sufficiently high-quality images.**
2. **Maintain deterministic image-processing performance.**
3. **Provide stable illumination and optical geometry.**
4. **Transmit a rejection command to the production line reliably.**
5. **Operate continuously in an industrial environment without requiring proprietary smart-camera hardware.**

The SRS explicitly requires operation without specialized proprietary industrial smart cameras and requires the core system to operate in an isolated factory LAN.

---

# 2. Requirement Classification

Throughout this document, requirements are classified as follows.

### [SRS-MUST]

A requirement explicitly stated as mandatory by the provided SRS.

### [SRS-SHOULD]

A requirement explicitly identified as recommended/desired by the SRS.

### [PROPOSED]

An engineering recommendation added to make the SRS implementable as a complete hardware system.

It is not itself an SRS contractual requirement unless formally approved.

### [OPTIONAL]

An alternative implementation that may be used depending on plant conditions.

### [FUTURE]

A capability that may be added later and is intentionally outside the minimum implementation.

This distinction is important because the SRS specifies interfaces and performance targets, but it does not specify every manufacturer, lens, enclosure, connector, cable, power supply, mounting bracket, relay model, or pneumatic component.

---

# 3. Hardware System Scope

The FabriScan hardware system consists of the following major subsystems:

1. Industrial vision camera
2. Camera lens
3. Camera mounting assembly
4. Inspection enclosure / optical hood
5. Industrial lighting system
6. Lighting controller
7. Edge compute host
8. Display / operator terminal
9. Industrial Ethernet infrastructure
10. Camera communication infrastructure
11. Rejection-control gateway
12. Digital relay interface
13. PLC interface
14. Pneumatic actuator interface
15. Pneumatic ejector assembly
16. 24 VDC industrial power system
17. DC/DC conversion where required
18. Electrical protection
19. Grounding and shielding
20. Emergency/line-interrupt interface
21. Calibration target
22. Hardware timing / synchronization infrastructure
23. Environmental protection
24. Hardware diagnostic interfaces
25. Service and maintenance interfaces
26. Spare-parts architecture

The SRS identifies the principal physical interfaces as:

- UVC 1.5 or GigE Vision camera interface
- USB / RTSP camera acquisition
- diffuse white LED/ring illumination
- digital relay interface
- USB-to-relay or GPIO gateway
- 24 VDC industrial signal path.

---

# 4. Hardware Technology Stack

## 4.1 Primary Hardware Stack

The recommended baseline stack is:

| Layer | Technology |
|---|---|
| Inspection camera | Industrial USB 3.0 or GigE Vision camera |
| Minimum image resolution | 1280 × 720 |
| Minimum frame rate | 30 FPS |
| Camera protocol | UVC 1.5 / GigE Vision |
| IP-camera transport | RTSP |
| Edge host | Industrial Panel PC / Industrial Mini PC |
| CPU baseline | Intel Core i5 8th Gen+ or AMD Ryzen 5 |
| System RAM | Minimum 8 GB |
| Operating system | Ubuntu 22.04 LTS for server/gateway environment |
| Runtime | Docker Engine 24+ |
| Display | Industrial monitor / panel PC display |
| Lighting | Diffuse white LED array / ring light |
| Lighting geometry | Fixed relative to camera and inspection plane |
| Camera connection | USB 3.0 or Gigabit Ethernet |
| Control network | Industrial Ethernet |
| Actuator gateway | PLC / industrial MCU / GPIO gateway |
| Digital control | 24 VDC |
| Relay interface | USB-to-relay or GPIO relay interface |
| Pneumatic actuator | Solenoid-operated pneumatic ejector |
| Control protocol | WebSocket / local TCP to gateway |
| Physical actuator signal | Digital 24 VDC |
| Calibration | Pixel-per-mm calibration target |
| Enclosure | Industrial protective enclosure |
| Power | Industrial 24 VDC supply |

The SRS establishes the baseline host as an industrial Panel PC or technician laptop with Intel Core i5 8th Gen+ or AMD Ryzen 5 and 8 GB RAM. It also specifies Ubuntu 22.04 LTS/Docker 24+ for the server/gateway environment.

---

# 5. Hardware Architecture

## 5.1 Logical Hardware Architecture

The complete hardware architecture should be divided into four zones.

### Zone A — Optical Inspection Zone

Contains:

- camera
- lens
- lighting
- camera bracket
- optical hood
- inspection-plane reference
- calibration target location

### Zone B — Edge Processing Zone

Contains:

- industrial computer
- SSD
- RAM
- network interface
- USB controller
- display
- keyboard/mouse where required

### Zone C — Industrial Control Zone

Contains:

- PLC or gateway
- relay interface
- digital input/output modules
- emergency/line-interrupt interface
- actuator communication interface

### Zone D — Pneumatic/Rejection Zone

Contains:

- compressed-air supply
- filter
- regulator
- pressure gauge
- solenoid valve
- pneumatic tubing
- ejector/nozzle
- mechanical mounting
- defective-panel collection mechanism

---

# 6. Camera Subsystem

## 6.1 Camera Requirement

### [SRS-MUST]

The system shall accept:

- local `MediaDevices.getUserMedia`
- USB industrial sensor/camera
- IP camera through RTSP-to-WebRTC/WebSocket bridge

The baseline acquisition requirement is:

```text
Resolution: ≥ 1280 × 720
Frame rate: ≥ 30 FPS
```

This is directly specified by FR-ACQ-01.

---

# 7. Industrial Camera Selection

## 7.1 Camera Type

The preferred camera should be an industrial machine-vision camera rather than a consumer webcam.

### [PROPOSED]

Preferred characteristics:

- global shutter
- USB 3.0 or GigE Vision
- monochrome or color depending on defect contrast
- hardware-trigger capability
- exposure control
- gain control
- fixed frame rate
- region-of-interest support
- timestamp support
- industrial connector
- locking connector where possible
- metal housing
- vibration-resistant mounting
- continuous-duty operation

---

# 8. Global Shutter Requirement

## 8.1 Why Global Shutter Matters

The production material can move continuously.

At a conveyor velocity of:

```text
v = 1.2 m/s
```

a rolling-shutter camera may expose different rows at different moments.

That creates geometric distortion.

For machine vision, this can cause:

- diagonal deformation
- stretched scratches
- distorted defect boundaries
- inconsistent area calculation
- inaccurate pixel-to-mm conversion

### [PROPOSED]

Use a **global-shutter industrial camera** whenever the moving material can produce measurable motion distortion.

---

# 9. Camera Resolution

The SRS establishes:

```text
Minimum: 1280 × 720
Minimum frame rate: 30 FPS
```

However, resolution must be evaluated together with:

- field of view
- required defect size
- pixel density
- working distance
- lens focal length
- sensor size.

A camera with a very high resolution is not automatically better if the optical system is poorly designed.

---

# 10. Pixel Density

The hardware team must calculate:

```text
pixels_per_mm = image_width_pixels / physical_width_of_FOV_mm
```

Example:

If:

```text
Image width = 1280 pixels
Physical FOV = 640 mm
```

then:

```text
pixels/mm = 1280 / 640
          = 2 pixels/mm
```

The system's physical calibration parameter is represented by `K`, the pixels-per-millimeter ratio.

The SRS defines defect area as:

\[
A_{defect} =
\frac{\sum_{(x,y)\in M}1}{K^2}
\]

where `M` is the set of positive pixels in the defect mask.

Therefore, the camera/lens combination directly affects the accuracy of physical defect measurements.

---

# 11. Camera Sensor

## 11.1 Preferred Sensor Characteristics

### [PROPOSED]

The sensor should provide:

- adequate quantum efficiency
- low read noise
- stable exposure
- global shutter
- sufficient dynamic range
- stable temperature characteristics

For metallic sheet inspection, a monochrome camera can be considered when defects are primarily texture/contrast based.

A color camera should be selected when:

- oxide color matters
- contamination has chromatic differences
- patches have color signatures
- surface treatment produces useful color information.

---

# 12. Camera Exposure

Exposure must be controlled to prevent motion blur.

The relationship is:

\[
motion\ blur \approx velocity \times exposure\ time
\]

For example, at:

```text
velocity = 1.2 m/s
```

and:

```text
exposure = 1 ms
```

the material travels approximately:

```text
1.2 × 0.001 = 0.0012 m
= 1.2 mm
```

during exposure.

That may be unacceptable depending on defect size.

Therefore:

### [PROPOSED]

Use a sufficiently short exposure time and compensate with:

- higher illumination
- wider lens aperture where appropriate
- sensor gain where necessary.

The final exposure must be experimentally validated on the real production line.

---

# 13. Camera Gain

Camera gain amplifies sensor output.

Excessive gain introduces:

- noise
- false texture
- unstable segmentation
- inconsistent defect boundaries.

### [PROPOSED]

Use the lowest gain that produces adequate signal.

The production configuration should store:

```text
camera_gain
camera_exposure_us
camera_gamma
camera_white_balance
camera_frame_rate
camera_resolution
```

as versioned configuration parameters.

---

# 14. Camera Mounting

The camera shall be mounted on a rigid structure.

### Required characteristics:

- no free play
- no flexible consumer tripod
- vibration-resistant
- repeatable mounting position
- lockable adjustment
- cable strain relief
- access for maintenance

Recommended components:

- aluminum extrusion profile
- machine-vision camera bracket
- slotted mounting plate
- stainless-steel fasteners
- vibration-resistant washers
- cable clamps
- flexible conduit.

---

# 15. Camera Working Distance

Working distance is the distance between:

```text
front lens reference
```

and

```text
inspection plane.
```

It determines:

- field of view
- image scale
- lens selection
- depth of field.

The exact working distance is not specified by the SRS and therefore must be determined during optical commissioning.

---

# 16. Lens Subsystem

The camera body alone is insufficient.

The lens must be specified as an independent engineering component.

## 16.1 Lens Parameters

Specify:

- focal length
- sensor format compatibility
- aperture
- minimum focusing distance
- distortion
- image circle
- mount type
- working distance
- depth of field.

---

# 17. Lens Selection Procedure

Use the following process:

### Step 1 — Determine physical FOV

Measure:

```text
inspection width
inspection height
```

### Step 2 — Determine camera sensor dimensions

Obtain:

```text
sensor width
sensor height
```

### Step 3 — Determine working distance

Measure:

```text
camera → inspection plane
```

### Step 4 — Calculate approximate focal length

For a simplified horizontal relationship:

\[
f = \frac{sensor\ width \times working\ distance}{FOV}
\]

The actual selection should then be validated using the lens manufacturer's optical calculator.

---

# 18. Lens Aperture

The aperture determines:

- light throughput
- depth of field
- image sharpness
- optical aberration.

Too wide an aperture can reduce depth of field.

Too narrow an aperture reduces light.

### [PROPOSED]

The production lens should operate in a stable middle aperture range rather than permanently at its extreme open/closed position.

---

# 19. Optical Distortion

Distortion can affect physical measurements.

For defect-area measurement, optical distortion should be characterized.

### [PROPOSED]

Perform a calibration test using a precision grid target.

Measure:

- center distortion
- corner distortion
- horizontal scale
- vertical scale.

If required, implement lens-distortion correction.

---

# 20. Camera Interface

The SRS explicitly supports:

### USB Video Class

or

### GigE Vision

and identifies communication through RTSP/HTTP in the hardware interface section.

---

# 21. USB 3.0 Camera Architecture

For USB:

```text
Camera
  │
  │ USB 3.0
  ▼
Industrial PC USB 3.x port
  │
  ▼
Operating System
  │
  ▼
Browser / Acquisition Layer
```

### Important implementation details

Use:

- short industrial-grade USB cable
- shielded cable
- locking connector where supported
- cable strain relief
- dedicated USB controller where possible.

Avoid routing the USB cable parallel to high-current motor/solenoid wiring for long distances.

---

# 22. GigE Vision Architecture

For Ethernet cameras:

```text
Camera
  │
  │ Ethernet
  ▼
Industrial Ethernet Switch
  │
  ├── Edge PC
  ├── PLC
  └── Control Gateway
```

### [PROPOSED]

Prefer a managed industrial Ethernet switch if the plant network requires:

- VLANs
- diagnostics
- port monitoring
- QoS
- redundant power.

---

# 23. RTSP Architecture

If the camera exposes RTSP:

```text
IP Camera
    │
    │ RTSP
    ▼
RTSP Receiver / Bridge
    │
    ▼
WebRTC / WebSocket
    │
    ▼
Browser
```

The bridge should not unnecessarily increase latency.

Every additional buffering stage must be evaluated against the SRS's total latency limit.

---

# 24. Camera Buffering

Large buffers are dangerous for real-time inspection.

A buffer may contain frames that are already physically obsolete.

### [PROPOSED]

Use bounded buffers.

The acquisition subsystem should know:

```text
frame_capture_timestamp
frame_sequence_number
frame_arrival_timestamp
```

and reject stale frames when necessary.

---

# 25. Frame Timestamping

Each frame should have:

- camera timestamp if available
- acquisition timestamp
- processing timestamp
- decision timestamp
- actuator-command timestamp.

This enables latency analysis.

---

# 26. Lighting Subsystem

Lighting is one of the most important parts of the entire hardware system.

The SRS explicitly specifies:

> Diffuse white LED array / Ring light

with the purpose of reducing specular glare on bare sheet metal.

---

# 27. Why Lighting Is Critical

The AI model sees pixels, not physical defects.

Therefore:

```text
Bad lighting
      ↓
bad image
      ↓
bad segmentation
      ↓
wrong area
      ↓
wrong severity
      ↓
wrong rejection decision
```

A high-quality AI model cannot reliably compensate for uncontrolled optical conditions.

---

# 28. Lighting Type

Preferred baseline:

### Diffuse white LED array

Alternative:

### Machine-vision ring light

The light should provide:

- uniform illumination
- stable color temperature
- low flicker
- continuous-duty operation
- sufficient intensity
- controlled reflection.

---

# 29. Lighting Geometry

The light must be positioned according to the defect physics.

Possible configurations:

```text
Camera
   │
   ▼
 [LIGHT]
   ↓↓↓↓↓
=================
 STEEL SURFACE
=================
```

or:

```text
      CAMERA
        │
        ▼
   ┌─────────┐
   │ RING LED│
   └─────────┘
       ↓↓↓
====================
     MATERIAL
====================
```

The final arrangement must be experimentally selected to maximize contrast for:

- scratches
- inclusions
- patches
- pits
- scale
- crazing.

---

# 30. Specular Reflection Control

Bare steel can behave like a mirror.

A point light can create:

```text
bright reflection
       ↓
saturated pixels
       ↓
false defect
```

Therefore:

### [SRS-MUST]

Use diffuse white illumination to minimize specular glare.

### [PROPOSED]

Use:

- diffuser material
- dome/diffuse ring
- angled illumination
- optical hood
- controlled background.

---

# 31. LED Driver

The LED should not be powered directly from an uncontrolled source.

Use an appropriate LED driver.

Specify:

- input voltage
- output current
- thermal capacity
- PWM capability if needed
- flicker characteristics
- EMI behavior.

### [PROPOSED]

For a vision-critical application, avoid low-quality PWM drivers that introduce visible intensity oscillation at camera exposure frequencies.

---

# 32. Lighting Synchronization

Where hardware supports it, the lighting can be synchronized with camera exposure.

Architecture:

```text
Camera Trigger
      │
      ▼
Lighting Controller
      │
      ▼
LED ON
      │
      ▼
Exposure
      │
      ▼
LED OFF
```

This can improve:

- motion-free imaging
- brightness
- energy efficiency
- consistency.

This is a proposed enhancement and is not explicitly required by the SRS.

---

# 33. Optical Enclosure / Hood

The inspection zone should preferably have an enclosure or hood.

Purpose:

- block ambient light
- prevent direct sunlight
- reduce operator shadow
- reduce fluorescent-light variation
- prevent accidental camera movement
- reduce dust contamination.

Recommended construction:

- aluminum profile
- opaque panels
- black interior surface
- service door
- camera mounting plate
- LED mounting brackets.

---

# 34. Ambient-Light Management

The SRS also specifies dynamic histogram equalization as a software-side recommendation.

Hardware should still minimize the problem.

The correct engineering approach is:

```text
Hardware optical control
        +
controlled illumination
        +
software normalization
```

rather than relying exclusively on image-processing compensation.

---

# 35. Edge Compute Host

## 35.1 SRS Baseline

The SRS specifies:

- Industrial Panel PC or standard technician laptop
- Intel Core i5 8th Gen+
- AMD Ryzen 5
- 8 GB RAM.

The system is intended to run the perception and alerting stack without specialized proprietary smart-camera hardware.

---

# 36. Recommended Edge PC Architecture

### [PROPOSED]

Recommended industrial computer:

```text
CPU
 ├── Intel Core i5 / equivalent
 ├── 4+ physical cores preferred
 └── modern SIMD support

RAM
 └── 16 GB recommended

Storage
 └── 512 GB SSD minimum recommended

Network
 ├── 1 × Ethernet
 └── optional second Ethernet

USB
 ├── USB 3.x camera
 ├── USB service port
 └── optional relay interface

Display
 └── HDMI/DisplayPort

Power
 └── industrial 24 VDC or protected AC input
```

The 16 GB RAM and 512 GB SSD values are **[PROPOSED]** engineering recommendations; the SRS minimum explicitly states 8 GB RAM.

---

# 37. CPU

CPU responsibilities include:

- browser runtime
- WebAssembly
- image acquisition
- preprocessing
- UI rendering
- communication
- reporting
- local services.

The SRS requires INT8 WebAssembly inference latency of ≤35 ms on the stated benchmark node.

Therefore CPU performance must be benchmarked with the actual application rather than selected solely from the CPU model name.

---

# 38. RAM

Minimum:

```text
8 GB
```

Recommended:

```text
16 GB
```

Potential allocation:

```text
Operating system       2–4 GB
Browser                2–4 GB
WASM/model             1–2 GB
Image buffers          1–3 GB
Application/services   1–2 GB
Safety margin          remaining
```

The exact allocation must be measured during the eight-hour endurance test.

---

# 39. Storage

### [PROPOSED]

Use an industrial or high-endurance SSD.

Recommended capacity:

```text
≥ 512 GB
```

The SSD may store:

- OS
- Docker images
- application binaries
- logs
- inspection metadata
- temporary evidence
- reports
- configuration
- audit data.

Do not continuously write every raw camera frame to the SSD unless explicitly required.

Continuous high-volume video recording can create unnecessary storage wear.

---

# 40. SSD Endurance

Select based on:

- TBW rating
- write endurance
- temperature rating
- power-loss behavior.

For an industrial deployment, storage failure must not cause loss of the inspection control path.

---

# 41. GPU Requirement

The SRS specifically targets browser-based WebAssembly execution rather than requiring a dedicated industrial GPU.

Therefore:

### [SRS-MUST]

The architecture must not depend on a proprietary industrial vision accelerator.

### [PROPOSED]

An integrated GPU supporting:

- WebGL
- WebGPU where available

is useful for the browser-based rendering pipeline.

A discrete GPU may be used for development or higher-end configurations but should not become an unnecessary production dependency unless formally approved.

---

# 42. Industrial Display

The operator needs a display capable of showing:

- live camera
- segmentation overlay
- FTR
- PPM
- defect classification
- severity
- rejection state
- controls.

### [PROPOSED]

Use:

- 15–24 inch industrial display/panel PC
- 1080p minimum
- anti-glare surface
- high brightness
- capacitive touch optional
- VESA mounting
- industrial temperature rating.

---

# 43. Operator Input Hardware

Depending on the deployment:

- touchscreen
- industrial keyboard
- industrial mouse
- physical acknowledgement button
- emergency stop hardware where required by plant safety design.

The physical emergency-stop system must not depend on browser software.

---

# 44. Network Architecture

Recommended network:

```text
                 ┌─────────────────┐
                 │ Industrial      │
                 │ Ethernet Switch │
                 └───────┬─────────┘
                         │
       ┌─────────────────┼────────────────┐
       │                 │                │
       ▼                 ▼                ▼
   Edge PC           Camera           PLC/Gateway
       │
       ▼
   Local Display
```

The inspection system should operate inside an isolated plant network.

The SRS explicitly requires deterministic air-gapped operation without outbound Internet connectivity.

---

# 45. Ethernet Switch

### [PROPOSED]

Use an industrial managed Ethernet switch when the deployment requires multiple network devices.

Minimum characteristics:

- Gigabit Ethernet
- industrial temperature range
- DIN-rail mounting
- 24 VDC power
- status LEDs
- surge tolerance appropriate to industrial environment.

Recommended features:

- VLAN support
- port mirroring
- SNMP
- QoS
- redundant power input.

---

# 46. Network Segmentation

Recommended logical segmentation:

```text
VLAN / Network A
Inspection Camera

VLAN / Network B
FabriScan Application

VLAN / Network C
PLC / Control

VLAN / Network D
Plant Management
```

Actual segmentation depends on plant IT/OT policy.

The FabriScan system should not require public Internet access.

---

# 47. Rejection Control Architecture

The rejection system is a safety-critical physical interface.

The SRS requires an active-high rejection signal within ≤20 ms over a dedicated WebSocket or local TCP connection to the line PLC/actuator gateway.

Recommended architecture:

```text
AI Decision
    │
    ▼
FabriScan Application
    │
    │ WebSocket / TCP
    ▼
Control Gateway
    │
    │ GPIO / Industrial I/O
    ▼
Relay / PLC Output
    │
    │ 24 VDC
    ▼
Solenoid Valve
    │
    ▼
Pneumatic Ejector
```

---

# 48. Control Gateway

The gateway converts a software command into a physical industrial signal.

Possible implementation:

### Option A — PLC

Preferred for plant integration.

### Option B — Industrial embedded computer

Useful when a PLC interface is not available.

### Option C — Raspberry Pi / ESP32

The SRS explicitly mentions Raspberry Pi/ESP32 GPIO as a possible interface.

However:

### [PROPOSED]

For production deployment, use an industrial-rated controller wherever plant safety and reliability requirements demand it.

A hobby-grade development board should not automatically be treated as a safety-rated industrial controller.

---

# 49. USB-to-Relay Interface

The SRS permits a USB-to-relay module using an FTDI interface.

Architecture:

```text
Industrial PC
     │
   USB
     │
     ▼
FTDI USB Interface
     │
     ▼
Relay Board
     │
     ▼
24 VDC Control
```

The relay board must be selected according to:

- coil voltage
- contact voltage
- contact current
- isolation
- switching frequency
- inductive-load capability.

---

# 50. GPIO Interface

The alternative architecture is:

```text
Application
    │
 Ethernet / USB
    ▼
Raspberry Pi / ESP32
    │
 GPIO
    ▼
Optocoupler
    │
    ▼
Industrial Relay
    │
    ▼
24 VDC Solenoid
```

The GPIO must not directly drive a 24 V solenoid.

---

# 51. Electrical Isolation

Use galvanic isolation between:

```text
computer electronics
```

and:

```text
industrial 24 V control circuit.
```

Preferred techniques:

- optocoupler
- isolated digital I/O
- industrial relay
- isolated DC/DC converter.

---

# 52. Relay Selection

The relay must be sized for the actual load.

Specify:

```text
coil voltage
contact voltage
contact current
DC switching rating
inductive-load rating
isolation voltage
mechanical life
electrical life
```

If the solenoid current exceeds relay capability, use an appropriate intermediate contactor/relay.

---

# 53. Pneumatic System

The physical rejection mechanism consists of:

```text
Compressed Air
      │
      ▼
Filter
      │
      ▼
Regulator
      │
      ▼
Pressure Gauge
      │
      ▼
Solenoid Valve
      │
      ▼
Flow Control
      │
      ▼
Pneumatic Cylinder / Air Nozzle
      │
      ▼
Defective Panel
```

---

# 54. Solenoid Valve

The solenoid valve must match:

- supply pressure
- required flow
- actuation time
- coil voltage
- duty cycle
- tubing size
- valve type.

### [PROPOSED]

For a fast ejector, response time must be measured experimentally.

The software's 20 ms dispatch target does not mean the physical panel will move in 20 ms.

The complete chain is:

```text
AI decision
+
communication
+
PLC processing
+
output switching
+
valve response
+
air pressure build-up
+
mechanical movement
```

This entire chain must be validated.

---

# 55. Pneumatic Ejector

The ejector can be implemented as:

### Option A

Pneumatic cylinder.

### Option B

High-speed air blast nozzle.

### Option C

Mechanical diverter mechanism.

The final selection depends on:

- panel mass
- conveyor speed
- panel spacing
- defect location
- available compressed air
- required force.

The SRS specifically identifies a pneumatic ejector interlock.

---

# 56. Rejection Timing

The SRS provides:

```text
Frame acquisition → rejection relay ≤80 ms
```

and:

```text
Rejection signal dispatch ≤20 ms
```

The SRS performance budget identifies:

```text
Frame capture             16.6 ms
Spatial preprocessing      4.2 ms
YOLOv8-Seg WASM           32.5 ms
Contour/area               3.8 ms
WebSocket                  4.5 ms
PLC relay                  3.4 ms
--------------------------------
Total                     65.0 ms
Target                    <80 ms
```

This budget must be treated as an end-to-end hardware/software timing contract.

---

# 57. Physical Distance and Rejection Timing

The physical position of the ejector matters.

At:

```text
v = 1.2 m/s
```

and total processing delay:

```text
80 ms
```

material travels:

\[
d = vt
\]

\[
d = 1.2 \times 0.080
\]

\[
d = 0.096m
\]

Therefore:

```text
≈96 mm
```

of material movement occurs during an 80 ms delay.

This means camera-to-ejector geometry must provide sufficient physical distance and timing margin.

---

# 58. Camera-to-Ejector Distance

The engineering team must measure:

```text
D = physical distance between inspection reference point
    and rejection point
```

Then calculate:

\[
t_{travel} = \frac{D}{v}
\]

The rejection command must arrive sufficiently before the defective panel reaches the ejector.

---

# 59. Conveyor Encoder

### [PROPOSED]

For higher-precision rejection, install a conveyor encoder.

The encoder provides:

```text
conveyor movement
       ↓
encoder pulses
       ↓
physical displacement
       ↓
rejection timing
```

This is more robust than relying exclusively on an assumed conveyor speed.

The SRS provides conveyor speed in the inspection record, but it does not explicitly require an encoder.

---

# 60. Encoder Interface

Possible interfaces:

- incremental encoder
- A/B quadrature encoder
- industrial high-speed counter
- PLC high-speed input.

Recommended parameters:

- pulses/revolution
- wheel diameter
- pulses/mm
- maximum frequency
- electrical level
- isolation.

---

# 61. Panel Presence Sensor

### [PROPOSED]

Use a photoelectric sensor or equivalent panel-presence sensor.

Purpose:

- identify panel arrival
- synchronize inspection
- prevent false triggers
- identify panel boundaries
- verify rejection event.

Typical architecture:

```text
Panel
  ↓
Photoelectric Sensor
  ↓
PLC / Gateway
  ↓
Inspection Trigger
```

---

# 62. Hardware Triggering

If the production process requires deterministic frame capture:

```text
Panel Sensor
    │
    ▼
Camera Trigger
    │
    ▼
Image Capture
```

Hardware triggering can reduce uncertainty compared with purely software-driven frame selection.

This is a proposed enhancement because the SRS does not mandate a trigger sensor.

---

# 63. Power System

## 63.1 Main Power Architecture

Recommended:

```text
AC Mains
   │
   ▼
Industrial PSU
   │
   ▼
24 VDC BUS
   │
   ├── Camera/lighting supply as applicable
   ├── PLC
   ├── Relay
   ├── Sensors
   └── Solenoid
```

Separate regulated supplies may be used for sensitive computing electronics.

---

# 64. 24 VDC Supply

Industrial automation commonly uses 24 VDC.

The supply must be sized for:

```text
PLC current
+
relay current
+
sensor current
+
solenoid current
+
lighting current
+
margin
```

Recommended engineering margin:

### [PROPOSED]

At least 20–30% above calculated continuous load, subject to the PSU manufacturer's derating rules and plant standards.

---

# 65. Power Budget

Create a hardware power table.

Example:

| Device | Voltage | Current | Power |
|---|---:|---:|---:|
| PLC/gateway | 24 V | 0.5 A | 12 W |
| Camera | 12/24 V or USB | manufacturer-specific | manufacturer-specific |
| Lighting | 24 V | manufacturer-specific | manufacturer-specific |
| Relay | 24 V | manufacturer-specific | manufacturer-specific |
| Solenoid | 24 V | manufacturer-specific | manufacturer-specific |
| Sensors | 24 V | manufacturer-specific | manufacturer-specific |

Do not fabricate final current values before selecting actual hardware.

---

# 66. Electrical Protection

The hardware cabinet should include appropriate:

- miniature circuit protection
- DC fusing
- surge protection
- reverse-polarity protection where appropriate
- overcurrent protection
- terminal blocks
- disconnect switch.

Final protection must follow plant electrical standards and the selected component datasheets.

---

# 67. Grounding

All exposed conductive hardware should be grounded according to the plant electrical standard.

Ground:

- cabinet
- mounting structure where required
- shield termination according to EMC design
- industrial power supply PE connection.

Do not casually connect signal grounds and protective earth without considering the equipment architecture.

---

# 68. Cable Architecture

Use separate cable routes for:

### Signal cables

- Ethernet
- USB
- sensor signals
- encoder signals.

### Power cables

- 24 VDC
- AC
- solenoid power.

### High-noise cables

- motor cables
- VFD cables
- contactor wiring.

Keep sensitive camera/data cables away from high-noise power wiring wherever practical.

---

# 69. USB Cable Requirements

Recommended:

- USB 3.x certified
- shielded
- appropriate length
- industrial temperature rating
- strain relief.

Avoid excessive cable length.

If the required camera distance is long, GigE Vision may be preferable.

---

# 70. Ethernet Cable

Use industrial Ethernet cable appropriate for:

- plant temperature
- vibration
- bending
- EMI environment.

Typical category:

```text
Cat5e / Cat6 industrial Ethernet
```

with shielded connectors where required.

---

# 71. Connector Management

Every connector should have:

- label
- mating identification
- cable tag
- service documentation.

Example:

```text
CAM-01
CAM-01-PWR
PLC-DO-01
SEN-PANEL-01
ENC-01
LIGHT-01
RELAY-01
```

---

# 72. Hardware Identification

Every physical component should receive an asset ID.

Example:

```text
FBS-CAM-001
FBS-LENS-001
FBS-LIGHT-001
FBS-PC-001
FBS-SW-001
FBS-PLC-001
FBS-RELAY-001
FBS-SOL-001
FBS-SEN-001
```

The IDs should appear on:

- component labels
- electrical drawings
- BOM
- maintenance documentation
- commissioning report.

---

# 73. Calibration Hardware

The optical system requires a physical calibration target.

Possible target:

- precision checkerboard
- dot grid
- machine-vision calibration plate
- certified dimensional reference.

Purpose:

```text
known physical dimension
       ↓
known pixel dimension
       ↓
K = pixels/mm
       ↓
defect area in mm²
```

---

# 74. Pixel-to-Millimeter Calibration

Measure a known physical distance.

Example:

```text
Known physical distance = 100 mm
Detected distance = 800 pixels
```

Then:

\[
K = \frac{800}{100}
= 8\ pixels/mm
\]

Therefore:

\[
K^2 = 64\ pixels/mm^2
\]

If a defect mask contains:

```text
1,280 pixels
```

then:

\[
A =
\frac{1280}{64}
=20\ mm^2
\]

This directly connects hardware optical geometry to the SRS's severity thresholds.

---

# 75. Calibration Procedure

## Step 1

Clean the inspection surface.

## Step 2

Install the calibration target at the exact inspection-plane position.

## Step 3

Capture several images.

## Step 4

Measure the target dimensions in pixels.

## Step 5

Calculate horizontal and vertical scale.

## Step 6

Check whether scale is uniform.

## Step 7

Store:

```text
calibration_id
camera_id
lens_id
K_horizontal
K_vertical
working_distance
timestamp
operator
```

## Step 8

Approve calibration.

---

# 76. Calibration Versioning

Never overwrite calibration silently.

Use:

```text
CAL-0001
CAL-0002
CAL-0003
```

Each calibration should contain:

- creation date
- operator
- reason
- camera serial
- lens serial
- target serial
- K value
- verification result.

---

# 77. Calibration Lock

The physical defect thresholds depend on calibration.

Therefore changing calibration should require controlled authorization.

The broader system already requires Supervisor authorization for modifying physical defect calibration thresholds.

The hardware commissioning process should therefore preserve calibration traceability.

---

# 78. Environmental Conditions

Hardware must be evaluated for:

- temperature
- humidity
- vibration
- dust
- oil mist
- electromagnetic interference
- ambient light
- compressed-air contamination.

The SRS does not specify exact IP rating, temperature, or vibration class, so these must be determined from the actual Maruti production-line environment before procurement.

---

# 79. Enclosure

### [PROPOSED]

Use an industrial enclosure where required.

Possible enclosure characteristics:

- IP54 or higher where justified
- DIN rail
- filtered ventilation
- gland plates
- removable side panels
- grounding point
- service lock.

The exact IP rating must be selected from the actual installation environment.

---

# 80. Thermal Management

The edge computer must remain within manufacturer operating temperature.

Potential cooling approaches:

### Passive

Preferred when computational load allows it.

### Forced air

Use filtered industrial fans.

### Heat pipe

For compact systems.

Avoid uncontrolled consumer PC cooling arrangements in dusty industrial environments.

---

# 81. Thermal Monitoring

Monitor:

```text
CPU temperature
SSD temperature
system temperature
fan status
power status
```

Generate a warning before thermal shutdown.

---

# 82. Vibration Management

Mechanical vibration can move:

- camera
- lens
- lighting
- calibration reference.

That creates apparent calibration drift.

Use:

- rigid brackets
- locking screws
- vibration-resistant mounting
- periodic calibration verification.

---

# 83. Mechanical Reference Datum

The camera mounting system should establish a known reference:

```text
X = horizontal
Y = vertical
Z = optical axis
```

Record:

- camera height
- camera angle
- lens orientation
- inspection-plane height.

---

# 84. Camera Alignment

Alignment procedure:

1. Place calibration target.
2. Verify camera is perpendicular where required.
3. Check horizontal distortion.
4. Check vertical distortion.
5. Verify FOV.
6. Lock mount.
7. Record position.
8. Capture baseline image.

---

# 85. Hardware Failure Modes

The system should explicitly consider:

### Camera disconnected

Result:

```text
No inspection
```

Action:

```text
LINE_INTERRUPT_WARNING
```

The SRS requires a fail-safe warning when the sensor disconnects or browser frame rate falls below 15 FPS.

### Lighting failure

Result:

```text
low-quality image
```

Action:

```text
inspection inhibit / maintenance warning
```

### Network failure

Result:

```text
rejection command unavailable
```

Action:

```text
line-safe state
```

### Relay failure

Result:

```text
actuator not controlled
```

Action:

```text
alarm + physical maintenance response
```

---

# 86. Frame-Rate Health

The system should continuously monitor:

```text
actual FPS
expected FPS
dropped frames
camera reconnect count
frame timestamp gap
```

The SRS specifies a fail-safe warning when browser performance falls below 15 FPS.

Therefore:

```text
FPS >= 30
    → normal

15 <= FPS < 30
    → degraded / investigate

FPS < 15
    → LINE_INTERRUPT_WARNING
```

The exact intermediate behavior is a proposed implementation detail; the `<15 FPS` warning condition comes from the SRS.

---

# 87. Camera Disconnect Detection

Detection methods:

- operating-system device event
- stream timeout
- frame timestamp timeout
- RTSP disconnect
- frame sequence gap.

Recommended heartbeat:

```text
last_frame_timestamp
```

If:

```text
now - last_frame_timestamp > timeout
```

then declare acquisition failure.

---

# 88. Lighting Failure Detection

Possible methods:

### Method A — Photodiode

Measure illumination directly.

### Method B — Image statistics

Monitor:

- mean brightness
- histogram
- saturation percentage
- variance.

### Method C — Both

Preferred.

---

# 89. Relay Feedback

Do not assume:

```text
command sent = actuator activated
```

Where hardware permits, implement feedback:

```text
Command
  ↓
Relay
  ↓
PLC output
  ↓
Feedback input
```

This allows:

```text
command acknowledged
```

to be distinguished from:

```text
command transmitted but actuator not confirmed.
```

---

# 90. Rejection State Machine

Recommended hardware state model:

```text
NORMAL
  │
  ├── defect detected
  ▼
REJECTION_PENDING
  │
  ▼
REJECTION_COMMAND_SENT
  │
  ▼
ACTUATOR_ACTIVE
  │
  ▼
ACTUATOR_COMPLETE
  │
  ▼
REJECTION_VERIFIED
  │
  ▼
NORMAL
```

Failure path:

```text
any state
   │
   ▼
ACTUATION_FAULT
   │
   ▼
LINE_INTERRUPT_WARNING
```

---

# 91. Physical Interlocking

The software should never be the only layer preventing unsafe actuation.

The PLC/control layer should enforce:

```text
Machine enabled
AND
Line enabled
AND
Reject system armed
AND
No maintenance lock
AND
No emergency stop
```

before allowing the actuator.

The exact safety circuit must be designed according to the plant's applicable machinery-safety requirements.

---

# 92. Manual Override Hardware

The SRS provides a manual override function for false rejects.

A robust implementation may include:

```text
Software override button
+
optional physical acknowledge/reset button
```

The physical button should not bypass safety interlocks.

---

# 93. Emergency Stop

Emergency-stop functionality must be implemented as an appropriate physical safety circuit.

Do not implement an emergency stop as:

```text
Browser button
```

alone.

The software may monitor the emergency-stop state, but the physical safety chain must remain independent of the browser application.

---

# 94. Industrial Control Cabinet

A typical cabinet arrangement:

```text
┌───────────────────────────────────────┐
│ MAIN DISCONNECT                       │
├───────────────────────────────────────┤
│ AC PROTECTION                         │
├───────────────────────────────────────┤
│ 24VDC POWER SUPPLY                    │
├───────────────────────────────────────┤
│ PLC / CONTROL GATEWAY                 │
├───────────────────────────────────────┤
│ INDUSTRIAL ETHERNET SWITCH            │
├───────────────────────────────────────┤
│ RELAY / I/O MODULES                   │
├───────────────────────────────────────┤
│ TERMINAL BLOCKS                       │
├───────────────────────────────────────┤
│ SENSOR TERMINALS                      │
├───────────────────────────────────────┤
│ SOLENOID OUTPUT                       │
└───────────────────────────────────────┘
```

---

# 95. DIN Rail Components

Use DIN rail for:

- PLC
- power supply
- terminal blocks
- relays
- circuit protection
- network switch where supported.

This makes the system easier to service.

---

# 96. Terminal Block Naming

Example:

```text
TB1 — 24V+
TB2 — 0V
TB3 — CAMERA POWER
TB4 — LIGHT POWER
TB5 — PANEL SENSOR
TB6 — ENCODER
TB7 — REJECT OUTPUT
TB8 — REJECT FEEDBACK
```

Actual numbering should follow the electrical drawing.

---

# 97. Hardware Bill of Materials

The project should maintain a controlled BOM.

Minimum fields:

| Field | Description |
|---|---|
| Item ID | Internal hardware identifier |
| Part number | Manufacturer part number |
| Description | Component description |
| Manufacturer | Manufacturer |
| Quantity | Required quantity |
| Voltage | Electrical requirement |
| Interface | USB/Ethernet/GPIO/etc. |
| Location | Physical installation location |
| Revision | Hardware revision |
| Criticality | Critical/Important/Standard |
| Spare quantity | Recommended spare |
| Datasheet | Controlled reference |

---

# 98. Example Hardware BOM Structure

```text
FBS-HW-001  Industrial Camera
FBS-HW-002  Machine Vision Lens
FBS-HW-003  Camera Mount
FBS-HW-004  LED Ring/Diffuse Light
FBS-HW-005  LED Driver
FBS-HW-006  Industrial PC
FBS-HW-007  Industrial Display
FBS-HW-008  Ethernet Switch
FBS-HW-009  PLC/Gateway
FBS-HW-010  Relay Module
FBS-HW-011  24VDC Power Supply
FBS-HW-012  Panel Presence Sensor
FBS-HW-013  Encoder
FBS-HW-014  Solenoid Valve
FBS-HW-015  Pneumatic Cylinder/Ejector
FBS-HW-016  Filter-Regulator
FBS-HW-017  Pneumatic Tubing
FBS-HW-018  Calibration Target
FBS-HW-019  Industrial Enclosure
FBS-HW-020  Terminal Blocks
```

Items beyond the camera/light/relay requirements are proposed engineering additions.

---

# 99. Procurement Specification

Each purchased component should have a procurement specification.

For a camera:

```text
Required:
- resolution
- frame rate
- global shutter
- interface
- sensor format
- exposure control
- trigger support
- operating temperature
- connector type
- mounting standard
```

For a light:

```text
Required:
- wavelength/color
- intensity
- dimensions
- voltage
- current
- diffuser
- operating temperature
- controller compatibility
```

For a relay:

```text
Required:
- input voltage
- output voltage
- output current
- isolation
- switching time
- industrial certification
```

---

# 100. Hardware Commissioning Sequence

The installation should follow a controlled sequence.

## Phase 1 — Mechanical Installation

Install:

1. camera bracket
2. camera
3. lens
4. lighting
5. optical hood
6. ejector
7. sensors.

## Phase 2 — Electrical Installation

Install:

1. PSU
2. protection
3. PLC
4. Ethernet
5. relay
6. sensors
7. actuator wiring.

## Phase 3 — Software Connectivity

Verify:

1. camera detected
2. stream available
3. network reachable
4. gateway connected
5. PLC connected
6. relay controllable.

## Phase 4 — Optical Calibration

Perform:

1. focus
2. exposure
3. lighting
4. FOV
5. calibration target
6. K calculation.

## Phase 5 — Timing Validation

Measure:

```text
camera capture
→ preprocessing
→ inference
→ decision
→ WebSocket
→ PLC
→ physical output
```

## Phase 6 — Rejection Validation

Use known test panels.

## Phase 7 — Production Acceptance

Run endurance test.

---

# 101. Focus Procedure

The lens must be focused at the actual inspection plane.

Procedure:

1. stop material.
2. place reference target.
3. position target at production height.
4. set lighting.
5. disable unnecessary automatic camera controls.
6. adjust focus.
7. inspect center.
8. inspect corners.
9. lock focus ring.

---

# 102. Exposure Commissioning

Set:

```text
exposure
gain
illumination
```

in that order.

Prefer increasing illumination before increasing gain.

Reason:

```text
more physical light
→ stronger signal

more electronic gain
→ stronger signal + stronger noise
```

---

# 103. Lighting Commissioning

Measure image statistics under:

- clean panel
- defect-free panel
- known defect panel
- different conveyor speeds
- shift start
- shift end.

Verify illumination remains stable.

---

# 104. End-to-End Timing Test

The SRS specifies digital-storage-oscilloscope verification for the rejection dispatch requirement and a high-speed-camera synchronization benchmark for total latency.

Recommended test setup:

```text
Camera frame event
        │
        ├──────── Oscilloscope Channel 1
        │
        ▼
Software decision
        │
        ▼
GPIO/PLC output
        │
        └──────── Oscilloscope Channel 2
```

Measure:

```text
Δt = Channel2 - Channel1
```

---

# 105. High-Speed-Camera Validation

For the complete physical system:

1. place high-speed camera over inspection area.
2. record panel movement.
3. record rejection event.
4. correlate visual frame with actuator.
5. calculate total physical latency.

This validates the real system rather than only the software timestamps.

---

# 106. Latency Acceptance

Acceptance target:

```text
Total acquisition → rejection relay
< 80 ms
```

The SRS provides a nominal 65 ms budget.

The remaining margin is:

```text
80 ms - 65 ms = 15 ms
```

That margin should not be consumed casually by additional buffering, network hops, or slow hardware.

---

# 107. Hardware Acceptance Test

## Camera

- [ ] resolution verified
- [ ] FPS ≥30
- [ ] stable connection
- [ ] focus locked
- [ ] exposure verified
- [ ] gain configured

## Lighting

- [ ] uniform illumination
- [ ] glare controlled
- [ ] stable output
- [ ] thermal performance verified

## Compute

- [ ] CPU benchmark passed
- [ ] RAM sufficient
- [ ] SSD healthy
- [ ] network stable

## Control

- [ ] PLC/gateway connected
- [ ] relay functional
- [ ] feedback verified
- [ ] actuator response verified

## Pneumatics

- [ ] pressure stable
- [ ] valve response verified
- [ ] ejector position verified
- [ ] tubing secure

## Safety

- [ ] emergency stop tested
- [ ] line interrupt tested
- [ ] sensor-loss test completed
- [ ] communication-loss test completed

---

# 108. Fault-Injection Testing

The following faults should be deliberately tested:

### Test 1 — Disconnect camera

Expected:

```text
inspection unavailable
LINE_INTERRUPT_WARNING
```

### Test 2 — Disable lighting

Expected:

```text
lighting fault / degraded image detection
```

### Test 3 — Disconnect Ethernet

Expected:

```text
control communication fault
```

### Test 4 — Disconnect relay

Expected:

```text
actuation fault
```

### Test 5 — Remove compressed air

Expected:

```text
reject mechanism fault
```

### Test 6 — Drop frame rate

Expected:

```text
LINE_INTERRUPT_WARNING
```

when the SRS threshold condition is reached.

---

# 109. Preventive Maintenance

## Daily

Inspect:

- camera lens cleanliness
- lighting surface
- pneumatic pressure
- cable damage
- alarm status
- actuator operation.

## Weekly

Inspect:

- camera mount
- lighting mount
- pneumatic fittings
- relay operation
- sensor alignment.

## Monthly

Check:

- calibration
- camera focus
- FOV
- lighting intensity
- actuator timing
- network health.

## Periodically

Repeat:

- optical calibration
- latency validation
- safety validation
- electrical inspection.

Actual maintenance intervals must ultimately be approved based on plant operating conditions.

---

# 110. Lens Cleaning

Use an appropriate optical cleaning procedure.

Do not use abrasive cloths.

Recommended:

1. remove loose dust.
2. use optical-grade cleaning material.
3. clean gently.
4. verify image afterward.

Do not change lens position while cleaning.

---

# 111. Spare Hardware

Critical spares should include:

- spare camera
- spare lens where justified
- spare LED module
- spare relay
- spare PSU
- spare sensor
- spare Ethernet cable
- spare USB cable
- spare pneumatic valve
- spare fittings.

The exact spare quantity should be determined from plant criticality and component lead times.

---

# 112. Hardware Revision Control

Every hardware revision should be recorded.

Example:

```text
FABRISCAN-HW
Revision A
Camera: Model X
Lens: Model Y
Lighting: Model Z
Gateway: Model Q
```

Changing camera/lens/lighting can change:

- pixel scale
- image appearance
- AI model performance
- calibration
- latency.

Therefore hardware substitution must trigger an engineering review.

---

# 113. Camera Replacement Procedure

A replacement camera must not simply be plugged in and declared operational.

Procedure:

1. verify replacement part.
2. record serial number.
3. mount mechanically.
4. configure resolution.
5. configure frame rate.
6. configure exposure.
7. focus.
8. verify FOV.
9. recalibrate K.
10. capture baseline images.
11. verify model performance.
12. verify latency.
13. approve replacement.

---

# 114. Lighting Replacement Procedure

If the light is replaced:

1. install replacement.
2. verify physical position.
3. set intensity.
4. capture baseline image.
5. compare image histogram.
6. verify segmentation performance.
7. verify false-rejection behavior.

---

# 115. Hardware Configuration Record

Maintain a configuration record containing:

```text
Camera:
  manufacturer
  model
  serial
  resolution
  FPS
  exposure
  gain

Lens:
  manufacturer
  model
  focal length
  serial

Lighting:
  type
  model
  intensity
  driver

Computer:
  model
  CPU
  RAM
  SSD
  BIOS version

Network:
  MAC
  IP
  switch port

Control:
  PLC model
  gateway model
  relay model

Pneumatic:
  valve model
  operating pressure
  nozzle/cylinder model
```

---

# 116. BIOS / Firmware Configuration

### [PROPOSED]

The production computer should have controlled firmware settings.

Possible settings:

- disable unnecessary boot devices
- configure automatic power recovery if plant policy permits
- configure correct time source
- disable unnecessary peripheral controllers
- configure stable thermal mode
- enable required virtualization only if needed
- document BIOS version.

Firmware changes should be controlled.

---

# 117. Power Recovery

After power restoration, the system should have a defined startup sequence:

```text
Power restored
      ↓
Industrial PC boot
      ↓
Application services
      ↓
Camera detection
      ↓
PLC/gateway detection
      ↓
Calibration/configuration load
      ↓
Self-test
      ↓
READY
```

The line should not automatically enter an unsafe reject state simply because the PC has rebooted.

---

# 118. Startup Self-Test

Recommended self-test:

```text
[1] CPU health
[2] RAM availability
[3] SSD health
[4] camera connection
[5] frame-rate test
[6] lighting status
[7] network connectivity
[8] PLC connection
[9] relay communication
[10] calibration availability
[11] model availability
[12] actuator readiness
```

Only after passing required checks should the application declare:

```text
SYSTEM READY
```

---

# 119. Shutdown

Normal shutdown sequence:

```text
STOP NEW INSPECTIONS
        ↓
FINISH ACTIVE TRANSACTION
        ↓
STOP ACTUATION COMMANDS
        ↓
CLOSE CAMERA
        ↓
CLOSE NETWORK
        ↓
FLUSH LOGS
        ↓
SHUTDOWN
```

The physical line-control safety behavior must remain under the PLC/plant control system.

---

# 120. Hardware Security

Because the system is air-gapped, network isolation is a major security layer.

Still implement:

- locked control cabinet
- restricted USB access
- BIOS password where appropriate
- restricted physical access
- controlled maintenance ports
- tamper-evident configuration.

---

# 121. USB Security

USB ports can introduce:

- unauthorized storage
- malware
- configuration changes.

Production systems should restrict USB access according to plant IT policy.

Do not disconnect the production camera merely to allow arbitrary service devices.

---

# 122. Air-Gapped Operation

The hardware system must not require:

- cloud camera processing
- cloud inference
- cloud telemetry
- Internet authentication
- external API calls.

The SRS explicitly requires deterministic isolated factory-LAN operation without outbound Internet connectivity.

---

# 123. Hardware Network Failure Strategy

If the plant network outside the inspection cell fails:

```text
FabriScan core
      ↓
continues locally
```

provided the local camera, compute, and actuator gateway remain operational.

This is one reason the architecture should avoid unnecessary dependence on external plant services.

---

# 124. Development Hardware vs Production Hardware

Never assume the development system equals the production system.

## Development

May use:

- laptop
- USB webcam
- Raspberry Pi
- ESP32
- desktop monitor
- development lighting.

## Production

Should use:

- industrial camera
- fixed lens
- industrial mounting
- controlled lighting
- industrial PC
- industrial control hardware
- controlled 24 VDC system
- production pneumatic hardware.

---

# 125. Prototype-to-Production Migration

Before production deployment:

```text
Prototype
   ↓
Optical validation
   ↓
Industrial component selection
   ↓
Timing validation
   ↓
Mechanical integration
   ↓
Electrical integration
   ↓
Safety validation
   ↓
Pilot line
   ↓
Production acceptance
```

---

# 126. Complete Hardware Signal Flow

The final physical signal chain should be documented as:

```text
STEEL PANEL
    │
    ▼
OPTICAL LIGHTING
    │
    ▼
LENS
    │
    ▼
CAMERA SENSOR
    │
    ▼
USB 3.0 / GIG-E
    │
    ▼
EDGE PC
    │
    ▼
BROWSER / WASM
    │
    ▼
DEFECT DECISION
    │
    ▼
WEBSOCKET / TCP
    │
    ▼
PLC / GATEWAY
    │
    ▼
DIGITAL OUTPUT
    │
    ▼
RELAY
    │
    ▼
24 VDC SOLENOID
    │
    ▼
PNEUMATIC EJECTOR
    │
    ▼
DEFECTIVE PANEL REMOVED
```

---

# 127. Relationship Between Hardware and AI

Hardware quality directly influences AI performance.

| Hardware factor | AI consequence |
|---|---|
| Poor focus | blurred masks |
| Motion blur | incorrect defect geometry |
| Glare | false positives |
| Low light | noisy segmentation |
| Excessive gain | texture noise |
| Camera movement | calibration drift |
| Wrong FOV | incorrect physical area |
| Low FPS | stale inspection |
| Network buffering | delayed rejection |
| Poor actuator timing | missed rejection |

Therefore hardware is part of the AI system, not merely infrastructure around it.

---

# 128. Hardware Requirements Traceability

| Requirement | Hardware implementation |
|---|---|
| FR-ACQ-01 | Industrial UVC/GigE camera |
| 1280×720 @ ≥30 FPS | Camera selection |
| FR-MET-01 | Lens + fixed camera geometry + calibration target |
| FR-ACT-01 | PLC/gateway + relay + 24 VDC output |
| Pneumatic interlock | Relay/PLC + solenoid |
| ≤80 ms total | Camera + compute + network + PLC + actuator timing |
| Air-gapped operation | Local PC/network |
| No specialized smart camera | Standard industrial camera + edge PC |
| Sensor disconnect fail-safe | Camera monitoring + control gateway |
| Hardware validation | Oscilloscope/high-speed camera |

The SRS explicitly identifies physical sensor-loop integration, oscilloscope verification of the rejection signal, and high-speed-camera synchronization for latency verification.

---

# 129. Final Recommended Hardware Stack

## Optical System

```text
Industrial Global-Shutter Camera
        +
Machine-Vision Lens
        +
Diffuse White LED Lighting
        +
Optical Hood
        +
Rigid Camera Mount
```

## Computing

```text
Industrial Panel PC
        +
Intel Core i5 / AMD Ryzen 5 class CPU
        +
8 GB minimum RAM
        +
16 GB recommended
        +
SSD
        +
Gigabit Ethernet
        +
USB 3.x
```

## Control

```text
PLC / Industrial Gateway
        +
Industrial Ethernet
        +
Isolated Digital I/O
        +
Relay
```

## Rejection

```text
24 VDC
   +
Solenoid Valve
   +
Pneumatic Ejector
   +
Mechanical Defect Collection Area
```

## Calibration

```text
Precision Calibration Target
        +
Fixed Camera Geometry
        +
Known K pixels/mm
```

---

# 130. Minimum Production Hardware Specification

The minimum production system should satisfy:

### Camera

- UVC 1.5 or GigE Vision compatible
- ≥1280×720
- ≥30 FPS
- preferably global shutter
- controlled exposure

### Optics

- fixed industrial lens
- appropriate FOV
- adequate depth of field
- controlled working distance

### Lighting

- diffuse white LED array/ring light
- stable illumination
- glare suppression

### Computer

- Intel Core i5 8th Gen+ or AMD Ryzen 5
- ≥8 GB RAM
- industrial or suitably protected enclosure
- USB 3.x
- Ethernet

### Control

- PLC or industrial gateway
- isolated digital output
- 24 VDC interface
- relay/industrial I/O

### Rejection

- pneumatic solenoid
- ejector
- appropriate compressed-air infrastructure

### Safety

- physical line interlock
- emergency-stop integration
- sensor-loss detection
- communication-loss detection

---

# 131. Recommended Production Hardware Specification

For a more robust implementation:

```text
Industrial global-shutter camera
+
industrial machine-vision lens
+
16 GB industrial PC
+
512 GB high-endurance SSD
+
Gigabit Ethernet
+
managed industrial switch
+
industrial PLC
+
isolated digital I/O
+
24 VDC industrial PSU
+
diffuse high-intensity LED lighting
+
optical enclosure
+
panel-presence sensor
+
conveyor encoder
+
pneumatic ejector
+
pressure monitoring
+
calibration target
+
industrial control cabinet
```

These additions are engineering recommendations rather than requirements explicitly enumerated in the SRS.

---

# 132. Hardware Definition of Done

The hardware subsystem is considered ready for production only when all of the following are true.

## Camera

- [ ] Correct camera installed
- [ ] Resolution verified
- [ ] ≥30 FPS verified
- [ ] Stable frame acquisition
- [ ] Focus locked
- [ ] Exposure configured
- [ ] Gain configured
- [ ] Camera serial recorded

## Optics

- [ ] Correct lens installed
- [ ] FOV verified
- [ ] Working distance recorded
- [ ] Distortion checked
- [ ] Focus locked

## Lighting

- [ ] Correct light installed
- [ ] Illumination uniform
- [ ] Glare controlled
- [ ] Driver stable
- [ ] Thermal test passed

## Edge Computer

- [ ] CPU validated
- [ ] RAM validated
- [ ] SSD validated
- [ ] Network validated
- [ ] USB validated
- [ ] Thermal test passed

## Network

- [ ] Camera network verified
- [ ] Control network verified
- [ ] IP addresses documented
- [ ] Switch configuration documented
- [ ] Air-gapped operation verified

## Control

- [ ] PLC/gateway connected
- [ ] Relay output tested
- [ ] Feedback tested
- [ ] Control latency measured

## Pneumatics

- [ ] Air pressure verified
- [ ] Filter installed
- [ ] Regulator installed
- [ ] Valve installed
- [ ] Ejector aligned
- [ ] Physical rejection verified

## Calibration

- [ ] Calibration target available
- [ ] K calculated
- [ ] Calibration stored
- [ ] Calibration ID recorded

## Safety

- [ ] Emergency-stop integration verified
- [ ] Sensor-loss behavior verified
- [ ] Communication-loss behavior verified
- [ ] Line-interrupt behavior verified

## Performance

- [ ] 30 FPS acquisition verified
- [ ] ≤35 ms inference benchmark verified
- [ ] ≤80 ms end-to-end target verified
- [ ] ≤20 ms rejection dispatch verified
- [ ] Eight-hour endurance test completed

---

# 133. Final Hardware Architecture

The final FabriScan hardware should be understood as an integrated cyber-physical inspection system:

```text
                         MARUTI FABRISCAN
                               │
              ┌────────────────┴────────────────┐
              │                                 │
        OPTICAL SYSTEM                    CONTROL SYSTEM
              │                                 │
      ┌───────┴───────┐                 ┌───────┴────────┐
      │               │                 │                │
    CAMERA          LIGHTING           PLC           GATEWAY
      │               │                 │                │
      └───────┬───────┘                 └───────┬────────┘
              │                                 │
              ▼                                 ▼
        EDGE COMPUTER                       RELAY/I/O
              │                                 │
              ▼                                 ▼
       AI / IMAGE PIPELINE                 24 VDC OUTPUT
              │                                 │
              ▼                                 ▼
       QUALITY DECISION                    SOLENOID VALVE
              │                                 │
              └──────────────┬──────────────────┘
                             ▼
                      PNEUMATIC EJECTOR
                             │
                             ▼
                      DEFECTIVE PANEL
```

The central engineering principle is:

> **The camera, lens, illumination, compute platform, communications path, PLC interface, and pneumatic actuator must be engineered as one deterministic timing chain.**

A FabriScan system cannot be considered complete merely because the AI model detects defects. The hardware is complete only when it can repeatedly acquire a physically meaningful image, quantify the defect against a calibrated spatial reference, make the decision within the required timing budget, communicate the decision reliably, and physically reject the defective panel under controlled industrial conditions.

The SRS establishes the critical baseline of ≥1280×720 at ≥30 FPS, diffuse white lighting, no proprietary smart-camera dependency, air-gapped operation, and an acquisition-to-rejection target below 80 ms. The physical interface requirements further identify UVC/GigE Vision camera connectivity and a 24 VDC pneumatic-ejector interlock path.

Therefore, the hardware engineering effort should proceed from **optical design → camera/lens selection → illumination → edge-compute selection → control architecture → actuator sizing → electrical design → mechanical integration → calibration → latency measurement → safety validation → production acceptance**.
