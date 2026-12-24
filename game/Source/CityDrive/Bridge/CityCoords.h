// The only place where the project changes coordinate systems. No engine types, so it can be tested without Unreal.
//
// Three systems meet here:
//   sim     metres, x east, y north, z up, right-handed; headings in radians, anticlockwise from east
//   glTF    metres, y up, right-handed. Blender writes its point (x, y, z) as (x, z, -y), so with the
//           scene builder's axes (the sim's) a glTF point is (east, up, south)
//   Unreal  centimetres, X forward, Y right, Z up, left-handed; yaw in degrees, from +X towards +Y
//
// Sim to Unreal. Keep X = east and Z = up. A right-handed system becomes left-handed by flipping exactly
// one axis, and Unreal's Y must lie to the right of X: facing east, right is south. So
//     X = 100 x,   Y = -100 y,   Z = 100 z.
// Heading h points along (cos h, sin h), which maps to (cos h, -sin h). Unreal yaw a points along
// (cos a, sin a), so a = -h: turning left (anticlockwise) lowers the yaw.
//
// glTF to Unreal. Put sim = (gx, -gz, gy) into the rule above:
//     X = 100 gx,   Y = 100 gz,   Z = 100 gy.
// So a car whose front is +X in Blender still points along +X, and its left side (+Y in Blender) is on -Y.
// Unreal's importer should produce the same vertices; import_city.py measures every mesh to make sure.
//
// Rotations. The axis map P is a reflection (determinant -1). For a turn by t about the unit axis a,
//     P R(a, t) P^-1 = R(P a, -t),
// because a reflection turns clockwise into anticlockwise. A quaternion is (a sin(t/2), cos(t/2)) and both
// systems use the same quaternion algebra, so the vector part becomes -P(v) and w stays:
//     glTF (x, y, z, w)  ->  Unreal (-x, -z, -y, w).
#pragma once

namespace citybridge {

struct Vec3 { double x = 0, y = 0, z = 0; };
struct Quat4 { double x = 0, y = 0, z = 0, w = 1; };

constexpr double kCmPerMetre = 100.0;
constexpr double kDegPerRad = 57.295779513082320877;

constexpr Vec3 simToUnreal(double x, double y, double z = 0) { return {x * kCmPerMetre, -y * kCmPerMetre, z * kCmPerMetre}; }
constexpr double yawToUnreal(double headingRad) { return -headingRad * kDegPerRad; }
constexpr Vec3 gltfToUnreal(double x, double y, double z) { return {x * kCmPerMetre, z * kCmPerMetre, y * kCmPerMetre}; }
constexpr Quat4 gltfToUnreal(const Quat4& q) { return {-q.x, -q.z, -q.y, q.w}; }

// Turns about a car's own axes, as Unreal quaternion angles in degrees (same algebra as above).
// Rolling forwards takes the front of a wheel down: X towards -Z, a positive turn about +Y.
constexpr double wheelRollDeg(double metres, double radiusMetres) { return metres / radiusMetres * kDegPerRad; }
// Seen by the driver, turning right is clockwise: Z towards Y, a negative turn about the column axis, which points forward.
constexpr double steeringWheelDeg(double rightRad) { return -rightRad * kDegPerRad; }
// Steering the front wheels right is a positive yaw.
constexpr double roadWheelYawDeg(double rightRad) { return rightRad * kDegPerRad; }

}  // namespace citybridge
