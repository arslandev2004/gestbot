/* Soft studio reflections for the humanoid's pearl and graphite materials. One small generated map (no file, no
   download), made once per scene and released with it. */
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

export function applyEnvironment(renderer: THREE.WebGLRenderer, scene: THREE.Scene, intensity = 0.55): () => void {
  const generator = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const target = generator.fromScene(room, 0.04);
  scene.environment = target.texture;
  scene.environmentIntensity = intensity;
  room.dispose();
  generator.dispose();
  return () => { scene.environment = null; target.dispose(); };
}
