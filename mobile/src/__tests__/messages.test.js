
jest.mock('../api', () => ({
  apiRequest: jest.fn(),
  refreshAccessToken: jest.fn(),
}));

jest.mock('../storage', () => ({
  getAccessToken: jest.fn(),
}));

import { 
    apiRequest,
    refreshAccessToken,
} from '../api';

import { getAccessToken } from '../storage';

import {
  getMessages,
  createMessage,
  updateMessage,
  deleteMessage,
  streamAIMessage,
} from '../messages';

describe('Message API functions', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    apiRequest.mockResolvedValue({ success: true });
  });

  test('fetches messages for a conversation', async () => {
    await getMessages('token-123', 10);

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/conversations/10/messages/',
      {
        method: 'GET',
        token: 'token-123',
      }
    );
  });

  test('supports message pagination and ordering', async () => {
    await getMessages('token-123', 10, {
      ordering: '-created_at',
      page: 2,
      pageSize: 10,
    });

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/conversations/10/messages/?ordering=-created_at&page=2&page_size=10',
      {
        method: 'GET',
        token: 'token-123',
      }
    );
  });

  test('creates a user message', async () => {
    await createMessage(
      'token-123',
      10,
      'Hello NIRA'
    );

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/conversations/10/messages/',
      {
        method: 'POST',
        body: {
          content: 'Hello NIRA',
          sender_type: 'user',
        },
        token: 'token-123',
      }
    );
  });

  test('updates an existing message', async () => {
    await updateMessage(
      'token-123',
      10,
      25,
      'Updated message'
    );

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/conversations/10/messages/25/',
      {
        method: 'PATCH',
        body: {
          content: 'Updated message',
        },
        token: 'token-123',
      }
    );
  });

  test('deletes an existing message', async () => {
    await deleteMessage('token-123', 10, 25);

    expect(apiRequest).toHaveBeenCalledWith(
      '/api/conversations/10/messages/25/',
      {
        method: 'DELETE',
        token: 'token-123',
      }
    );
  });
});

describe('AI message streaming', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    global.fetch = jest.fn();
  });

  afterEach(() => {
    jest.restoreAllMocks();
  });

  const createStreamResponse = (chunks) => ({
    ok: true,
    status: 200,
    body: {
      getReader: () => {
        let index = 0;

        return {
          read: jest.fn(async () => {
            if (index >= chunks.length) {
              return { done: true };
            }

            return {
              done: false,
              value: new TextEncoder().encode(
                chunks[index++]
              ),
            };
          }),
        };
      },
    },
  });

  test('streams an AI response successfully', async () => {
    global.fetch.mockResolvedValue(
      createStreamResponse(['Hello ', 'from NIRA'])
    );

    const onChunk = jest.fn();

    const result = await streamAIMessage(
      'token-123',
      10,
      'Hello',
      'English',
      onChunk
    );

    expect(result).toBe('Hello from NIRA');
    expect(onChunk).toHaveBeenCalledTimes(2);
    expect(global.fetch).toHaveBeenCalledTimes(1);
  });

  test('refreshes token and retries after 401', async () => {
    refreshAccessToken.mockResolvedValue('new-token');

    global.fetch
      .mockResolvedValueOnce({
        status: 401,
        ok: false,
      })
      .mockResolvedValueOnce(
        createStreamResponse(['Response after refresh'])
      );

    const result = await streamAIMessage(
      'old-token',
      10,
      'Hello',
      'English'
    );

    expect(refreshAccessToken).toHaveBeenCalledTimes(1);
    expect(global.fetch).toHaveBeenCalledTimes(2);
    expect(result).toBe('Response after refresh');

    expect(global.fetch.mock.calls[1][1].headers.Authorization)
      .toBe('Bearer new-token');
  });

  test('throws an error when streaming response is unsuccessful', async () => {
    global.fetch.mockResolvedValue({
      ok: false,
      status: 500,
      json: jest.fn().mockResolvedValue({
        detail: 'Server error',
      }),
    });

    await expect(
      streamAIMessage(
        'token-123',
        10,
        'Hello',
        'English'
      )
    ).rejects.toThrow('Server error');
  });

  test('normalizes streaming network failures', async () => {
    global.fetch.mockRejectedValue(
        new TypeError('Network request failed')
    );

    await expect(

        streamAIMessage(
            'token-123',
            10,
            'Hello',
            'English'
        )
    ).rejects.toMatchObject({
      code: 'NETWORK_ERROR',
      message:
        'No internet connection. Please check your network and try again.',
      });
    });
});
