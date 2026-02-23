import ctypes
import os
import platform
import time
from ctypes import byref, c_int, c_uint, c_void_p, create_string_buffer, Structure, POINTER, CFUNCTYPE

# Constants (Partial list for Canon EDSDK)
# Error Codes
EDS_ERR_OK = 0x00000000
EDS_ERR_DIR_NOT_FOUND = 0x00000060
EDS_ERR_FILE_NOT_FOUND = 0x00000061

# Type Definitions
EdsVoid = c_void_p
EdsBool = c_int
EdsInt8 = c_int
EdsUInt32 = c_uint
EdsError = c_uint
EdsBaseRef = c_void_p
EdsCameraRef = EdsBaseRef
EdsCameraListRef = EdsBaseRef
EdsEvfImageRef = EdsBaseRef
EdsStreamRef = EdsBaseRef
EdsImageRef = EdsBaseRef
EdsDirectoryItemRef = EdsBaseRef

# Callbacks
EdsObjectEventHandler = CFUNCTYPE(EdsError, EdsUInt32, EdsBaseRef, EdsVoid)
EdsPropertyEventHandler = CFUNCTYPE(EdsError, EdsUInt32, EdsUInt32, EdsUInt32, EdsBaseRef, EdsVoid)
EdsStateEventHandler = CFUNCTYPE(EdsError, EdsUInt32, EdsUInt32, EdsBaseRef, EdsVoid)
EdsCameraAddedHandler = CFUNCTYPE(EdsError, EdsVoid)
EdsProgressCallback = CFUNCTYPE(EdsError, EdsUInt32, EdsVoid, c_int)

# Property IDs
kEdsPropID_ISOSpeed = 0x00000402
kEdsPropID_Av = 0x00000404
kEdsPropID_Tv = 0x00000405
kEdsPropID_AEMode = 0x00000400
kEdsPropID_ProductName = 0x00000002
kEdsPropID_BatteryLevel = 0x00000408
kEdsPropID_Evf_OutputDevice = 0x00000500
kEdsPropID_Evf_Mode = 0x00000501

# Camera Commands
kEdsCameraCommand_TakePicture = 0x00000000
kEdsCameraCommand_ExtendShutDownTimer = 0x00000001
kEdsCameraCommand_BulbStart = 0x00000002
kEdsCameraCommand_BulbEnd = 0x00000003
kEdsCameraCommand_DoEvfAf = 0x00000102
kEdsCameraCommand_DriveLensEvf = 0x00000103
kEdsCameraCommand_PressShutterButton = 0x00000004

# Save To
kEdsSaveTo_Camera = 1
kEdsSaveTo_Host = 2
kEdsSaveTo_Both = 3

class EdsDirectoryItemInfo(Structure):
    _fields_ = [
        ("size", EdsUInt32),
        ("isFolder", EdsBool),
        ("groupID", EdsUInt32),
        ("option", EdsUInt32),
        ("szFileName", ctypes.c_char * 256),
        ("format", EdsUInt32)
    ]

