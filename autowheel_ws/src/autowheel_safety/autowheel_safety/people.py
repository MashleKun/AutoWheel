import numpy as np
import cv2


def people(net, frame):
    h, w = frame.shape[:2]
    scale = min(320 / h, 320 / w)
    a, b = round(w * scale), round(h * scale)
    x, y = (320 - a) // 2, (320 - b) // 2
    padded = np.full((320, 320, 3), 114, np.uint8)
    padded[y : y + b, x : x + a] = cv2.resize(frame, (a, b))
    net.setInput(cv2.dnn.blobFromImage(padded, 1 / 255.0, swapRB=True))
    pred = net.forward()
    if pred.shape != (1, 84, 2100) or not np.isfinite(pred).all():
        raise RuntimeError("Unexpected ONNX output")
    boxes, scores = [], []
    for row in pred[0].T[pred[0, 4] >= 0.45]:
        if row[4:].argmax() != 0:
            continue
        cx, cy, bw, bh = row[:4]
        boxes.append(
            [
                round((cx - x - bw / 2) / scale),
                round((cy - y - bh / 2) / scale),
                round(bw / scale),
                round(bh / scale),
            ]
        )
        scores.append(float(row[4]))
    ids = np.asarray(cv2.dnn.NMSBoxes(boxes, scores, 0.45, 0.5), dtype=int).ravel()
    hud = frame.copy()
    for i in ids:
        u, v, dx, dy = boxes[i]
        cv2.rectangle(hud, (u, v), (u + dx, v + dy), (0, 185, 255), 2)
        cv2.putText(
            hud,
            f"person {scores[i]:.2f}",
            (max(0, u), max(18, v)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 185, 255),
            2,
        )
    return hud, [boxes[i] for i in ids]
