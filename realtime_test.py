import cv2
import numpy as np
from emotion_model import EmotionDetector
import time

def main():
    # Initialize the emotion detector
    print("Loading Emotion Detector...")
    detector = EmotionDetector()
    print("Model loaded successfully.")

    # Initialize webcam
    print("Starting webcam...")
    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("Error: Could not open webcam.")
        return

    # Set webcam resolution (optional, for performance)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    print("Press 'q' to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Error: Failed to capture frame.")
            break

        # Flip frame horizontally for a mirror effect
        frame = cv2.flip(frame, 1)

        # Detect emotion
        # Note: detect_emotion now accepts the raw numpy frame directly!
        results = detector.detect_emotion(frame)

        if results:
            for result in results:
                # unpack coordinates
                x, y, w, h = result['face_coordinates']
                
                # unpack emotions
                emotions = result['emotion_percentages']
                dominant_emotion = max(emotions, key=emotions.get)
                score = emotions[dominant_emotion]

                # Draw rectangle around face
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)

                # Display dominant emotion
                text = f"{dominant_emotion}: {score:.1f}%"
                cv2.putText(frame, text, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)

                # Optional: display all probabilities
                # y_offset = y + h + 20
                # for emotion, prob in emotions.items():
                #     prob_text = f"{emotion}: {prob:.1f}%"
                #     cv2.putText(frame, prob_text, (x, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                #     y_offset += 20

        # Display the resulting frame
        cv2.imshow('Real-time Emotion Detection', frame)

        # Break the loop on 'q' key press
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    # Release content
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
