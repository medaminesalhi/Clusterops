import { Injectable } from '@angular/core';

export interface StoredHostSession {
  ip: string;
  user: string;
  lastCheckAt?: string;

  vagrantOk?: boolean | null;
  virtualBoxOk?: boolean | null;

  ramTotalGb?: number | null;
  ramFreeGb?: number | null;

  cpuCores?: number | null;
  diskFreeGb?: number | null;

  status?: 'idle' | 'running' | 'ok' | 'warning' | 'error';
}

@Injectable({
  providedIn: 'root'
})
export class HostSessionService {
  private readonly storageKey = 'pfa_host_session';

  save(data: StoredHostSession): void {
    sessionStorage.setItem(this.storageKey, JSON.stringify(data));
  }

  load(): StoredHostSession | null {
    const raw = sessionStorage.getItem(this.storageKey);
    if (!raw) return null;

    try {
      return JSON.parse(raw) as StoredHostSession;
    } catch {
      return null;
    }
  }

  clear(): void {
    sessionStorage.removeItem(this.storageKey);
  }
}