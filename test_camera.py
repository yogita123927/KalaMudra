import cv2
import pickle
from utils import extract_landmarks

model = pickle.load(open("model/mudra_model.pkl", "rb"))

cap = cv2.VideoCapture(0)

while True:
    ret, frame = cap.read()

    landmarks = extract_landmarks(frame)

    if landmarks:
        pred = model.predict([landmarks])[0]

        cv2.putText(frame, pred, (50,50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1, (0,255,0), 2)

    cv2.imshow("Mudra Detection", frame)

    if cv2.waitKey(1) == 27:
        break

cap.release()
cv2.destroyAllWindows()