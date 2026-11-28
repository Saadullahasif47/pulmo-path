import * as Location from 'expo-location';

import { type Point, roundPoint } from './plan';

/**
 * The device's position, rounded to about 100 m, or null when the person does not share it.
 * Asked only when they tap "Use my location"; never in the background (Section 13).
 */
export async function roundedDeviceLocation(): Promise<Point | null> {
  try {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== Location.PermissionStatus.GRANTED) return null;
    const position = await Location.getCurrentPositionAsync({
      accuracy: Location.Accuracy.Balanced,
    });
    return roundPoint(position.coords);
  } catch {
    return null;
  }
}
