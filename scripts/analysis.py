from pathlib import Path
from collections import deque
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "models/pose_landmarker_heavy.task"
LABELS = ["Extension derrière", "Courus", "Échappés", "Cabriole devant", "Grand jeté", "Pirouette", "Sissonne fermée", "Extension seconde", "Tour en l’air", "Cabriole derrière", "Waltz step / Balancé"]
HZ = 12

def poses(path, model, confidence):
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not 0 < fps < 1000:
            raise ValueError("Cannot read the video codec or frame rate.")
        duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
        options = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=model.read_bytes()), num_poses=1, min_pose_detection_confidence=confidence, running_mode=vision.RunningMode.VIDEO)
        with vision.PoseLandmarker.create_from_options(options) as detector:
            index, next_sample = 0, 0
            while cap.grab():
                t = index / fps
                index += 1
                if t < next_sample:
                    continue
                next_sample += 1 / HZ
                ok, frame = cap.retrieve()
                if not ok:
                    raise ValueError("Cannot decode frame.")
                h, w = frame.shape[:2]
                if w > 960:
                    frame = cv2.resize(frame, (960, round(h*960/w)))
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                result = detector.detect_for_video(image, round(t*1000))
                pose = None
                selected = result.pose_landmarks[0] if result.pose_landmarks else []
                if selected:
                    joints = [selected[i] for i in (11,12,13,14,15,16,23,24,25,26,27,28)]
                    if sum(p.visibility >= .5 for p in joints) >= 9:
                        xy = np.array([[p.x*w/h,p.y] for p in joints])
                        hip = xy[6:8].mean(0)
                        scale = np.linalg.norm(xy[:2].mean(0)-hip)
                        if scale > .01:
                            pose = (xy-hip)/scale
                landmarks = [[round(j.x, 5), round(j.y, 5), round(j.visibility, 3)] for j in selected] if selected else []
                yield t, duration, pose, landmarks
            if index == 0:
                raise ValueError("No readable video frames.")
    finally:
        cap.release()

def descriptor(seq):
    a = np.stack(seq)
    return np.concatenate([a.mean(0), a.std(0), np.abs(np.diff(a,axis=0)).mean(0)]).ravel()

def analyze(path, model=MODEL, confidence=.5):
    with np.load(HERE/'reference.npz') as bank:
        vectors, classes = bank['vectors'], bank['classes']
    history = deque(maxlen=6)
    last_label = None
    for t, duration, p, landmarks in poses(path, model, confidence):
        label, distance = "Pose unavailable", None
        if p is None:
            history.clear()
        else:
            history.append(p)
            label = "Collecting poses"
            if len(history) >= 3:
                v = descriptor(history)
                flipped = np.array(history)[:,[1,0,3,2,5,4,7,6,9,8,11,10]].copy()
                flipped[:,:,0] *= -1
                distances = np.minimum(np.abs(vectors-v).mean(1), np.abs(vectors-descriptor(flipped)).mean(1))
                idx = distances.argmin()
                distance = round(float(distances[idx]),3)
                label = LABELS[classes[idx]] if distance < .34 else "No matching reference"
        yield dict(landmarks=landmarks, time=round(t,3), duration=duration, label=label, distance=distance, change=label!=last_label)
        last_label = label
