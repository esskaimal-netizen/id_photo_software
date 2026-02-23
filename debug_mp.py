import sys
try:
    import mediapipe
    print(f"MediaPipe dir: {dir(mediapipe)}")
    try:
        import mediapipe.python.solutions
        print("Imported mediapipe.python.solutions")
    except ImportError as e:
        print(f"Failed to import mediapipe.python.solutions: {e}")

    import mediapipe as mp
    if hasattr(mp, 'solutions'):
        print("mp.solutions found")
    else:
        print("mp.solutions NOT found")
        
except Exception as e:
    print(f"Error: {e}")
