import cv2
import PIL.Image, PIL.ImageTk
import numpy as np
import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
from camera_manager import CameraManager
# Background removal disabled due to onnxruntime crashes
# try:
#     from rembg import remove
#     REMBG_AVAILABLE = True
# except Exception as e:
#     REMBG_AVAILABLE = False
#     print(f"Warning: rembg failed to load ({e}). Background removal disabled.")

import io
import os

# Set appearance mode and default color theme
ctk.set_appearance_mode("System")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

class IDPhotoApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("ID Photo Software")
        self.geometry("1100x700")

        # Camera setup
        self.camera_index = 0
        self.cap = None
        self.available_cameras = self.list_available_cameras()

        # Canon SDK Manager (optional)
        self.camera_manager = CameraManager()
        if self.camera_manager.canon_available:
            self.canon_connected, self.canon_status = self.camera_manager.connect()
        else:
            self.canon_connected = False
            self.canon_status = "Canon SDK not found — using plug-and-play camera"
        print(f"Camera Status: {self.canon_status}")

        # UI Layout
        self.setup_ui()

        # State
        self.current_frame = None
        self.processed_image = None
        self.is_processing = False
        self.stop_camera = False
        self.burst_images = []

        # Start camera preview
        self.start_camera()

    def list_available_cameras(self):
        """Scan first 6 indexes for available cameras and return friendly labels."""
        available = []
        for i in range(6):
            # Use CAP_DSHOW on Windows for faster detection
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            if cap.isOpened():
                # Try to read a frame to confirm the camera works
                ret, _ = cap.read()
                if ret:
                    available.append(f"Camera {i}")
                cap.release()
        return available if available else ["No Camera Found"]

    def start_camera(self):
        """Open/restart the selected camera stream."""
        if self.cap is not None:
            self.stop_camera = True
            if self.cap.isOpened():
                self.cap.release()
            self.cap = None

        selection = self.camera_selection.get()
        if selection == "No Camera Found":
            self.status_label.configure(text="No camera detected. Please plug in a camera.")
            return

        try:
            index = int(selection.split()[-1])
        except Exception:
            index = 0

        # Use DirectShow backend on Windows for reliable plug-and-play detection
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.status_label.configure(text=f"Error: Could not open {selection}.")
            return

        # Set reasonable resolution
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        self.stop_camera = False
        self.status_label.configure(text=f"✓ {selection} live. Click Capture to take photo.")
        self.update_camera()

    def setup_ui(self):
        # Configure grid layout (1x2)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left Sidebar (Controls)
        self.sidebar_frame = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, rowspan=4, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="ID Photo Gen", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.camera_label = ctk.CTkLabel(self.sidebar_frame, text="Select Camera:", anchor="w")
        self.camera_label.grid(row=1, column=0, padx=20, pady=(10, 0))

        self.camera_selection = ctk.CTkComboBox(self.sidebar_frame, values=self.available_cameras, command=self.change_camera)
        self.camera_selection.grid(row=2, column=0, padx=20, pady=(10, 10))
        if self.available_cameras:
            self.camera_selection.set(self.available_cameras[0])

        self.btn_capture = ctk.CTkButton(
            self.sidebar_frame, text="📸  Capture Photo",
            command=self.capture_and_process,
            height=40, font=ctk.CTkFont(size=14, weight="bold")
        )
        self.btn_capture.grid(row=3, column=0, padx=20, pady=10)

        # Canon-specific settings (only shown when Canon is connected)
        if self.canon_connected:
            self.settings_frame = ctk.CTkFrame(self.sidebar_frame)
            self.settings_frame.grid(row=4, column=0, padx=10, pady=10, sticky="ew")

            ctk.CTkLabel(self.settings_frame, text="📷 Canon Settings", font=ctk.CTkFont(weight="bold")).grid(
                row=0, column=0, columnspan=2, padx=5, pady=4
            )
            ctk.CTkLabel(self.settings_frame, text="ISO").grid(row=1, column=0, padx=5, pady=2)
            self.combo_iso = ctk.CTkComboBox(
                self.settings_frame, values=["Auto", "100", "200", "400", "800", "1600"],
                width=80, command=lambda x: self.camera_manager.set_iso(x)
            )
            self.combo_iso.grid(row=1, column=1, padx=5, pady=2)

            ctk.CTkLabel(self.settings_frame, text="Av").grid(row=2, column=0, padx=5, pady=2)
            self.combo_av = ctk.CTkComboBox(
                self.settings_frame, values=["F1.8", "F2.8", "F4.0", "F5.6", "F8.0"],
                width=80, command=lambda x: self.camera_manager.set_aperture(x)
            )
            self.combo_av.grid(row=2, column=1, padx=5, pady=2)

            ctk.CTkLabel(self.settings_frame, text="Tv").grid(row=3, column=0, padx=5, pady=2)
            self.combo_tv = ctk.CTkComboBox(
                self.settings_frame, values=["1/60", "1/125", "1/250", "1/500"],
                width=80, command=lambda x: self.camera_manager.set_shutter_speed(x)
            )
            self.combo_tv.grid(row=3, column=1, padx=5, pady=2)

            self.check_burst = ctk.CTkCheckBox(self.sidebar_frame, text="Burst Mode (3 shots)")
            self.check_burst.grid(row=5, column=0, padx=20, pady=5)
        else:
            cam_info = "🟢 Plug-and-play camera" if self.available_cameras[0] != "No Camera Found" else "❌ No camera detected"
            ctk.CTkLabel(
                self.sidebar_frame, text=cam_info,
                text_color="#4CAF50" if "Plug" in cam_info else "#f44336"
            ).grid(row=4, column=0, padx=10, pady=4)

        self.status_label = ctk.CTkLabel(self.sidebar_frame, text="Ready", anchor="w")
        self.status_label.grid(row=6, column=0, padx=20, pady=(10, 20))
        
        self.btn_save = ctk.CTkButton(self.sidebar_frame, text="Save Printable (6x4)", command=self.save_photo, state="disabled", fg_color="green")
        self.btn_save.grid(row=7, column=0, padx=20, pady=(10, 20))

        # Right Main Area (Preview)
        self.main_frame = ctk.CTkFrame(self, corner_radius=0)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        
        # Split main frame into two for Live View and Result
        self.main_frame.grid_columnconfigure(0, weight=1) # Live
        self.main_frame.grid_columnconfigure(1, weight=1) # Result
        self.main_frame.grid_rowconfigure(0, weight=1)

        # Live Camera Feed
        self.live_view_frame = ctk.CTkFrame(self.main_frame)
        self.live_view_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        self.live_label = ctk.CTkLabel(self.live_view_frame, text="Live Camera")
        self.live_label.pack(pady=5)
        
        self.camera_canvas = ctk.CTkLabel(self.live_view_frame, text="") # Use Label to display image
        self.camera_canvas.pack(fill="both", expand=True, padx=5, pady=5)

        # Processed Result
        self.result_frame = ctk.CTkFrame(self.main_frame)
        self.result_frame.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)

        self.result_label = ctk.CTkLabel(self.result_frame, text="Preview (Single ID)")
        self.result_label.pack(pady=5)

        self.result_canvas = ctk.CTkLabel(self.result_frame, text="No Image Processed")
        self.result_canvas.pack(fill="both", expand=True, padx=5, pady=5)

    def change_camera(self, choice):
        self.start_camera()

    def update_camera(self):
        if self.stop_camera:
            return
            
        ret, frame = self.cap.read()
        if ret:
            # OpenCV is BGR, Pillow needs RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            self.current_frame = frame_rgb
            
            # Resize for display
             # We need to get the actual size of the label to resize properly
            display_w = self.camera_canvas.winfo_width()
            display_h = self.camera_canvas.winfo_height()
            
            if display_w > 1 and display_h > 1:
                img_pil = PIL.Image.fromarray(frame_rgb)
                # Maintain aspect ratio
                img_ratio = img_pil.width / img_pil.height
                target_ratio = display_w / display_h
                
                if img_ratio > target_ratio:
                    new_w = display_w
                    new_h = int(display_w / img_ratio)
                else:
                    new_h = display_h
                    new_w = int(display_h * img_ratio)
                    
                img_pil = img_pil.resize((new_w, new_h), PIL.Image.LANCZOS)
                self.photo = ctk.CTkImage(light_image=img_pil, dark_image=img_pil, size=(new_w, new_h))
                self.camera_canvas.configure(image=self.photo, text="")
            
        self.after(30, self.update_camera)

    def capture_and_process(self):
        if self.is_processing:
            return

        self.is_processing = True
        self.btn_capture.configure(state="disabled")
        
        if self.canon_connected:
            self.status_label.configure(text="Capturing on Canon...")
            self.update()
            
            # Check for Burst loop logic
            shots = 3 if self.check_burst.get() else 1
            self.burst_images = []
            
            threading.Thread(target=self.capture_canon_thread, args=(shots,)).start()
        else:
            # Fallback to Webcam Capture
            if self.current_frame is None:
                self.is_processing = False
                self.btn_capture.configure(state="normal")
                return

            self.status_label.configure(text="Processing Webcam Image...")
            self.update()

            # Run processing in a separate thread
            thread = threading.Thread(target=self.process_image_thread)
            thread.start()

    def capture_canon_thread(self, shots):
        try:
            for i in range(shots):
                self.camera_manager.latest_image_path = None
                success, msg = self.camera_manager.capture_image()
                if not success:
                    print(f"Capture failed: {msg}")
                    continue
                
                # Wait for download (simple polling with timeout)
                timeout = 5 # seconds
                start_time = time.time()
                while self.camera_manager.latest_image_path is None:
                    if time.time() - start_time > timeout:
                        print("Timeout waiting for image download")
                        break
                    time.sleep(0.1)
                
                if self.camera_manager.latest_image_path:
                    # Load and store
                    img = PIL.Image.open(self.camera_manager.latest_image_path)
                    self.burst_images.append(img.copy())
                    print(f"Captured {i+1}/{shots}")
            
            self.after(0, self.open_selector_window)
        except Exception as e:
            print(f"Canon logic error: {e}")
            self.after(0, lambda: self.show_error(str(e)))

    def open_selector_window(self):
        if not self.burst_images:
            self.show_error("No images captured from Canon.")
            return
            
        if len(self.burst_images) == 1:
            # Skip selection if only 1 image
            self.current_frame = np.array(self.burst_images[0]) # Convert back to numpy for consistent processing
            self.process_image_thread(use_pil_image=self.burst_images[0])
            return

        # Open Selection Window
        self.selector = ctk.CTkToplevel(self)
        self.selector.title("Select Best Photo")
        self.selector.geometry("800x400")
        self.selector.grab_set() # Modal
        
        frame = ctk.CTkFrame(self.selector)
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Display images in a grid
        for i, img in enumerate(self.burst_images):
            # Thumbnail
            thumb = img.copy()
            thumb.thumbnail((250, 250))
            ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=thumb.size)
            
            btn = ctk.CTkButton(frame, image=ctk_img, text=f"Select #{i+1}", compound="top",
                                command=lambda idx=i: self.select_image(idx))
            btn.grid(row=0, column=i, padx=10, pady=10)

    def select_image(self, index):
        selected_img = self.burst_images[index]
        self.selector.destroy()
        
        # Proceed with processing
        # Need to signal main thread or process directly?
        # Since we are in main thread (after callback), we can call thread starter
        self.status_label.configure(text=f"Selected #{index+1}. Processing...")
        threading.Thread(target=self.process_image_thread, kwargs={'use_pil_image': selected_img}).start()

    def process_image_thread(self, use_pil_image=None):
        try:
            # 1. Convert to PIL Image
            if use_pil_image:
                org_img = use_pil_image
            else:
                org_img = PIL.Image.fromarray(self.current_frame)

            # 2. Skip Background Removal (per user request due to crashes)
            no_bg_img = org_img.convert("RGBA")
                
            # 3. Create pure white background (effectively just flattening transparency if any)
            white_bg = PIL.Image.new("RGB", no_bg_img.size, (255, 255, 255))
            
            # 4. Composite
            white_bg.paste(no_bg_img, (0, 0), no_bg_img)
            
            # 5. Crop and Resize to 35x45mm at 300 DPI
            # 35mm = 413 px, 45mm = 531 px
            target_w = 413
            target_h = 531
            
            processed = self.smart_resize(white_bg, target_w, target_h)
            
            # 6. Create Printable Canvas (6x4 inch)
            # 6 inch = 1800 px, 4 inch = 1200 px at 300 DPI
            canvas_w = 1800
            canvas_h = 1200
            printable_canvas = PIL.Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
            
            # Layout: 4 columns, 2 rows = 8 photos
            # Gap calculation
            # Total width used: 4 * 413 = 1652. Remaining: 148. Gap: ~29 px
            # Total height used: 2 * 531 = 1062. Remaining: 138. Gap: ~46 px
            
            cols = 4
            rows = 2
            start_x = (canvas_w - (cols * target_w)) // (cols + 1)
            start_y = (canvas_h - (rows * target_h)) // (rows + 1)
            gap_x = start_x
            gap_y = start_y
            
            for r in range(rows):
                for c in range(cols):
                    x = start_x + c * (target_w + gap_x)
                    y = start_y + r * (target_h + gap_y)
                    printable_canvas.paste(processed, (x, y))
            
            self.processed_single = processed
            self.printable_canvas = printable_canvas

            # Update UI in main thread
            self.after(0, self.show_result)

        except Exception as e:
            self.after(0, lambda: self.show_error(str(e)))

    def smart_resize(self, img, target_w, target_h):
        # Center crop to target aspect ratio then resize
        target_ratio = target_w / target_h
        img_ratio = img.width / img.height
        
        if img_ratio > target_ratio:
            new_height = img.height
            new_width = int(new_height * target_ratio)
            left = (img.width - new_width) // 2
            top = 0
            right = left + new_width
            bottom = img.height
        else:
            new_width = img.width
            new_height = int(new_width / target_ratio)
            top = (img.height - new_height) // 2
            left = 0
            bottom = top + new_height
            right = img.width
            
        img_cropped = img.crop((left, top, right, bottom))
        img_resized = img_cropped.resize((target_w, target_h), PIL.Image.LANCZOS)
        return img_resized


    def show_result(self):
        self.is_processing = False
        self.btn_capture.configure(state="normal")
        self.btn_save.configure(state="normal")
        self.status_label.configure(text="Done! Ready to Save.")
        
        # Display Single ID Photo
        display_w = self.result_canvas.winfo_width()
        display_h = self.result_canvas.winfo_height()
        
        if display_w > 1 and display_h > 1:
            img_display = self.processed_single.copy()
            # Fit to display
            img_ratio = img_display.width / img_display.height
            target_ratio = display_w / display_h
            
            if img_ratio > target_ratio:
                new_w = display_w
                new_h = int(display_w / img_ratio)
            else:
                new_h = display_h
                new_w = int(display_h * img_ratio)

            img_display = img_display.resize((new_w, new_h), PIL.Image.LANCZOS)
            self.result_photo = ctk.CTkImage(light_image=img_display, dark_image=img_display, size=(new_w, new_h))
            self.result_canvas.configure(image=self.result_photo, text="")

    def show_error(self, message):
        self.is_processing = False
        self.btn_capture.configure(state="normal")
        self.status_label.configure(text="Error occurred.")
        messagebox.showerror("Processing Error", message)

    def save_photo(self):
        if self.printable_canvas:
            file_path = filedialog.asksaveasfilename(defaultextension=".jpg",
                                                     filetypes=[("JPEG files", "*.jpg"), ("PNG files", "*.png")],
                                                     initialfile="id_photos_6x4.jpg")
            if file_path:
                self.printable_canvas.save(file_path, quality=95)
                self.status_label.configure(text=f"Saved to {os.path.basename(file_path)}")
                messagebox.showinfo("Saved", f"File saved successfully to:\n{file_path}")

    def on_closing(self):
        self.stop_camera = True
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()
        self.destroy()

if __name__ == "__main__":
    app = IDPhotoApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
