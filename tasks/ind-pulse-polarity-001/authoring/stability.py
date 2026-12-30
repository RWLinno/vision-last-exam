from solve import *
import arm

sol = np.load("features.npz")
reports = []
for u, votes in zip([0.002, 0.001, 0.0015, 0.0025, 0.003], sol["votes"]):
    reports.append(
        dict(width=u, answer=encode(votes), min_gap=float(abs(votes[ch != 0]).min()))
    )
    print("Width", u, "min gap", reports[-1]["min_gap"])
old = arm.G
for idx in range(6):
    clean = (ch == 0) & (np.arange(len(ch)) // 53 != idx)
    arm.G = old[clean]
    K = calibrate(raw[clean])
    arm.G = old
    votes = predict(K, [0.002])[0]
    reports.append(
        dict(
            omit="ABCDEF"[idx],
            K=K.tolist(),
            answer=encode(votes),
            min_gap=float(abs(votes[ch != 0]).min()),
        )
    )
    print("Omit calibration rows for", "ABCDEF"[idx], "min gap", reports[-1]["min_gap"])
Path("stability.json").write_text(json.dumps(reports) + chr(10))
