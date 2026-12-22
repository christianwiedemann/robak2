"""Camera window and speaker grille for the Codex KITT body (stock body frame, mm).

Camera (DFR1154): must look forward over the LED bar and shock towers (tops z 122..126),
so it sits just under the windshield: lens ~ (0, 106, 131). The window is a 18 x 12 mm
horizontal tunnel cut through the windshield, z 127..139, between y 85 and 125.
Speaker (Visaton SC 5.9 ND, 50 mm): sits at x -29.5, y 170 (assembly placement, top z 114.6);
grille of 3 mm holes, radius 18.5 mm, in the roof above it (roof inner z 142.8).
"""
import json, sys


def commands():
    c = [
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 125, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, "name": "CameraWindowSketch"}},
        {"command": "sketch.slot.center_to_center", "params": {"p0": [-3, 133], "p1": [3, 133], "width": 12}},
        {"command": "sketch.finish", "params": {}},
        {"command": "solid.extrude", "params": {"distance": 40, "operation": "cut", "name": "CameraWindow"}},
        {"command": "sketch.create", "params": {"plane": {"origin": [0, 0, 170], "x_dir": [1, 0, 0], "y_dir": [0, -1, 0]}, "name": "SpeakerGrilleSketch"}},
    ]
    for j in range(-4, 5):
        for i in range(-4, 5):
            x, y = i * 5 + (2.5 if j % 2 else 0), j * 4.33
            if x * x + y * y <= 18.5 ** 2:
                c.append({"command": "sketch.circle.center", "params": {"center": [round(-29.5 + x, 3), round(-(170 + y), 3)], "diameter": 3}})
    c += [{"command": "sketch.finish", "params": {}},
          {"command": "solid.extrude", "params": {"distance": 40, "operation": "cut", "name": "SpeakerGrille"}}]
    return c


if __name__ == "__main__":
    json.dump({"commands": commands()}, open(sys.argv[1] if len(sys.argv) > 1 else "add_openings.json", "w"), indent=1)
