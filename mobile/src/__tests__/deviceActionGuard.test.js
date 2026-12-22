import { Alert } from 'react-native';
import { requireVerifiedDevice } from '../deviceActionGuard';

describe('NIRA device action guard', () => {
  beforeEach(() => {
    jest.clearAllMocks();

    jest.spyOn(Alert, 'alert').mockImplementation(() => {});
  });

  test('allows actions when device is verified', () => {
    const result = requireVerifiedDevice('verified');

    expect(result).toBe(true);
    expect(Alert.alert).not.toHaveBeenCalled();
  });

  test('blocks actions when device is pending', () => {
    const result = requireVerifiedDevice('pending');

    expect(result).toBe(false);

    expect(Alert.alert).toHaveBeenCalledWith(
      'Device verification required',
      'This device is not verified yet. Please wait for verification.'
    );
  });

  test('blocks actions when device is rejected', () => {
    const result = requireVerifiedDevice('rejected');

    expect(result).toBe(false);

    expect(Alert.alert).toHaveBeenCalledWith(
      'Device verification required',
      'This device was rejected. Protected actions are unavailable.'
    );
  });

  test('blocks actions when device status is missing', () => {
    const result = requireVerifiedDevice(undefined);

    expect(result).toBe(false);
    expect(Alert.alert).toHaveBeenCalledTimes(1);
  });

  test('blocks actions when device status is null', () => {
    const result = requireVerifiedDevice(null);

    expect(result).toBe(false);
    expect(Alert.alert).toHaveBeenCalledTimes(1);
  });
});