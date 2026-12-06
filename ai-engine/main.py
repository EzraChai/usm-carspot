import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

import sys

root = Path(__file__).resolve().parent
photo_folder = root / "data" / "indah kembara"
if len(sys.argv) > 1:
    photo = Path(sys.argv[1])
else:
    photo = next(photo_folder.glob("04b178*.jpg"))
map_name = "bays-view2.json" if photo.name.startswith("5521c385") else "bays.json"
bays = json.loads((root / "configs" / map_name).read_text(encoding="utf-8"))

# Use the same model and image size that worked in your earlier test.
model = YOLO(str(root / "yolov8n.pt"))
result = model.predict(str(photo), imgsz=1280, classes=[2], verbose=False)[0]
car_boxes = result.boxes.xyxy.cpu().numpy()
preview = result.orig_img.copy()

for bay_id, corners in bays.items():
    bay = np.array(corners, dtype=np.float32)
    bay_area = cv2.contourArea(bay)
    if bay_area == 0 or not cv2.isContourConvex(bay):
        raise ValueError(f"Re-mark {bay_id}: click its four corners in order.")

    # Find the single car box that covers the largest fraction of this bay.
    best_overlap = 0.0
    for x1, y1, x2, y2 in car_boxes:
        car = np.array(
            [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            dtype=np.float32,
        )
        overlap_area, _ = cv2.intersectConvexConvex(bay, car)
        best_overlap = max(best_overlap, overlap_area / bay_area)

    occupied = best_overlap >= 0.50
    status = "occupied" if occupied else "empty"
    print(f"{bay_id}: {status} | overlap {best_overlap:.0%}")

    color = (0, 0, 255) if occupied else (0, 180, 0)
    outline = bay.astype(np.int32)
    cv2.polylines(preview, [outline], True, color, 3)
    x, y = outline[0]
    cv2.putText(preview, f"{bay_id} {status}", (int(x), int(y) - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

output = root / "outputs" / f"{photo.stem}-bay-check.jpg"
output.parent.mkdir(exist_ok=True)
if not cv2.imwrite(str(output), preview):
    raise OSError(f"Could not save {output}")
print(f"Saved preview: {output}")