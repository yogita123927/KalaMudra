import os
import cv2
import pickle
from utils import extract_landmarks
from sklearn.ensemble import RandomForestClassifier

X = []
y = []

data_path = "dataset/train"

for label in os.listdir(data_path):
    folder = os.path.join(data_path, label)

    for img_name in os.listdir(folder):
        img_path = os.path.join(folder, img_name)
        img = cv2.imread(img_path)

        landmarks = extract_landmarks(img)

        if landmarks:
            X.append(landmarks)
            y.append(label)

print("Training model...")

model = RandomForestClassifier()
model.fit(X, y)

# Save model
os.makedirs("model", exist_ok=True)
pickle.dump(model, open("model/mudra_model.pkl", "wb"))

print("Model saved!")