try:
    import mediapipe as mp
    print("MediaPipe imported successfully")
    
    mp_selfie_segmentation = mp.solutions.selfie_segmentation
    segmenters = mp_selfie_segmentation.SelfieSegmentation(model_selection=1)
    print("SelfieSegmentation initialized successfully")
except Exception as e:
    print(f"Error: {e}")
