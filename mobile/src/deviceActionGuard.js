import { Alert } from 'react-native';

export function requireVerifiedDevice(deviceStatus) {
  if (deviceStatus === 'verified') {
    return true;
  }

  Alert.alert(
    'Device verification required',
    deviceStatus === 'rejected'
      ? 'This device was rejected. Protected actions are unavailable.'
      : 'This device is not verified yet. Please wait for verification.'
  );

  return false;
}