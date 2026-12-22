
jest.mock('expo-secure-store', () => ({
  AFTER_FIRST_UNLOCK: 'AFTER_FIRST_UNLOCK',
  setItemAsync: jest.fn(),
  getItemAsync: jest.fn(),
  deleteItemAsync: jest.fn(),
}));

jest.mock('../native/niraNative', () => ({
  generateNiraDeviceId: jest.fn(),
}));

import * as SecureStore from 'expo-secure-store';

import { generateNiraDeviceId } from '../native/niraNative';

import {
  saveTokens,
  getAccessToken,
  getRefreshToken,
  hasAccessToken,
  clearTokens,
  getOrCreateDeviceId,
} from '../storage';

describe('Secure token storage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    SecureStore.setItemAsync.mockResolvedValue();
    SecureStore.getItemAsync.mockResolvedValue(null);
    SecureStore.deleteItemAsync.mockResolvedValue();
  });

  test('generates and securely saves a device ID when none exists', async () => {
    generateNiraDeviceId.mockResolvedValue('device-uuid-123');

    await expect(getOrCreateDeviceId()).resolves.toBe('device-uuid-123');

    expect(generateNiraDeviceId).toHaveBeenCalledTimes(1);
    expect(SecureStore.setItemAsync).toHaveBeenCalledWith(
      'nira_device_id',
      'device-uuid-123',
      { keychainAccessible: 'AFTER_FIRST_UNLOCK' }
    );
  });

  test('reuses an existing device ID without generating another', async () => {
    SecureStore.getItemAsync.mockResolvedValue('existing-device-id');

    await expect(getOrCreateDeviceId()).resolves.toBe('existing-device-id');

    expect(generateNiraDeviceId).not.toHaveBeenCalled();
    expect(SecureStore.setItemAsync).not.toHaveBeenCalled();
  });

test('rejects an invalid generated device ID', async () => {
  generateNiraDeviceId.mockResolvedValue('');

  await expect(getOrCreateDeviceId())
    .rejects.toThrow('Unable to generate a valid NIRA device ID.');

  expect(SecureStore.setItemAsync).not.toHaveBeenCalled();
});

  test('saves access and refresh tokens securely', async () => {
    await saveTokens('access-123', 'refresh-456');

    expect(SecureStore.setItemAsync).toHaveBeenNthCalledWith(
      1,
      'access_token',
      'access-123',
      { keychainAccessible: 'AFTER_FIRST_UNLOCK' }
    );

    expect(SecureStore.setItemAsync).toHaveBeenNthCalledWith(
      2,
      'refresh_token',
      'refresh-456',
      { keychainAccessible: 'AFTER_FIRST_UNLOCK' }
    );
  });

  test('rejects missing tokens', async () => {
    await expect(saveTokens('', 'refresh-456'))
      .rejects.toThrow('Access and refresh tokens are required.');

    expect(SecureStore.setItemAsync).not.toHaveBeenCalled();
  });

  test('cleans up both tokens if saving fails', async () => {
    const storageError = new Error('SecureStore write failed');

    SecureStore.setItemAsync
      .mockResolvedValueOnce()
      .mockRejectedValueOnce(storageError);

    await expect(saveTokens('access-123', 'refresh-456'))
      .rejects.toThrow('SecureStore write failed');

    expect(SecureStore.deleteItemAsync).toHaveBeenCalledWith(
      'access_token'
    );

    expect(SecureStore.deleteItemAsync).toHaveBeenCalledWith(
      'refresh_token'
    );
  });

  test('retrieves access token', async () => {
    SecureStore.getItemAsync.mockResolvedValue('access-123');

    await expect(getAccessToken()).resolves.toBe('access-123');
  });

  test('retrieves refresh token', async () => {
    SecureStore.getItemAsync.mockResolvedValue('refresh-456');

    await expect(getRefreshToken()).resolves.toBe('refresh-456');
  });

  test('checks whether an access token exists', async () => {
    SecureStore.getItemAsync.mockResolvedValue('access-123');

    await expect(hasAccessToken()).resolves.toBe(true);
  });

  test('returns false when access token is missing', async () => {
    SecureStore.getItemAsync.mockResolvedValue(null);

    await expect(hasAccessToken()).resolves.toBe(false);
  });

  test('clears both tokens', async () => {
    await clearTokens();

    expect(SecureStore.deleteItemAsync).toHaveBeenCalledWith(
      'access_token'
    );

    expect(SecureStore.deleteItemAsync).toHaveBeenCalledWith(
      'refresh_token'
    );
  });
});