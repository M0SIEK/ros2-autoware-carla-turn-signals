import math
import time
import carla
import rclpy
from rclpy.node import Node
from autoware_vehicle_msgs.msg import TurnIndicatorsReport, HazardLightsReport
from autoware_control_msgs.msg import Control
from autoware_planning_msgs.msg import Trajectory


def get_yaw_from_quaternion(q) -> float:
    siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
    cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny_cosp, cosy_cosp)


def normalize_angle(angle: float) -> float:
    while angle > math.pi:
        angle -= 2.0 * math.pi
    while angle < -math.pi:
        angle += 2.0 * math.pi
    return angle


class CarlaTurnSignalBridge(Node):
    def __init__(self):
        super().__init__('carla_turn_signal_bridge')

        self.client = carla.Client('localhost', 2000)
        self.client.set_timeout(10.0)
        self.world = self.client.get_world()
        self.carla_map = self.world.get_map()
        self.ego_vehicle = None

        self.get_logger().info('Szukam pojazdu Autoware w CARLA...')
        while self.ego_vehicle is None:
            vehicles = self.world.get_actors().filter('vehicle.*')
            for actor in vehicles:
                role = actor.attributes.get('role_name', '')
                if role in ['hero', 'ego_vehicle', 'autoware'] or len(vehicles) == 1:
                    self.ego_vehicle = actor
                    break
            if self.ego_vehicle is None:
                time.sleep(1.0)

        self.get_logger().info(f'Połączono z pojazdem: {self.ego_vehicle.type_id} (ID: {self.ego_vehicle.id})')

        self.steering_angle = 0.0
        self.trajectory_turn_angle = 0.0
        self.last_state = 'OFF'
        self.candidate_state = 'OFF'
        self.candidate_count = 0
        self.blink_start_time = 0.0

        self.create_subscription(
            Control,
            '/control/command/control_cmd',
            self.control_callback,
            10
        )
        self.create_subscription(
            Trajectory,
            '/planning/scenario_planning/trajectory',
            self.trajectory_callback,
            10
        )

        self.report_pub = self.create_publisher(
            TurnIndicatorsReport,
            '/rviz/turn_indicators_status',
            10
        )
        self.hazard_pub = self.create_publisher(
            HazardLightsReport,
            '/rviz/hazard_lights_status',
            10
        )

        # 20 Hz (co 0.05 s)
        self.create_timer(0.05, self.update_lights)

    def control_callback(self, msg: Control):
        self.steering_angle = msg.lateral.steering_tire_angle

    def trajectory_callback(self, msg: Trajectory):
        # Obliczamy różnicę kursu między aktualną pozycją (punkt 0) a punktem ~12-15 m przed autem
        pts = msg.points
        if len(pts) < 5:
            self.trajectory_turn_angle = 0.0
            return

        start_pose = pts[0].pose
        start_yaw = get_yaw_from_quaternion(start_pose.orientation)

        target_pose = pts[-1].pose
        for p in pts:
            dx = p.pose.position.x - start_pose.position.x
            dy = p.pose.position.y - start_pose.position.y
            dist = math.hypot(dx, dy)
            if dist >= 13.0:
                target_pose = p.pose
                break

        target_yaw = get_yaw_from_quaternion(target_pose.orientation)
        self.trajectory_turn_angle = normalize_angle(target_yaw - start_yaw)

    def is_near_junction(self) -> bool:
        if self.ego_vehicle is None:
            return False
        loc = self.ego_vehicle.get_location()
        wp = self.carla_map.get_waypoint(loc, project_to_road=True)
        if wp is None:
            return False
        if wp.is_junction:
            return True
        # Sprawdzamy 8 m oraz 16 m przed autem, aby wykryć skrzyżowanie z wyprzedzeniem
        for dist in (8.0, 16.0):
            next_wps = wp.next(dist)
            if any(nwp.is_junction for nwp in next_wps):
                return True
        return False

    def update_lights(self):
        if self.ego_vehicle is None:
            return

        raw_state = 'OFF'

        if self.is_near_junction():
            # Wczesna detekcja z trajektorii (zakręt > ~20 stopni na najbliższych 13 m)
            # LUB bezpośredni skręt kierownicy (> 0.12 rad)
            if self.trajectory_turn_angle > 0.35 or self.steering_angle > 0.12:
                raw_state = 'LEFT'
            elif self.trajectory_turn_angle < -0.35 or self.steering_angle < -0.12:
                raw_state = 'RIGHT'

        # Szybszy debouncing: 3 kolejne próbki (0.15 s)
        if raw_state == self.candidate_state:
            self.candidate_count += 1
        else:
            self.candidate_state = raw_state
            self.candidate_count = 1

        new_state = self.last_state
        if self.candidate_count >= 3:
            new_state = raw_state

        if new_state != self.last_state and new_state != 'OFF':
            self.blink_start_time = time.time()

        # Naturalny takt przerywacza: 0.45 s zapalony, 0.45 s zgaszony
        elapsed = time.time() - self.blink_start_time
        is_lit = (elapsed % 0.9) < 0.45

        now_stamp = self.get_clock().now().to_msg()

        report_msg = TurnIndicatorsReport()
        report_msg.stamp = now_stamp
        if new_state == 'LEFT' and is_lit:
            report_msg.report = TurnIndicatorsReport.ENABLE_LEFT
        elif new_state == 'RIGHT' and is_lit:
            report_msg.report = TurnIndicatorsReport.ENABLE_RIGHT
        else:
            report_msg.report = TurnIndicatorsReport.DISABLE
        self.report_pub.publish(report_msg)

        hazard_msg = HazardLightsReport()
        hazard_msg.stamp = now_stamp
        hazard_msg.report = HazardLightsReport.DISABLE
        self.hazard_pub.publish(hazard_msg)

        current_lights = self.ego_vehicle.get_light_state()
        current_lights &= ~(carla.VehicleLightState.LeftBlinker | carla.VehicleLightState.RightBlinker)
        if new_state == 'LEFT':
            current_lights |= carla.VehicleLightState.LeftBlinker
        elif new_state == 'RIGHT':
            current_lights |= carla.VehicleLightState.RightBlinker
        self.ego_vehicle.set_light_state(carla.VehicleLightState(current_lights))

        if new_state != self.last_state:
            self.last_state = new_state
            if new_state == 'LEFT':
                self.get_logger().info(
                    f'Kierunkowskaz: LEWY (traj={self.trajectory_turn_angle:.2f} rad, skręt={self.steering_angle:.2f} rad)'
                )
            elif new_state == 'RIGHT':
                self.get_logger().info(
                    f'Kierunkowskaz: PRAWY (traj={self.trajectory_turn_angle:.2f} rad, skręt={self.steering_angle:.2f} rad)'
                )
            else:
                self.get_logger().info('Kierunkowskaz: WYŁĄCZONY (jazda na wprost lub łuk poza skrzyżowaniem)')


def main(args=None):
    rclpy.init(args=args)
    node = CarlaTurnSignalBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
