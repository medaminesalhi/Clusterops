import { Injectable } from '@angular/core';

export interface StoredSshSession {
  ip: string;
  user: string;
  password: string;
  lastTestAt?: string;
  lastStatus?: 'idle' | 'running' | 'ok' | 'error';
}

@Injectable({
  providedIn: 'root'
})
export class SshSessionService {
  private readonly storageKey = 'pfa_ssh_session';

  save(session: StoredSshSession): void {
    sessionStorage.setItem(this.storageKey, JSON.stringify(session));
  }

  load(): StoredSshSession | null {
    const raw = sessionStorage.getItem(this.storageKey);
    if (!raw) return null;

    try {
      return JSON.parse(raw) as StoredSshSession;
    } catch {
      return null;
    }
  }

  clear(): void {
    sessionStorage.removeItem(this.storageKey);
  }
}