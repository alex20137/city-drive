"""Writes import/textures/headlight_beam.ies: the dipped beam of a car for traffic on the right.

Everything above the horizon is nearly dark, the edge lies just below it on the left (towards oncoming traffic) and climbs
to the right, where the pavement is. Angles in the file are measured from the lamp's own axis, which points level and ahead."""
import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "import", "textures", "headlight_beam.ies")
PEAK = 20000.0  # candela, typical for one LED headlamp


def strength(right, up):
    """Share of the peak, for a direction in degrees to the right of and above straight ahead."""
    edge = -0.57 + 0.26 * min(max(right, 0.0), 8.0)
    below = edge - up
    cut = 1 / (1 + math.exp(-below / 0.16))
    d = max(below, 0.0)
    spot = math.exp(-(((right - 1.5) / 9.0) ** 2)) * math.exp(-d / 2.6)
    wide = 0.26 * math.exp(-((right / 30.0) ** 2)) * math.exp(-d / 7.0)
    return min(cut * (spot + wide), 1.0) + 0.006 * math.exp(-((right / 30.0) ** 2) - (up / 20.0) ** 2)


def main():
    away = [i * 0.5 for i in range(181)]
    round_ = [i * 3 for i in range(121)]
    lines = ["IESNA:LM-63-2002", "[TEST] City Drive dipped beam", "[MANUFAC] None", "TILT=NONE",
             "1 -1 1 %d %d 1 2 0 0 0" % (len(away), len(round_)), "1 1 50"]
    lines += [" ".join("%g" % a for a in away[i:i + 16]) for i in range(0, len(away), 16)]
    lines += [" ".join("%g" % a for a in round_[i:i + 16]) for i in range(0, len(round_), 16)]
    for h in round_:
        row = []
        for v in away:
            # 0 is to one side, 90 is down (the engine turns the picture round the lamp's upright axis)
            t, s = math.radians(v), math.radians(h)
            x, y, z = math.cos(t), math.sin(t) * math.cos(s), -math.sin(t) * math.sin(s)
            row.append("%.1f" % (PEAK * strength(math.degrees(math.atan2(y, x)), math.degrees(math.asin(max(-1.0, min(1.0, z)))))))
        lines += [" ".join(row[i:i + 16]) for i in range(0, len(row), 16)]
    with open(OUT, "w", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote", os.path.normpath(OUT))


main()
