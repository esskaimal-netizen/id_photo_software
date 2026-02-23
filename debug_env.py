try:
    import onnxruntime
    print(f"onnxruntime version: {onnxruntime.__version__}")
except ImportError as e:
    print(f"ImportError: {e}")
except Exception as e:
    print(f"Error: {e}")

try:
    from rembg import remove
    print("rembg imported successfully")
except Exception as e:
    print(f"rembg error: {e}")
