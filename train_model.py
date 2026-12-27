"""Train the emotion detection model (same network and settings as model.ipynb).

Usage: python train_model.py [--data Datastet] [--epochs 50] [--output emotion_detection_model.h5]
"""
import argparse
import os
import sys

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from tensorflow.keras import Input
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.layers import Activation, BatchNormalization, Conv2D, Dense, Dropout, Flatten, MaxPooling2D
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.preprocessing.image import ImageDataGenerator

# Must match the order of emotion_labels in emotion_model.py
CLASSES = ['angry', 'disgust', 'fear', 'happy', 'neutral', 'sad', 'surprise']


def load_data(data_dir, batch_size):
    # Augment only the training images, so the model copes better with webcam photos
    train_datagen = ImageDataGenerator(
        rescale=1. / 255,
        rotation_range=15,
        width_shift_range=0.1,
        height_shift_range=0.1,
        shear_range=0.1,
        zoom_range=0.1,
        horizontal_flip=True,
        fill_mode='nearest'
    )
    test_datagen = ImageDataGenerator(rescale=1. / 255)
    options = dict(target_size=(48, 48), color_mode='grayscale', batch_size=batch_size,
                   class_mode='categorical', classes=CLASSES)
    train = train_datagen.flow_from_directory(os.path.join(data_dir, 'train'), shuffle=True, **options)
    test = test_datagen.flow_from_directory(os.path.join(data_dir, 'test'), shuffle=False, **options)
    return train, test


def build_model():
    model = Sequential([Input(shape=(48, 48, 1))])
    for filters, kernel in [(64, 3), (128, 5), (512, 3), (512, 3)]:
        model.add(Conv2D(filters, kernel, padding='same'))
        model.add(BatchNormalization())
        model.add(Activation('relu'))
        model.add(MaxPooling2D(pool_size=(2, 2)))
        model.add(Dropout(0.25))
    model.add(Flatten())
    for units in (256, 512):
        model.add(Dense(units))
        model.add(BatchNormalization())
        model.add(Activation('relu'))
        model.add(Dropout(0.5))
    model.add(Dense(len(CLASSES), activation='softmax'))
    model.compile(optimizer=Adam(learning_rate=0.0001), loss='categorical_crossentropy', metrics=['accuracy'])
    return model


def main():
    parser = argparse.ArgumentParser(description='Train the emotion detection model.')
    parser.add_argument('--data', default='Datastet', help='folder containing train/ and test/')
    parser.add_argument('--epochs', type=int, default=50, help='maximum epochs; stops early when it no longer improves')
    parser.add_argument('--batch-size', type=int, default=64)
    parser.add_argument('--output', default='emotion_detection_model.h5')
    args = parser.parse_args()

    for split in ('train', 'test'):
        for name in CLASSES:
            folder = os.path.join(args.data, split, name)
            if not os.path.isdir(folder):
                sys.exit(f'Missing folder: {folder}. See "Prepare the model" in README.md.')
    if os.path.exists(args.output):
        sys.exit(f'{args.output} already exists. Move it, or choose another name with --output.')

    train, test = load_data(args.data, args.batch_size)
    if not train.n or not test.n:
        sys.exit(f'No images found in {args.data}. See "Prepare the model" in README.md.')
    model = build_model()
    model.summary()
    model.fit(
        train,
        epochs=args.epochs,
        validation_data=test,
        callbacks=[
            # Keep only the version with the best accuracy on the test images
            ModelCheckpoint(args.output, monitor='val_accuracy', mode='max', save_best_only=True, verbose=1),
            EarlyStopping(monitor='val_loss', patience=10, verbose=1),
            ReduceLROnPlateau(monitor='val_loss', factor=0.2, patience=3, min_lr=0.00001, verbose=1),
        ]
    )

    # Report on the saved file, since that is what the app uses
    predicted = np.argmax(load_model(args.output, compile=False).predict(test), axis=1)
    labels = range(len(CLASSES))
    print(confusion_matrix(test.classes, predicted, labels=labels))
    print(classification_report(test.classes, predicted, labels=labels, target_names=CLASSES, zero_division=0))
    print(f'Saved the best model to {args.output}')


if __name__ == '__main__':
    main()
