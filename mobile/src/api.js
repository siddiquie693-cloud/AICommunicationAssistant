import { API_BASE_URL } from './config';
import { notifySessionExpired } from './session';

import {
  getAccessToken,
  getRefreshToken,
  saveTokens,
  clearTokens,
} from './storage';

let refreshPromise = null;

const LOGIN_ENDPOINT =
  '/api/auth/login/';

const REFRESH_ENDPOINT =
  '/api/auth/refresh/';

function isAuthenticationEndpoint(
  endpoint
) {
  return (
    endpoint === LOGIN_ENDPOINT ||
    endpoint === REFRESH_ENDPOINT
  );
}

function createNetworkError() {
  const error = new Error(
    'No internet connection. Please check your network and try again.'
  );

  error.code = 'NETWORK_ERROR';

  return error;
}

function isNetworkError(error) {
  if (!error) {
    return false;
  }

  if (
    error.code === 'NETWORK_ERROR' ||
    error.name === 'TypeError'
  ) {
    return true;
  }

  const message =
    error.message?.toLowerCase() || '';

  return (
    message.includes('no internet connection') ||
    message.includes('network request failed') ||
    message.includes('network error') ||
    message.includes('failed to fetch') ||
    message.includes('fetch failed')
  );
}

async function parseResponse(response) {
  const responseText =
    await response.text();

  let data = null;

  if (responseText) {
    try {
      data = JSON.parse(responseText);
    } catch (error) {
      data = responseText;
    }
  }

  return data;
}

async function performRequest(
  endpoint,
  {
    method = 'GET',
    body = null,
    token = null,
  } = {}
) {
  const headers = {
    'Content-Type': 'application/json',
  };

  if (token) {
    headers.Authorization =
      `Bearer ${token}`;
  }

  try {
    return await fetch(
      `${API_BASE_URL}${endpoint}`,
      {
        method,
        headers,
        body: body
          ? JSON.stringify(body)
          : undefined,
      }
    );
  } catch (error) {
    if (isNetworkError(error)) {
      throw createNetworkError();
    }

    throw error;
  }
}

async function refreshAccessTokenOnce() {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    try {
      const refreshToken =
        await getRefreshToken();

      if (!refreshToken) {
        throw new Error(
          'Refresh token not found.'
        );
      }

      const response =
        await performRequest(
          REFRESH_ENDPOINT,
          {
            method: 'POST',
            body: {
              refresh: refreshToken,
            },
          }
        );

      const data =
        await parseResponse(response);

      if (!response.ok) {
        const error = new Error(
          data?.detail ||
          'Unable to refresh access token.'
        );

        error.status = response.status;
        throw error;
      }

      if (!data?.access) {
        throw new Error(
          'Unable to refresh access token.'
        );
      }

      const newRefreshToken =
        data?.refresh ||
        refreshToken;

      await saveTokens(
        data.access,
        newRefreshToken
      );

      return data.access;
    } catch (error) {
      const temporaryFailure =
        isNetworkError(error) ||
        error.status >= 500 ||
        error.status === 429;

      if (!temporaryFailure) {
        await clearTokens();
      }

      throw error;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function refreshAccessToken() {
  try {
    return await refreshAccessTokenOnce();
  } catch (error) {
    const temporaryFailure =
      isNetworkError(error) ||
      error.status >= 500 ||
      error.status === 429;

    if (temporaryFailure) {
      throw error;
    }

    await clearTokens();

    notifySessionExpired();

    throw new Error(
      'Your session has expired. Please log in again.'
    );
  }
}

async function handleExpiredSession() {
  await clearTokens();

  notifySessionExpired();

  throw new Error(
    'Your session has expired. Please log in again.'
  );
}

export async function apiRequest(
  endpoint,
  {
    method = 'GET',
    body = null,
    token = null,
    skipRefresh = false,
  } = {}
) {
  let accessToken = token;

  if (
    !isAuthenticationEndpoint(endpoint) &&
    !accessToken
  ) {
    accessToken =
      await getAccessToken();
  }

  let response;

  try {
    response = await performRequest(
      endpoint,
      {
        method,
        body,
        token:
          isAuthenticationEndpoint(
            endpoint
          )
            ? null
            : accessToken,
      }
    );
  } catch (error) {
    if (isNetworkError(error)) {
      throw createNetworkError();
    }

    throw error;
  }

  const shouldRefresh =
    response.status === 401 &&
    !skipRefresh &&
    !isAuthenticationEndpoint(endpoint);

  if (shouldRefresh) {
    try {
      const newAccessToken =
        await refreshAccessTokenOnce();

      response =
        await performRequest(
          endpoint,
          {
            method,
            body,
            token: newAccessToken,
          }
        );
    } catch (error) {
      const temporaryFailure =
        isNetworkError(error) ||
        error.status >= 500 ||
        error.status === 429;

      if (temporaryFailure) {
        throw error;
      }

      await clearTokens();

      notifySessionExpired();

      throw new Error(
        'Your session has expired. Please log in again.'
      );
    }

    if (response.status === 401) {
      return handleExpiredSession();
    }
  }

  const data =
    await parseResponse(response);

  if (!response.ok) {
    const error = new Error(
      data?.error?.message ||
      data?.detail ||
      'API request failed.'
    );

    error.status = response.status;
    error.data = data;

    throw error;
  }

  return data;
}

export async function planNiraRoute(origin, destination) {
  return apiRequest('/api/navigation/plan/', {
    method: 'POST',
    body: {
      origin,
      destination,
    },
  });
}