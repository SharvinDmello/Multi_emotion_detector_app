import cv2
import numpy as np
from tensorflow.keras.models import load_model
from PIL import Image
import base64
from io import BytesIO
import os

MODEL_PATH = 'emotion_detection_model.h5'

class EmotionDetector:
    def __init__(self):
        # Load the pre-trained emotion detection model
        # The model is trained to recognize 7 emotions
        self.model = load_model(MODEL_PATH, compile=False)  # Inference only
        
        # Define emotion labels in ALPHABETICAL ORDER as per flow_from_directory
        self.emotion_labels = ['Angry', 'Disgust', 'Fear', 'Happy', 'Neutral', 'Sad', 'Surprise']
        
        # Load the Haar Cascade for face detection
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

    def preprocess_face(self, face):
        """
        Preprocess the face image for emotion detection.
        Matches the preprocessing done during training (rescale 1./255).
        """
        try:
            # Resize the face to 48x48 pixels and convert to grayscale
            if len(face.shape) == 3:
                face = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY)
            
            face = cv2.resize(face, (48, 48))
            
            # Reshape and normalize the image
            # Training used ImageDataGenerator(rescale=1./255)
            # So we divide by 255.0 here
            face = face.reshape(1, 48, 48, 1) / 255.0
            return face
        except Exception as e:
            print(f"Error in preprocessing face: {e}")
            return None

    def detect_emotion(self, image_data):
        """
        Detect emotions in the given image.
        Accepts:
            - NumPy array (Direct image data, e.g., from cv2.imread or webcam)
            - Base64 string (from webcam/JS)
            - File path string (from file upload)
        """
        try:
            image = None

            # Case 1: NumPy Array (Direct)
            if isinstance(image_data, np.ndarray):
                image = image_data
            # Case 2: File Path
            elif isinstance(image_data, str) and os.path.isfile(image_data):
                image = cv2.imread(image_data)
            # Case 3: Base64 String
            elif isinstance(image_data, str) and (image_data.startswith('data:image') or ',' in image_data):
                try:
                    # Decode Base64 Image
                    if ',' in image_data:
                        image_data = image_data.split(',')[1]
                    image_bytes = base64.b64decode(image_data)
                    pil_image = Image.open(BytesIO(image_bytes)).convert('RGB')
                    image = np.array(pil_image)
                    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
                except Exception as e:
                    print(f"Error decoding base64: {e}")
                    return None
            else:
                print("Invalid input format. Expected NumPy array, file path, or base64 string.")
                return None

            if image is None:
                return None

            # Convert to Grayscale for face detection
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            # Detect Faces
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30)
            )

            if len(faces) == 0:
                # Optional: specific return or print to indicate no face
                return None

            results = []
            for (x, y, w, h) in faces:
                # Crop the face from the image
                face = image[y:y + h, x:x + w]
                
                # Preprocess the face
                processed_face = self.preprocess_face(face)

                if processed_face is None:
                    continue

                # Model prediction
                predictions = self.model.predict(processed_face)

                if predictions is None:
                    print("Error: Model did not return predictions.")
                    continue

                # Map predictions to emotion labels and percentages
                # Ensure we use self.emotion_labels which is now sorted correctly
                emotion_percentages = {
                    label: float(pred * 100) 
                    for label, pred in zip(self.emotion_labels, predictions[0])
                }
                
                # Add to results list
                results.append({
                    'emotion_percentages': emotion_percentages,
                    'face_coordinates': (int(x), int(y), int(w), int(h))
                })

            return results if results else None

        except Exception as e:
            print(f"Error detecting emotion: {e}")
            return None