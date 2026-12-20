import {
  NativeModules,
  Platform,
  PermissionsAndroid,
} from 'react-native';

const { NiraNative } = NativeModules;

export async function getNiraNativeInfo() {
  if (Platform.OS !== 'android') {
    throw new Error('NIRA native bridge is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.getNativeInfo !== 'function') {
    throw new Error('NIRA native bridge is not available. Rebuild the Android app.');
  }

  return NiraNative.getNativeInfo();
}

export async function getNiraSupportedActions() {
  if (Platform.OS !== 'android') {
    throw new Error('NIRA native bridge is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.getSupportedActions !== 'function') {
    throw new Error('NIRA action registry is not available. Rebuild the Android app.');
  }

  return NiraNative.getSupportedActions();
}

export async function openNiraApp(packageName, actionId) {
  if (Platform.OS !== 'android') {
    throw new Error('Application launching is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.openApp !== 'function') {
    throw new Error('NIRA application launcher is unavailable. Rebuild the Android app.');
  }

  return NiraNative.openApp(packageName, actionId);
}

export async function openNiraCamera(
  actionId,
  confirmed = false
) {
  if (Platform.OS !== 'android') {
    throw new Error('Camera launching is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.openCamera !== 'function') {
    throw new Error('NIRA camera launcher is unavailable. Rebuild the Android app.');
  }

  return NiraNative.openCamera(actionId, confirmed);
}

export async function openNiraUrl(url, actionId) {
  if (Platform.OS !== 'android') {
    throw new Error('URL handling is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.openUrl !== 'function') {
    throw new Error('NIRA URL handler is unavailable. Rebuild the Android app.');
  }

  return NiraNative.openUrl(url, actionId);
}

export async function searchNiraWeb(query, actionId) {
  if (Platform.OS !== 'android') {
    throw new Error('Web search is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.webSearch !== 'function') {
    throw new Error('NIRA web search is unavailable. Rebuild the Android app.');
  }

  return NiraNative.webSearch(query, actionId);
}
export async function getNiraCurrentLocation(actionId) {
  if (Platform.OS !== 'android') {
    throw new Error('Location retrieval is available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.getCurrentLocation !== 'function') {
    throw new Error('NIRA location service is unavailable. Rebuild the Android app.');
  }

  const permission = await PermissionsAndroid.requestMultiple([
    PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION,
    PermissionsAndroid.PERMISSIONS.ACCESS_COARSE_LOCATION,
  ]);

  const granted =
    permission[PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION] ===
      PermissionsAndroid.RESULTS.GRANTED ||
    permission[PermissionsAndroid.PERMISSIONS.ACCESS_COARSE_LOCATION] ===
      PermissionsAndroid.RESULTS.GRANTED;

  if (!granted) {
    return {
      actionId,
      actionType: 'GET_CURRENT_LOCATION',
      status: 'REQUIRES_PERMISSION',
      message: 'Location permission was not granted.',
      data: {},
    };
  }

  return NiraNative.getCurrentLocation(actionId);
}

export async function startNiraNavigation(
  latitude,
  longitude,
  actionId,
  confirmed = false
) {
  if (Platform.OS !== 'android') {
    throw new Error('Navigation is available only on Android.');
  }

  if (
    !NiraNative ||
    typeof NiraNative.startNavigation !== 'function'
  ) {
    throw new Error(
      'NIRA navigation is unavailable. Rebuild the Android app.'
    );
  }

  return NiraNative.startNavigation(
    latitude,
    longitude,
    actionId,
    confirmed
  );
}

export async function setNiraAlarm(
  hour,
  minute,
  label = '',
  actionId,
  confirmed = false
) {
  if (Platform.OS !== 'android') {
    throw new Error('Alarm actions are available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.setAlarm !== 'function') {
    throw new Error('NIRA alarm service is unavailable. Rebuild the Android app.');
  }

  return NiraNative.setAlarm(
    hour,
    minute,
    label,
    actionId,
    confirmed
  );
}

export async function setNiraTimer(
  durationSeconds,
  label = '',
  actionId,
  confirmed = false
) {
  if (Platform.OS !== 'android') {
    throw new Error('Timer actions are available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.setTimer !== 'function') {
    throw new Error('NIRA timer service is unavailable. Rebuild the Android app.');
  }

  return NiraNative.setTimer(
    durationSeconds,
    label,
    actionId,
    confirmed
  );
}

export async function createNiraReminder(
  title,
  description,
  startTimeMillis,
  endTimeMillis,
  actionId,
  confirmed = false
) {
  if (Platform.OS !== 'android') {
    throw new Error('Reminder actions are available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.createReminder !== 'function') {
    throw new Error('NIRA reminder service is unavailable. Rebuild the Android app.');
  }

  return NiraNative.createReminder(
    title,
    description,
    startTimeMillis,
    endTimeMillis,
    actionId,
    confirmed
  );
}

export async function controlNiraMedia(command, actionId) {
  if (Platform.OS !== 'android') {
    throw new Error('Media controls are available only on Android.');
  }

  if (!NiraNative || typeof NiraNative.controlMedia !== 'function') {
    throw new Error('NIRA media controls are unavailable. Rebuild the Android app.');
  }

  return NiraNative.controlMedia(command, actionId);
}