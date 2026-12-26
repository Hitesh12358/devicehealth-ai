import json

import numpy as np
from sklearn.ensemble import IsolationForest

rng = np.random.default_rng(42)
fleet = []
for i in range(24):
    laptop = i < 16
    base = np.array([24 + i % 6, 49 + i % 9, 27 + i % 12])
    train = np.clip(rng.normal(base, [11, 9, 4], (1344, 3)), 1, 99)
    model = IsolationForest(n_estimators=100, random_state=42, contamination=0.02).fit(
        train
    )
    x = np.arange(33)
    wave = np.sin(x * 0.42) * 5 + np.sin(x * 1.43) * 3
    values = rng.normal(base, [6, 5, 1], (33, 3))
    values[:, 0] += wave
    values[:, 1] += wave * 0.65
    if i in [0, 1, 16, 17, 18]:
        n = [0, 1, 16, 17, 18].index(i)
        start = [24, 18, 14, 21, 27][n]
        k = [1, 2, 0, 2, 1][n]
        values[start:, k] = np.linspace(base[k], [98, 4, 96, 6, 94][n], 33 - start)
        values[-3:, k] = [94, 6, 93, 8, 92][n] + np.arange(3) * ([1, -1, 1, -1, 1][n])
        if i == 0:
            values[24:, 0] = [39, 51, 63, 70, 66, 79, 80, 83, 85]
    values = np.clip(values.round(1), 0, 100)
    scores = -model.score_samples(values)
    flags = model.predict(values) < 0
    cutoff = round(-model.offset_, 5)
    frames = []
    for j, (cpu, ram, free) in enumerate(values):
        category = "Normal"
        if free < 10:
            category = "Storage"
        elif j >= 2 and min(values[j - 2 : j + 1, 1]) >= 90:
            category = "Memory"
        elif j >= 2 and min(values[j - 2 : j + 1, 0]) >= 90:
            category = "CPU"
        elif j >= 2 and all(flags[j - 2 : j + 1]):
            category = "Unusual"
        frames.append([cpu, ram, free, round(float(scores[j]), 5), category])
    fleet.append(
        {
            "id": ("LT-" if laptop else "DT-") + str(1042 + i),
            "kind": "Laptop" if laptop else "Desktop",
            "team": ["Finance", "Operations", "Engineering", "Sales", "Support"][i % 5],
            "cut": cutoff,
            "frames": frames,
        }
    )
print([(d["id"], d["frames"][-1]) for d in fleet if d["frames"][-1][-1] != "Normal"])
print(fleet[0]["frames"][24:])
with open("dist/data.js", "w") as output:
    output.write("const fleet=" + json.dumps(fleet, separators=(",", ":")) + ";")
