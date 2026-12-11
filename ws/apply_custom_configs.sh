#!/usr/bin/env bash
set -e

RVIZ_CFG="/opt/autoware/autoware_launch/share/autoware_launch/rviz/autoware.rviz"
SENSOR_CFG="/opt/autoware/autoware_carla_interface/share/autoware_carla_interface/config/sensor_mapping_light_weight.yaml"

sudo sed -i 's|Turn Signals Topic: /vehicle/status/turn_indicators_status|Turn Signals Topic: /rviz/turn_indicators_status|g' "$RVIZ_CFG"
sudo sed -i 's|Hazard Lights Topic: /vehicle/status/hazard_lights_status|Hazard Lights Topic: /rviz/hazard_lights_status|g' "$RVIZ_CFG"
sudo sed -i 's/fov: 120.0/fov: 50.0/g' "$SENSOR_CFG"

echo "Konfiguracja RViz2 oraz sensora CAM_FRONT (FOV=50.0) została pomyślnie zaktualizowana."
