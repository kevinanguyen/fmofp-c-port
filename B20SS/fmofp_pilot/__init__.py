"""The pilot station: the stick, the rudder pedals and the flight control law selector, as terminal RT 29 on the bus.

The flight simulator's FS2a (FLIGHT_SIM.md, ICD v1.30). What the pilot's hands and feet do, published as PILOT_INPUT
every frame and relayed to the flight control computer (FCS_PILOT_INPUT), which flies the surfaces from it under the
DIRECT law (and, from FS2b, the NORMAL fly-by-wire law). FS3 feeds it from the browser or a joystick; until then
from a script.
"""
