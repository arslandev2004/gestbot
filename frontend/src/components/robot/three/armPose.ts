/* Puts a performer's hand pose on one arm of the robot: the elbow is solved so the wrist reaches the place, and
   the wrist takes the orientation. `mirror` shows the gesture as a reflection (the robot's left arm). */
import * as THREE from "three";
import type { HandPose } from "../../../features/imitation/pose";
import type { Arm } from "./humanoid";

export const UPPER = 0.33, FORE = 0.31;
const NEUTRAL = { x: 0.36, y: 0.54, z: 0.36 }; // the raised hand, in torso space
const DOWN = new THREE.Vector3(0, -1, 0);
const UP = new THREE.Vector3(0, 1, 0);
const RAD = Math.PI / 180;

export const sideFor = (mirror: boolean): 1 | -1 => (mirror ? 1 : -1);

export function wristTarget(pose: HandPose, side: 1 | -1, out = new THREE.Vector3()): THREE.Vector3 {
  return out.set(side * (NEUTRAL.x + pose.x), NEUTRAL.y + pose.y, NEUTRAL.z + pose.z);
}

export function handOrientation(pose: HandPose, side: 1 | -1, out = new THREE.Quaternion()): THREE.Quaternion {
  const swing = new THREE.Quaternion().setFromAxisAngle(UP, side * pose.yaw * RAD);
  return out.setFromEuler(new THREE.Euler(pose.pitch * RAD, -side * pose.turn * RAD, -side * pose.roll * RAD, "ZXY")).premultiply(swing);
}

export function poseArm(arm: Arm, side: 1 | -1, pose: HandPose): void {
  const shoulder = arm.shoulder.position;
  const reach = wristTarget(pose, side).sub(shoulder);
  const d = THREE.MathUtils.clamp(reach.length(), 0.1, UPPER + FORE - 0.005);
  const along = reach.normalize();
  const pole = new THREE.Vector3(side * 0.5, -1, -0.25).normalize();
  pole.addScaledVector(along, -pole.dot(along)).normalize();
  const bend = Math.acos(THREE.MathUtils.clamp((UPPER * UPPER + d * d - FORE * FORE) / (2 * UPPER * d), -1, 1));
  const upper = along.clone().multiplyScalar(Math.cos(bend)).addScaledVector(pole, Math.sin(bend));
  const fore = along.clone().multiplyScalar(d).addScaledVector(upper, -UPPER).normalize();
  arm.shoulder.quaternion.setFromUnitVectors(DOWN, upper);
  arm.elbow.quaternion.setFromUnitVectors(DOWN, fore.applyQuaternion(arm.shoulder.quaternion.clone().invert()));
  const parents = arm.shoulder.quaternion.clone().multiply(arm.elbow.quaternion);
  arm.hand.quaternion.copy(parents.invert().multiply(handOrientation(pose, side)));
}
