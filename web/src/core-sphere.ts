// Node field and depth palette of the sphere drawn behind the chat.

export const TAU = Math.PI * 2;

// Volumetric cluster: an outer fibonacci shell, an inner shell, and a
// scattering of deep nodes so the sphere reads as a solid volume.
export function buildCoreNodes() {
  return [
    ...Array.from({ length: 62 }, (_, i) => {
      const t = (i + 0.5) / 62;
      const phi = Math.acos(1 - 2 * t);
      const theta = i * 2.399963;
      return { phi, theta, r: 0.92 + ((i * 7919) % 13) / 80 };
    }),
    ...Array.from({ length: 34 }, (_, i) => {
      const t = (i + 0.5) / 34;
      const phi = Math.acos(1 - 2 * t);
      const theta = i * 2.399963 + 1.1;
      return { phi, theta, r: 0.58 + ((i * 104729) % 11) / 90 };
    }),
    ...Array.from({ length: 18 }, (_, i) => {
      const t = (i + 0.5) / 18;
      const phi = Math.acos(1 - 2 * t);
      const theta = i * 2.399963 + 2.3;
      return { phi, theta, r: 0.22 + ((i * 1301) % 9) / 60 };
    }),
  ];
}

// Depth-graded palette for the sphere: far nodes settle into a deep
// indigo close to the page's navy ground, near nodes brighten into the
// brand periwinkle accent, so the sphere reads as part of the palette
// instead of a flat blue ball dropped on top of it.
export const CORE_DEEP: [number, number, number] = [30, 42, 104];
export const CORE_BRIGHT: [number, number, number] = [172, 194, 255];
export function coreRGB(t: number): string {
  const k = Math.min(Math.max(t, 0), 1);
  const r = Math.round(CORE_DEEP[0] + (CORE_BRIGHT[0] - CORE_DEEP[0]) * k);
  const g = Math.round(CORE_DEEP[1] + (CORE_BRIGHT[1] - CORE_DEEP[1]) * k);
  const b = Math.round(CORE_DEEP[2] + (CORE_BRIGHT[2] - CORE_DEEP[2]) * k);
  return `${r}, ${g}, ${b}`;
}

