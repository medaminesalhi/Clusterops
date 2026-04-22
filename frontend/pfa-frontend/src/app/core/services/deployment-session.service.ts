import { Injectable } from '@angular/core';
import { SparkMode, KafkaMode } from './services-session.service';

export interface StoredDeploymentSession {
  deploymentId: string | null;
  status: 'idle' | 'running' | 'success' | 'error';
  startedAt?: string | null;
  endedAt?: string | null;
  finalMessage?: string;
  finalError?: string;
  sparkMode?: SparkMode | null;
  kafkaMode?: KafkaMode | null;
}

@Injectable({
  providedIn: 'root'
})
export class DeploymentSessionService {
  private readonly storageKey = 'pfa_deployment_session';

  save(session: StoredDeploymentSession): void {
    sessionStorage.setItem(this.storageKey, JSON.stringify(session));
  }

  load(): StoredDeploymentSession | null {
    const raw = sessionStorage.getItem(this.storageKey);
    if (!raw) return null;

    try {
      return JSON.parse(raw) as StoredDeploymentSession;
    } catch {
      return null;
    }
  }

  clear(): void {
    sessionStorage.removeItem(this.storageKey);
  }
}