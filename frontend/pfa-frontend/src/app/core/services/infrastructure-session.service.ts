import { Injectable } from '@angular/core';

export type NetworkMode = 'nat-private';
export type OsProfile = 'ubuntu' | 'lubuntu' | 'jammy';

export interface VmDraft {
  id: number;
  name: string;
  cpu: number;
  ram: number;
  disk: number;
  privateIp: string;
}

export interface InfrastructureDraft {
  clusterName: string;
  networkMode: NetworkMode;
  osProfile: OsProfile;
  box: string;
  privateNetworkPrefix: string;
  vms: VmDraft[];
}

@Injectable({
  providedIn: 'root'
})
export class InfrastructureSessionService {
  private readonly storageKey = 'pfa_infrastructure_draft';

  save(draft: InfrastructureDraft): void {
    sessionStorage.setItem(this.storageKey, JSON.stringify(draft));
  }

  load(): InfrastructureDraft | null {
    const raw = sessionStorage.getItem(this.storageKey);
    if (!raw) return null;

    try {
      return JSON.parse(raw) as InfrastructureDraft;
    } catch {
      return null;
    }
  }

  clear(): void {
    sessionStorage.removeItem(this.storageKey);
  }
}