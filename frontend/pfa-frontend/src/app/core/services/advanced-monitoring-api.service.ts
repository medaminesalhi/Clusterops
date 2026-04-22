import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  AdvancedMonitoringActionResponse,
  AdvancedMonitoringPageData
} from '../models/advanced-monitoring.models';

@Injectable({
  providedIn: 'root'
})
export class AdvancedMonitoringApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = 'http://127.0.0.1:5000/api/advanced-monitoring';

  getPageData(clusterId?: string): Observable<AdvancedMonitoringPageData> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/page-data`
      : `${this.apiBase}/page-data`;

    return this.http.get<AdvancedMonitoringPageData>(url);
  }

  deployMonitoring(payload: unknown, clusterId?: string): Observable<AdvancedMonitoringActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/deploy`
      : `${this.apiBase}/deploy`;

    return this.http.post<AdvancedMonitoringActionResponse>(url, payload);
  }

  startMonitoringVm(clusterId?: string): Observable<AdvancedMonitoringActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/start-vm`
      : `${this.apiBase}/start-vm`;

    return this.http.post<AdvancedMonitoringActionResponse>(url, {});
  }

  stopMonitoringVm(clusterId?: string): Observable<AdvancedMonitoringActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/stop-vm`
      : `${this.apiBase}/stop-vm`;

    return this.http.post<AdvancedMonitoringActionResponse>(url, {});
  }

  redeployMonitoring(clusterId?: string): Observable<AdvancedMonitoringActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/redeploy`
      : `${this.apiBase}/redeploy`;

    return this.http.post<AdvancedMonitoringActionResponse>(url, {});
  }
}