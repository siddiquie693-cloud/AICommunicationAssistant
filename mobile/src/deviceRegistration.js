
import { apiRequest } from './api';

import {
  getOrCreateDeviceId,
} from './storage';

import {
  generateNiraDeviceKeyPair,
  getNiraDevicePublicKey,
  signNiraDeviceChallenge,
  hasNiraDeviceKeyPair,
} from './native/niraNative';

// Prevent duplicate registration requests during concurrent calls.
let registrationPromise = null;

async function performDeviceRegistration() {
  // Step 1: Get the persistent device ID.
  const deviceId = await getOrCreateDeviceId();

  if (!deviceId) {
    throw new Error('Unable to retrieve NIRA device ID.');
  }

  // Step 2: Ensure the Android Keystore key pair exists.
  const hasKey = await hasNiraDeviceKeyPair();

  if (!hasKey) {
    await generateNiraDeviceKeyPair();
  }

  // Step 3: Retrieve the public key.
  const publicKey = await getNiraDevicePublicKey();

  if (!publicKey) {
    throw new Error('Unable to retrieve device public key.');
  }

  // Step 4: Request a registration challenge.
  const challengeResponse = await apiRequest(
    '/api/auth/device/challenge/',
    {
      method: 'POST',
      body: {
        device_id: deviceId,
      },
    }
  );

  const {
    challenge_id: challengeId,
    challenge,
  } = challengeResponse || {};

  if (!challengeId || !challenge) {
    throw new Error('Invalid device registration challenge.');
  }

  // Step 5: Sign the challenge using the Android Keystore.
  const signature = await signNiraDeviceChallenge(
    challenge
  );

  if (!signature) {
    throw new Error('Unable to sign device registration challenge.');
  }

  // Step 6: Submit the public key and signature.
  const registrationResponse = await apiRequest(
    '/api/auth/device/register/',
    {
      method: 'POST',
      body: {
        device_id: deviceId,
        challenge_id: challengeId,
        public_key: publicKey,
        signature,
      },
    }
  );

  if (registrationResponse?.verified !== true) {
    throw new Error('Backend did not verify this device.');
  }

  return registrationResponse;
}

export function registerNiraDevice() {
  if (registrationPromise) {
    return registrationPromise;
  }

  registrationPromise = performDeviceRegistration()
    .finally(() => {
      registrationPromise = null;
    });

  return registrationPromise;
}