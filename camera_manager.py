import os
import time
import ctypes
import threading

# Canon SDK is optional — only import if EDSDK.dll likely exists
try:
    from canon_sdk import (
        CanonSDK, EdsObjectEventHandler, EdsDirectoryItemInfo, EDS_ERR_OK,
        kEdsCameraCommand_TakePicture, kEdsSaveTo_Host, kEdsSaveTo_Camera,
        kEdsPropID_ISOSpeed, kEdsPropID_Av, kEdsPropID_Tv
    )
    CANON_SDK_IMPORTABLE = True
except Exception:
    CANON_SDK_IMPORTABLE = False
    EDS_ERR_OK = 0  # placeholder so rest of file doesn't break

class CameraManager:
    def __init__(self, download_dir="captured_photos"):
        self.camera = None
        self.session_open = False
        self.download_dir = download_dir
        self.latest_image_path = None
        self.image_ready_callback = None

        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)

        # Try to load Canon SDK only if importable
        if CANON_SDK_IMPORTABLE:
            self.sdk = CanonSDK()
            if self.sdk.is_loaded:
                self._object_event_handler = EdsObjectEventHandler(self.handle_object_event)
            else:
                self.sdk = None
        else:
            self.sdk = None

    @property
    def canon_available(self):
        return self.sdk is not None

    def connect(self):
        """Try to connect to Canon camera via SDK."""
        if not self.canon_available:
            return False, "Canon SDK not available."

        self.camera = self.sdk.get_first_camera()
        if not self.camera:
            return False, "No Canon camera detected."

        err = self.sdk.edsdk.EdsOpenSession(self.camera)
        if err != EDS_ERR_OK:
            return False, f"Failed to open session: {err}"

        self.session_open = True

        # Set SaveTo to Host (Computer)
        save_to = ctypes.c_uint(kEdsSaveTo_Host)
        self.sdk.edsdk.EdsSetPropertyData(self.camera, 0x0000000b, 0, 4, ctypes.byref(save_to))

        # Set Object Event Handler (for file download)
        err = self.sdk.edsdk.EdsSetObjectEventHandler(
            self.camera, 0x00000200, self._object_event_handler, None
        )

        return True, "Connected to Canon camera"

    def disconnect(self):
        if self.camera and self.session_open:
            self.sdk.edsdk.EdsCloseSession(self.camera)
            self.sdk.edsdk.EdsRelease(self.camera)
            self.session_open = False
        self.sdk.terminate()

    def capture_image(self):
        if not self.session_open:
            return False, "Camera not connected"
            
        err = self.sdk.edsdk.EdsSendCommand(self.camera, kEdsCameraCommand_TakePicture, 0)
        if err != EDS_ERR_OK:
            return False, f"Capture failed: {err}"
            
        return True, "Capture command sent"

    def set_iso(self, iso_value):
        # Human readable to EDSDK Property Value
        # 0x00=Auto, 0x48=100, 0x50=200, 0x58=400, 0x60=800, 0x68=1600, 0x70=3200
        mapping = {
            "Auto": 0x00, "100": 0x48, "200": 0x50, "400": 0x58, "800": 0x60, "1600": 0x68, "3200": 0x70
        }
        val = mapping.get(str(iso_value), 0x00)
        
        if not self.session_open:
            return
        
        iso_code = ctypes.c_uint(val)
        self.sdk.edsdk.EdsSetPropertyData(self.camera, kEdsPropID_ISOSpeed, 0, 4, ctypes.byref(iso_code))

    def set_aperture(self, av_label):
        # 0x0D = F1.8, 0x15 = F2.8, 0x1D = F4.0, 0x25 = F5.6, 0x2D = F8.0
        mapping = {
            "F1.8": 0x0D, "F2.8": 0x15, "F4.0": 0x1D, "F5.6": 0x25, "F8.0": 0x2D, "F11": 0x33, "F16": 0x3C
        }
        val = mapping.get(str(av_label), 0x2D) # Default F8.0

        if not self.session_open:
            return

        av_code = ctypes.c_uint(val)
        self.sdk.edsdk.EdsSetPropertyData(self.camera, kEdsPropID_Av, 0, 4, ctypes.byref(av_code))

    def set_shutter_speed(self, tv_label):
        # 0x60 = 1/125, 0x68 = 1/250, 0x48 = 1/30
        mapping = {
            "1/30": 0x48, "1/60": 0x58, "1/125": 0x60, "1/250": 0x68, "1/500": 0x70, "1/1000": 0x75
        }
        val = mapping.get(str(tv_label), 0x60) # Default 1/125

        if not self.session_open:
            return

        tv_code = ctypes.c_uint(val)
        self.sdk.edsdk.EdsSetPropertyData(self.camera, kEdsPropID_Tv, 0, 4, ctypes.byref(tv_code))

    def handle_object_event(self, event, object_ref, context):
        # 0x00000200 = kEdsObjectEvent_DirItemCreated
        if event == 0x00000200:
            self.download_image(object_ref)
        return EDS_ERR_OK

    def download_image(self, directory_item):
        dir_info = EdsDirectoryItemInfo()
        err = self.sdk.edsdk.EdsGetDirectoryItemInfo(directory_item, ctypes.byref(dir_info))
        
        if err == EDS_ERR_OK:
            filename = dir_info.szFileName.decode('utf-8')
            save_path = os.path.join(self.download_dir, filename)
            
            # Create File Stream
            stream = ctypes.c_void_p()
            err = self.sdk.edsdk.EdsCreateFileStream(save_path.encode('utf-8'), 1, 0, ctypes.byref(stream)) # kEdsFileCreateDisposition_CreateAlways = 1
            
            if err == EDS_ERR_OK:
                # Download
                err = self.sdk.edsdk.EdsDownload(directory_item, dir_info.size, stream)
            
            # Release Stream
            if stream:
                self.sdk.edsdk.EdsRelease(stream)
                
            # Complete
            self.sdk.edsdk.EdsDownloadComplete(directory_item)
            
            self.latest_image_path = save_path
            print(f"Downloaded to {save_path}")
            
            if self.image_ready_callback:
                self.image_ready_callback(save_path)
        
        self.sdk.edsdk.EdsRelease(directory_item)
        return EDS_ERR_OK
