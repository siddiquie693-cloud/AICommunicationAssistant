const isDevelopment =
  __DEV__ || process.env.NODE_ENV === 'test';

const configuredApiBaseUrl =
  process.env.EXPO_PUBLIC_API_BASE_URL ||
  (isDevelopment ? 'http://127.0.0.1:8000' : null);

if (!configuredApiBaseUrl) {
  throw new Error(
    'EXPO_PUBLIC_API_BASE_URL is required for production builds.'
  );
}

export const API_BASE_URL =
  configuredApiBaseUrl.replace(/\/+$/, '');

export function validateApiConfiguration() {
  const isHttps =
    API_BASE_URL.startsWith('https://');

  if (!isHttps && !__DEV__) {
    throw new Error(
      'Production API must use HTTPS.'
    );
  }

  return {
    apiBaseUrl: API_BASE_URL,
    secureTransport: isHttps,
  };
}

validateApiConfiguration();