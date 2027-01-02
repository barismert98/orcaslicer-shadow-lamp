"""The box's light: what it needs and what the printed parts dictate, in the one wording that the guide, the tab and docs/PLUGIN.md share.

It is written for someone who can solder. It does not teach soldering: nobody has built this circuit with this box yet,
and four rounds of teaching it in words each left new holes (DECISIONS.md, fifth pass of 1.0.0).
"""
from __future__ import annotations

RESISTOR_OHM = 150  # about 13 mA from 5 V through a 3.1 V chip; under its 20 mA even at 5.25 V and 2.7 V
THICKEST_LEAD_MM = 0.8  # two of them go through the back panel's 2 mm hole
LEADS_BELOW_CM = 11  # of lead below the box: room to join the red side and the black side there at different places
SHORTEST_LEADS_CM = 30  # a usual length in shops, and enough for the default boxes

CIRCUIT_NEW = "Nobody has built the light's circuit with this box yet."
NO_LESSON = "This guide does not teach soldering."
NEVER_SOLDERED = "Never soldered? Ask someone who has, or print one of the folding lamps, which need none."
CABLE_OUT = "The cable is unplugged whenever you touch anything."

IN_SHORT = f"The box's light is a small soldering job, and the assembly guide does not teach soldering. {NEVER_SOLDERED} {CIRCUIT_NEW}"

CIRCUIT = f"USB red to the {RESISTOR_OHM} ohm resistor, the resistor to the LED's plus lead; the LED's minus lead to USB black."

BESIDES_THE_LIGHT = [
    "Strong tape and superglue",
    "Two screws for a 4 mm hole, with heads up to 8 mm wide",
]


def light_parts(leads_cm: int) -> list:
    """What to buy for the light. `leads_cm`: how long this box needs the LED's leads."""
    return [
        "One pre-wired 0805 chip LED: warm white, 3 V, 20 mA, with a wide beam (120 degrees or more), no lens and no built-in resistor. "
        f"Its two leads are insulated, the plus lead is marked (usually red), and they are at most {THICKEST_LEAD_MM:g} mm thick each, insulation included, and at least {leads_cm} cm long. Shops for model railways and dollhouses sell such LEDs.",
        f"One {RESISTOR_OHM} ohm resistor, 1/4 W",
        "One USB power cable with a USB-A plug and just two wires inside, red and black",
        "A 5 V USB charger with a USB-A socket",
        "Solder, and heat-shrink tube to cover every joint",
    ]


def shopping(leads_cm: int) -> list:
    """Everything the box needs besides its print."""
    return [*light_parts(leads_cm), *BESIDES_THE_LIGHT]


def light_card(leads_cm: int) -> list:
    """The guide's step 4, as (heading, lines): enough for someone who solders, and enough to see that it is not for you."""
    return [
        ("Is this for you?", [f"A small soldering job: three joints. {NO_LESSON}", NEVER_SOLDERED]),
        ("What to buy", light_parts(leads_cm)),
        ("The circuit", [CIRCUIT]),
        ("What the printed parts ask for", [
            "The back panel has one 2 mm hole for both leads. They go through it in step 3, before you solder, because no joint fits through.",
            f"{leads_cm} cm of lead reach from the LED to well below this box. The resistor and every joint go there, below the box: the channel behind it has room for the leads only.",
            "The LED sits under the tip of the handle's hook, its lit face toward the back panel. Step 3 gives its height.",
        ]),
        ("To keep it safe", [
            "Use 5 V USB power only, and never connect the LED without the resistor.",
            f"{CABLE_OUT} It stays out until the test in step 5.",
            "Every joint is soldered and covered, with no bare metal left.",
            "The red side and the black side are joined at different places along the cable, so that they cannot touch.",
            "Keep hot tools away from the printed parts, which melt easily.",
        ]),
    ]


# Read line by line: the cable is out again before the reader learns what to do next, whatever the LED did.
TEST = [
    "The cable is still out. Look first: every joint covered, no bare metal, nothing loose.",
    "Plug the cable into the 5 V USB charger and see whether the LED lights. Touch nothing while the cable is in, and pull the plug at once if anything smells.",
    "Whether the LED lights or stays dark: unplug the cable now, before you touch anything else.",
    "Did something smell, or does anything feel warm, even if the LED lit? Do not go on, and plug nothing in, until you have found the cause and put it right. "
    "Look for bare metal that touches, and for a wrong or missing resistor. Then begin this step again from the top.",
    f"Did the LED stay dark? Check the charger with another device, that the plus lead goes to the resistor and the minus lead to USB black, that the resistor is {RESISTOR_OHM} ohm, and that every joint holds. "
    "Put right what is wrong, then begin this step again from the top.",
    "All of that is right and it is still dark? The LED is probably broken. Go back to step 3 with a new one; print the handle again if the old LED does not come off.",
    "Go on only after a test in which the LED lit and nothing smelled or got warm, and with the cable out. Press the stem all the way into its socket, check the LED's height from step 3 once more, and glue the stem.",
    "Lay both leads in the channel in the rear face, down to the lower edge, and tape them there. Every joint stays below the box. "
    "Coil the cable loosely and tape the coil to the lower edge of the back panel, so that it never hangs from the thin leads. It stays unplugged until the last step.",
]

HANG = [
    "The cable is still unplugged. Hold the coil, take it off the box, and tape the cable to the wall below the box with two strips over its jacket. "
    "The thin wires above them hang loose, so the cable's weight never pulls on the joints.",
]

LIGHT = [
    "Plug the cable into the charger, turn the room light off and look: the picture's lines should meet at the four corners.",
    "They do not meet: unplug the cable first, press the wall down into its groove, then plug in and look again.",
    "They meet: unplug the cable, then glue the four corners with small drops of superglue, so that no light leaks. When the glue is dry, plug the cable in: your lamp is ready.",
    "Later, too, unplug the cable before you touch a wire or take the lamp down.",
]
