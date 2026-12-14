/*
 * libcamera.so stub for AOSP Honeycomb 3.1 on SM-T110.
 *
 * The P7510 libcameraservice -> libseccameraadaptor chain is hard-linked to
 * libcamera.so, whose real (Tegra) version needs libnvomx/libnvos. A missing
 * or unloadable libcamera.so makes mediaserver fail to start -> bootloop.
 * The T110's camera HAL is a 4.2 camera_module_t, which Honeycomb's C++
 * CameraHardwareInterface cannot drive, so this stub reports zero cameras.
 */
struct CameraInfo { int facing; int orientation; };

int HAL_getNumberOfCameras(void) { return 0; }

void HAL_getCameraInfo(int cameraId, struct CameraInfo *info)
{
    (void)cameraId;
    if (info) { info->facing = 0; info->orientation = 0; }
}

/* extern "C" sp<CameraHardwareInterface> HAL_openCameraHardware(int):
 * sp<> is non-trivial, so under the ARM EABI it is returned through a hidden
 * pointer in r0. Return a null sp. */
void HAL_openCameraHardware(void **ret, int cameraId)
{
    (void)cameraId;
    *ret = 0;
}
