import { Injectable } from '@angular/core';
import { MonitoringPageData } from '../models/monitoring.models';

@Injectable({
  providedIn: 'root'
})
export class MonitoringSessionService {
  private readonly storageKey = 'pfa_monitoring_session';

  setMonitoringData(data: MonitoringPageData): void {
    sessionStorage.setItem(this.storageKey, JSON.stringify(data));
  }

  getMonitoringData(): MonitoringPageData | null {
    const raw = sessionStorage.getItem(this.storageKey);
    if (!raw) return null;

    try {
      return JSON.parse(raw) as MonitoringPageData;
    } catch {
      return null;
    }
  }

  clearMonitoringData(): void {
    sessionStorage.removeItem(this.storageKey);
  }
}