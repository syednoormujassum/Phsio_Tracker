export async function apiRequest(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const response = await fetch(`/api${path}`, {
    ...options,
    credentials: 'include',
    headers: {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      ...options.headers,
    },
  });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.error?.message ?? 'The request could not be completed.');
    error.status = response.status;
    error.code = payload.error?.code;
    throw error;
  }
  return payload;
}

export function postJson(path, body) {
  return apiRequest(path, { method: 'POST', body: JSON.stringify(body) });
}

export function patchJson(path, body) {
  return apiRequest(path, { method: 'PATCH', body: JSON.stringify(body) });
}
