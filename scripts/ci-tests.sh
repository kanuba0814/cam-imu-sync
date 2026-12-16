#!/usr/bin/env bash
# Sync logic tests (no ROS needed). test_sync_node_config.py needs rclpy.
set -euo pipefail
cd "$(dirname "$0")/../src/cam_imu_sync"
"${PYTHON:-python3}" -m pytest -q -p no:cacheprovider test/test_sync_manager.py test/test_fixed_rate_resampler.py
cd ../..
"${PYTHON:-python3}" -m pytest -q -p no:cacheprovider tests/test_timeshift_stats.py
