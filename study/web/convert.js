// The two conversions that decide left/right and up/down. Pure functions, no page access, tested in node.
// Dial: dx to the right, dy DOWN the screen, both from the dial centre. "Ahead" is straight up the screen.
// Positive = to the RIGHT of ahead, range (-180, 180].
export function screenToSignedDegrees(dx, dy) {
  const a = (Math.atan2(dx, -dy) * 180) / Math.PI;
  return a === -180 ? 180 : a;
}
// Map canvas: px to the right, py DOWN the screen (browser). The log wants x right, y UP: flip once, here.
export function canvasToMap(px, py, size) {
  return [px / size, 1 - py / size];
}

