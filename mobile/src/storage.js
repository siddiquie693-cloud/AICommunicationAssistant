import * as SecureStore from 'expo-secure-store';

import { generateNiraDeviceId } from './native/niraNative';

const ACCESS_TOKEN_KEY = 'access_token';
const REFRESH_TOKEN_KEY = 'refresh_token';

const SECURE_STORE_OPTIONS = {
  keychainAccessible:
    SecureStore.AFTER_FIRST_UNLOCK,
};

export async function saveTokens(
  accessToken,
  refreshToken
) {
  if (!accessToken || !refreshToken) {
    throw new Error(
      'Access and refresh tokens are required.'
    );
  }

  try {
    await SecureStore.setItemAsync(
      ACCESS_TOKEN_KEY,
      accessToken,
      SECURE_STORE_OPTIONS
    );

    await SecureStore.setItemAsync(
      REFRESH_TOKEN_KEY,
      refreshToken,
      SECURE_STORE_OPTIONS
    );
  } catch (error) {
    await Promise.allSettled([
      SecureStore.deleteItemAsync(ACCESS_TOKEN_KEY),
      SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY),
    ]);

    throw error;
  }
}

export async function getAccessToken() {
  return SecureStore.getItemAsync(
    ACCESS_TOKEN_KEY
  );
}

export async function getRefreshToken() {
  return SecureStore.getItemAsync(
    REFRESH_TOKEN_KEY
  );
}

export async function hasAccessToken() {
  const token = await getAccessToken();

  return Boolean(token);
}

export async function clearTokens() {
  await Promise.all([
    SecureStore.deleteItemAsync(
      ACCESS_TOKEN_KEY
    ),
    SecureStore.deleteItemAsync(
      REFRESH_TOKEN_KEY
    ),
  ]);
}

const DEVICE_ID_KEY = 'nira_device_id';

export async function getOrCreateDeviceId() {
  let deviceId = await SecureStore.getItemAsync(
    DEVICE_ID_KEY,
    SECURE_STORE_OPTIONS
  );

  if (deviceId) {
    return deviceId;
  }

  deviceId = await generateNiraDeviceId();

  if (typeof deviceId !== 'string' || !deviceId.trim()) {
    throw new Error('Unable to generate a valid NIRA device ID.');
  }

  await SecureStore.setItemAsync(
    DEVICE_ID_KEY,
    deviceId,
    SECURE_STORE_OPTIONS
  );

  return deviceId;
}