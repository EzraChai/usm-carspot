import json
from pathlib import Path

import cv2

root = Path(__file__).resolve().parent
photo = root / "data" / "second-first.jpg"
image = cv2.imread(str(photo))
height, width = image.shape[:2]

# Fit the preview on screen and save clicks in the original image coordinates.
scale = min(1000 / width, 650 / height, 1)
preview = cv2.resize(image, (round(width * scale), round(height * scale)))
preview_h, preview_w = preview.shape[:2]

bay_ids = ["A01", "A02", "A03"]
points = []

def on_click(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN and len(points) < 12:
        points.append((x, y))

window = "Mark parking bays"
cv2.namedWindow(window)
cv2.setMouseCallback(window, on_click)

while True:
    view = preview.copy()
    for i, point in enumerate(points):
        cv2.circle(view, point, 4, (0, 255, 255), -1)
        if i % 4:
            cv2.line(view, points[i - 1], point, (0, 255, 255), 2)
        if i % 4 == 3:
            cv2.line(view, point, points[i - 3], (0, 255, 255), 2)
            cv2.putText(view, bay_ids[i // 4], points[i - 3],
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

    if len(points) < 12:
        prompt = f"{bay_ids[len(points) // 4]}: click corner {len(points) % 4 + 1}"
    else:
        prompt = "Check outlines, then press S to save"
    cv2.rectangle(view, (0, 0), (preview_w, 35), (0, 0, 0), -1)
    cv2.putText(view, prompt, (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                0.65, (255, 255, 255), 1)
    cv2.imshow(window, view)

    key = cv2.waitKey(20) & 0xFF
    if key == ord("u") and points:
        points.pop()
    elif key == 27:  # Escape
        break
    elif key == ord("s") and len(points) == 12:
        bays = {}
        for i, bay_id in enumerate(bay_ids):
            corners = points[4 * i : 4 * i + 4]
            bays[bay_id] = [
                [round(x * width / preview_w), round(y * height / preview_h)]
                for x, y in corners
            ]
        output = root / "configs" / "bays-second.json"
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(bays, indent=2), encoding="utf-8")
        print(f"Saved {output}")
        break

cv2.destroyAllWindows()