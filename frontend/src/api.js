export const getToken = () => localStorage.getItem('token');

// One place for every call to the backend.
export async function api(path, { method = 'GET', body } = {}) {
  const headers = {};
  if (body) headers['Content-Type'] = 'application/json';
  if (getToken()) headers.Authorization = `Bearer ${getToken()}`;

  let res;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new Error('Cannot reach the server');
  }
  const data = res.status === 204 ? null : await res.json().catch(() => ({}));
  if (res.status === 401 && getToken()) {
    // The login has expired: clear it and start again.
    localStorage.clear();
    window.location.assign('/login');
  }
  if (!res.ok) throw new Error(data?.error || 'The server is not responding correctly');
  return data;
}
