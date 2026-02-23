import sys
import os

print(f"Python version: {sys.version}")

print("Checking onnxruntime...")
try:
    import onnxruntime as ort
    print(f"onnxruntime version: {ort.__version__}")
    print(f"Available providers: {ort.get_available_providers()}")
except ImportError:
    print("CRITICAL: onnxruntime is NOT installed or cannot be imported.")
except Exception as e:
    print(f"Error importing onnxruntime: {e}")

try:
    print("Importing rembg...")
    from rembg import remove, new_session
    print("rembg imported successfully.")
    
    # Try explicitly creating a session
    print("Creating rembg session...")
    # 'u2net' is the default model
    session = new_session("u2net") 
    print("Session created successfully.")

except Exception as e:
    print(f"Error with rembg: {e}")

# ... (keep the rest if needed, but the session creation is the key failure point usually)

