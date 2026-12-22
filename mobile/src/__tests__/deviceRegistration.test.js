
jest.mock('../api', () => ({
  apiRequest: jest.fn(),
}));

jest.mock('../storage', () => ({
  getOrCreateDeviceId: jest.fn(),
}));

jest.mock('../native/niraNative', () => ({
  generateNiraDeviceKeyPair: jest.fn(),
  getNiraDevicePublicKey: jest.fn(),
  signNiraDeviceChallenge: jest.fn(),
  hasNiraDeviceKeyPair: jest.fn(),
}));

import { apiRequest } from '../api';
import { getOrCreateDeviceId } from '../storage';

import {
  generateNiraDeviceKeyPair,
  getNiraDevicePublicKey,
  signNiraDeviceChallenge,
  hasNiraDeviceKeyPair,
} from '../native/niraNative';

import { registerNiraDevice } from '../deviceRegistration';

describe('NIRA device registration', () => {
  beforeEach(() => {
    jest.clearAllMocks();

    getOrCreateDeviceId.mockResolvedValue('device-uuid-123');
    hasNiraDeviceKeyPair.mockResolvedValue(true);
    generateNiraDeviceKeyPair.mockResolvedValue(true);
    getNiraDevicePublicKey.mockResolvedValue('base64-public-key');
    signNiraDeviceChallenge.mockResolvedValue('base64-signature');

    apiRequest
      .mockResolvedValueOnce({
        challenge_id: 'challenge-id-123',
        challenge: 'server-challenge-123',
      })
      .mockResolvedValueOnce({
        verified: true,
      });
  });

  test('registers a device successfully', async () => {
    await expect(registerNiraDevice()).resolves.toEqual({
      verified: true,
    });

    expect(getOrCreateDeviceId).toHaveBeenCalledTimes(1);
    expect(hasNiraDeviceKeyPair).toHaveBeenCalledTimes(1);

    expect(apiRequest).toHaveBeenNthCalledWith(
      1,
      '/api/auth/device/challenge/',
      {
        method: 'POST',
        body: {
          device_id: 'device-uuid-123',
        },
      }
    );

    expect(signNiraDeviceChallenge).toHaveBeenCalledWith(
      'server-challenge-123'
    );

    expect(apiRequest).toHaveBeenNthCalledWith(
      2,
      '/api/auth/device/register/',
      {
        method: 'POST',
        body: {
          device_id: 'device-uuid-123',
          challenge_id: 'challenge-id-123',
          public_key: 'base64-public-key',
          signature: 'base64-signature',
        },
      }
    );
  });

  test('generates a key pair when one does not exist', async () => {
    hasNiraDeviceKeyPair.mockResolvedValue(false);

    await registerNiraDevice();

    expect(generateNiraDeviceKeyPair).toHaveBeenCalledTimes(1);
  });

  test('does not generate another key pair when one already exists', async () => {
    hasNiraDeviceKeyPair.mockResolvedValue(true);

    await registerNiraDevice();

    expect(generateNiraDeviceKeyPair).not.toHaveBeenCalled();
  });

  test('rejects when device ID is unavailable', async () => {
    getOrCreateDeviceId.mockResolvedValue(null);

    await expect(registerNiraDevice()).rejects.toThrow(
      'Unable to retrieve NIRA device ID.'
    );

    expect(apiRequest).not.toHaveBeenCalled();
  });

  test('rejects when public key is unavailable', async () => {
    getNiraDevicePublicKey.mockResolvedValue(null);

    await expect(registerNiraDevice()).rejects.toThrow(
      'Unable to retrieve device public key.'
    );

    expect(apiRequest).not.toHaveBeenCalled();
  });

  test('rejects an invalid challenge response', async () => {
    apiRequest.mockReset();
    apiRequest.mockResolvedValueOnce({
      challenge_id: null,
      challenge: null,
    });

    await expect(registerNiraDevice()).rejects.toThrow(
      'Invalid device registration challenge.'
    );

    expect(signNiraDeviceChallenge).not.toHaveBeenCalled();
  });

  test('rejects when challenge signing fails', async () => {
    signNiraDeviceChallenge.mockResolvedValue(null);

    await expect(registerNiraDevice()).rejects.toThrow(
      'Unable to sign device registration challenge.'
    );

    expect(apiRequest).toHaveBeenCalledTimes(1);
  });

  test('rejects when backend does not verify the device', async () => {
    apiRequest.mockReset();
    apiRequest
      .mockResolvedValueOnce({
        challenge_id: 'challenge-id-123',
        challenge: 'server-challenge-123',
      })
      .mockResolvedValueOnce({
        verified: false,
      });

    await expect(registerNiraDevice()).rejects.toThrow(
      'Backend did not verify this device.'
    );
  });

  test('propagates backend registration errors', async () => {
    const registrationError = new Error('Device registration rejected');
    registrationError.status = 403;

    apiRequest.mockReset();
    apiRequest.mockRejectedValueOnce(registrationError);

    await expect(registerNiraDevice()).rejects.toThrow(
      'Device registration rejected'
    );
  });

  test('propagates network errors', async () => {
    const networkError = new Error('No internet connection.');
    networkError.code = 'NETWORK_ERROR';

    apiRequest.mockReset();
    apiRequest.mockRejectedValueOnce(networkError);

    await expect(registerNiraDevice()).rejects.toMatchObject({
      code: 'NETWORK_ERROR',
    });
  });
});