import { api, type PublicConfig } from './api';

export const config = $state<{ value: PublicConfig | null; error: boolean }>({ value: null, error: false });

export async function loadConfig(): Promise<void> {
  try {
    config.value = await api<PublicConfig>('config');
  } catch {
    config.error = true;
  }
}