# SDK Loader
class CanonSDK:
    def __init__(self, dll_path=None):
        self.edsdk = None
        self.is_loaded = False
        
        # Try to locate EDSDK.dll
        possible_paths = [
            "EDSDK.dll",
            "edsdk.dll",
            os.path.join(os.getcwd(), "EDSDK.dll"),
            r"C:\Program Files\Canon\EOS Digital SDK\EDSDK\Dll\EDSDK.dll",
            r"C:\Program Files (x86)\Canon\EOS Digital SDK\EDSDK\Dll\EDSDK.dll"
        ]
        
        if dll_path:
            possible_paths.insert(0, dll_path)
            
        for path in possible_paths:
            if os.path.exists(path):
                try:
                    # Use WinDLL for Windows stdcall convention
                    self.edsdk = ctypes.WinDLL(path) if platform.system() == "Windows" else ctypes.CDLL(path)
                    self.is_loaded = True
                    print(f"Loaded EDSDK from {path}")
                    break
                except Exception as e:
                    print(f"Failed to load {path}: {e}")
        
        if not self.is_loaded:
            print("EDSDK.dll not found. Please place it in the project directory.")
            return

        # Define function signatures
        self._setup_signatures()
        
        # Initialize SDK
        err = self.edsdk.EdsInitializeSDK()
        if err != EDS_ERR_OK:
            print(f"EdsInitializeSDK failed: {err}")
            self.is_loaded = False

    def _setup_signatures(self):
        # EdsInitializeSDK
        self.edsdk.EdsInitializeSDK.restype = EdsError
        
        # EdsTerminateSDK
        self.edsdk.EdsTerminateSDK.restype = EdsError

        # EdsGetCameraList
        self.edsdk.EdsGetCameraList.argtypes = [POINTER(EdsCameraListRef)]
        self.edsdk.EdsGetCameraList.restype = EdsError

        # EdsGetChildCount
        self.edsdk.EdsGetChildCount.argtypes = [EdsBaseRef, POINTER(EdsUInt32)]
        self.edsdk.EdsGetChildCount.restype = EdsError

        # EdsGetChildAtIndex
        self.edsdk.EdsGetChildAtIndex.argtypes = [EdsBaseRef, EdsInt8, POINTER(EdsBaseRef)]
        self.edsdk.EdsGetChildAtIndex.restype = EdsError

        # EdsOpenSession
        self.edsdk.EdsOpenSession.argtypes = [EdsCameraRef]
        self.edsdk.EdsOpenSession.restype = EdsError

        # EdsCloseSession
        self.edsdk.EdsCloseSession.argtypes = [EdsCameraRef]
        self.edsdk.EdsCloseSession.restype = EdsError

        # EdsSendCommand
        self.edsdk.EdsSendCommand.argtypes = [EdsCameraRef, EdsUInt32, EdsInt8]
        self.edsdk.EdsSendCommand.restype = EdsError

        # EdsSetPropertyData
        self.edsdk.EdsSetPropertyData.argtypes = [EdsBaseRef, EdsUInt32, EdsInt8, EdsUInt32, EdsVoid]
        self.edsdk.EdsSetPropertyData.restype = EdsError
        
        # EdsGetPropertyData
        self.edsdk.EdsGetPropertyData.argtypes = [EdsBaseRef, EdsUInt32, EdsInt8, EdsUInt32, EdsVoid]
        self.edsdk.EdsGetPropertyData.restype = EdsError

        # EdsSetObjectEventHandler
        self.edsdk.EdsSetObjectEventHandler.argtypes = [EdsCameraRef, EdsUInt32, EdsObjectEventHandler, EdsVoid]
        self.edsdk.EdsSetObjectEventHandler.restype = EdsError

        # EdsGetDirectoryItemInfo
        self.edsdk.EdsGetDirectoryItemInfo.argtypes = [EdsDirectoryItemRef, POINTER(EdsDirectoryItemInfo)]
        self.edsdk.EdsGetDirectoryItemInfo.restype = EdsError

        # EdsDownload
        self.edsdk.EdsDownload.argtypes = [EdsDirectoryItemRef, EdsUInt32, EdsStreamRef]
        self.edsdk.EdsDownload.restype = EdsError

        # EdsDownloadComplete
        self.edsdk.EdsDownloadComplete.argtypes = [EdsDirectoryItemRef]
        self.edsdk.EdsDownloadComplete.restype = EdsError

        # EdsCreateFileStream
        self.edsdk.EdsCreateFileStream.argtypes = [ctypes.c_char_p, EdsUInt32, EdsUInt32, POINTER(EdsStreamRef)]
        self.edsdk.EdsCreateFileStream.restype = EdsError
        
        # EdsRelease
        self.edsdk.EdsRelease.argtypes = [EdsBaseRef]
        self.edsdk.EdsRelease.restype = EdsUInt32

    def terminate(self):
        if self.is_loaded:
            self.edsdk.EdsTerminateSDK()

    def get_first_camera(self):
        if not self.is_loaded:
            return None
        
        camera_list = EdsCameraListRef()
        err = self.edsdk.EdsGetCameraList(byref(camera_list))
        if err != EDS_ERR_OK:
            return None
            
        count = EdsUInt32()
        err = self.edsdk.EdsGetChildCount(camera_list, byref(count))
        
        camera = None
        if count.value > 0:
            camera = EdsCameraRef()
            err = self.edsdk.EdsGetChildAtIndex(camera_list, 0, byref(camera))
        
        self.edsdk.EdsRelease(camera_list)
        return camera

    def check_error(self, err):
        return err == EDS_ERR_OK

