// Offline-first upload queue in IndexedDB. Each recording is stored locally,
// then uploaded in 1 MB chunks with resume (server tells us the offset).

import { api, ApiError } from './api';

const DB = 'nexse';
const STORE = 'uploads';
const KV = 'kv';
const CHUNK = 1024 * 1024;

export interface QueuedUpload {
  id: string;
  uploadKey: string;
  blob: Blob;
  meta: Record<string, unknown>; // kind, prompt_id, local_written_form, ...
  serverId?: string;
  sha256?: string;
  done?: boolean;
  failed?: string;
}

let dbp: Promise<IDBDatabase> | null = null;
function db(): Promise<IDBDatabase> {
  dbp ??= new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => {
      req.result.createObjectStore(STORE, { keyPath: 'id' });
      req.result.createObjectStore(KV);
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  return dbp;
}

function tx<T>(store: string, mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  return db().then(
    (d) =>
      new Promise<T>((resolve, reject) => {
        const r = fn(d.transaction(store, mode).objectStore(store));
        r.onsuccess = () => resolve(r.result);
        r.onerror = () => reject(r.error);
      }),
  );
}

export const kv = {
  get: <T>(k: string) => tx<T | undefined>(KV, 'readonly', (s) => s.get(k)),
  set: (k: string, v: unknown) => tx(KV, 'readwrite', (s) => s.put(v, k)),
  del: (k: string) => tx(KV, 'readwrite', (s) => s.delete(k)),
};

export const all = () => tx<QueuedUpload[]>(STORE, 'readonly', (s) => s.getAll());
const put = (u: QueuedUpload) => tx(STORE, 'readwrite', (s) => s.put(u));
const del = (id: string) => tx(STORE, 'readwrite', (s) => s.delete(id));

export async function sha256(blob: Blob): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', await blob.arrayBuffer());
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

type Listener = (pending: number) => void;
const listeners = new Set<Listener>();
export function subscribe(fn: Listener): () => void {
  listeners.add(fn);
  void notify();
  return () => listeners.delete(fn);
}
async function notify(): Promise<void> {
  const n = (await all()).filter((u) => !u.done && !u.failed).length;
  listeners.forEach((fn) => fn(n));
}

export async function enqueue(uploadKey: string, blob: Blob, meta: Record<string, unknown>): Promise<string> {
  const id = crypto.randomUUID();
  await put({ id, uploadKey, blob, meta });
  void notify();
  void flush();
  return id;
}

/** Upload one item; returns the server's completion response. */
async function send(u: QueuedUpload): Promise<Record<string, unknown>> {
  const key = u.uploadKey;
  if (!u.sha256) {
    u.sha256 = await sha256(u.blob);
    await put(u);
  }
  if (!u.serverId) {
    const r = await api<{ upload: string }>('uploads', {
      uploadKey: key,
      body: { ...u.meta, size: u.blob.size, sha256: u.sha256 },
    });
    u.serverId = r.upload;
    await put(u);
  }
  let { offset } = await api<{ offset: number }>(`uploads/${u.serverId}`, { uploadKey: key });
  while (offset < u.blob.size) {
    const chunk = u.blob.slice(offset, offset + CHUNK);
    try {
      ({ offset } = await api<{ offset: number }>(`uploads/${u.serverId}?offset=${offset}`, {
        method: 'PUT',
        raw: chunk,
        uploadKey: key,
      }));
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        ({ offset } = await api<{ offset: number }>(`uploads/${u.serverId}`, { uploadKey: key }));
        continue;
      }
      throw e;
    }
  }
  return api<Record<string, unknown>>(`uploads/${u.serverId}/complete`, { uploadKey: key, body: {} });
}

let running: Promise<void> | null = null;
const completions = new Map<string, (r: Record<string, unknown>) => void>();

/** Resolve when a queued item is uploaded (used for suggestion audio). */
export function whenDone(id: string): Promise<Record<string, unknown>> {
  return new Promise((resolve) => completions.set(id, resolve));
}

export function flush(): Promise<void> {
  running ??= (async () => {
    try {
      for (const u of await all()) {
        if (u.done || u.failed) continue;
        if (!navigator.onLine) break;
        try {
          const r = await send(u);
          completions.get(u.id)?.(r);
          completions.delete(u.id);
          await del(u.id);
        } catch (e) {
          if (e instanceof ApiError && e.status === 422) {
            // Checksum mismatch: the server reset; start again from zero.
            continue;
          }
          if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 429) {
            u.failed = e.code;
            await put(u);
            continue;
          }
          break; // network/server trouble: retry later
        } finally {
          void notify();
        }
      }
    } finally {
      running = null;
    }
  })();
  return running;
}

addEventListener('online', () => void flush());
setInterval(() => void flush(), 30_000);
