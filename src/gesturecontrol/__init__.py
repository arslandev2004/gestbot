"""GestureControl AI: hand gesture recognition for virtual robot control."""

import os

# Media Foundation with hardware transforms can take 20+ seconds to open a webcam on Windows.
# It must be set before OpenCV is imported anywhere, so it lives in the package root.
# An explicit user setting wins.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
