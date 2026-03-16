export function getApiBase(): string {
  const envBase = (import.meta as any).env?.VITE_API_BASE as string | undefined;
  if (envBase && envBase.trim()) {
    return envBase.replace(/\/$/, '');
  }

  // In local dev, prefer Vite proxy (/api, /ws, /prism) to avoid cross-origin and
  // direct-port connection issues between frontend and backend.
  if ((import.meta as any).env?.DEV) {
    return '';
  }

  const { protocol, hostname, port, host } = window.location;
  if (port && port !== '8000') {
    return `${protocol}//${hostname}:8000`;
  }
  return `${protocol}//${host}`;
}

export function getWsBase(): string {
  const apiBase = getApiBase();
  if (!apiBase) {
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${wsProtocol}//${window.location.host}`;
  }
  const url = new URL(apiBase);
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${wsProtocol}//${url.host}`;
}
