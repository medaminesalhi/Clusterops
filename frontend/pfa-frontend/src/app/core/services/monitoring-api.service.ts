import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { MonitoringPageData } from '../models/monitoring.models';

export interface ClusterActionResponse {
  success: boolean;
  message: string;
  data?: {
    clusterName?: string;
    masterVm?: string;
    actions?: Array<{
      step: string;
      code: number;
      stdout: string;
      stderr: string;
    }>;
  };
}

@Injectable({
  providedIn: 'root'
})
export class MonitoringApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = 'http://127.0.0.1:5000/api/healthcare';

  getMonitoringPageData(clusterId?: string): Observable<MonitoringPageData> {
  const url = clusterId
    ? `${this.apiBase}/${clusterId}/page-data`
    : `${this.apiBase}/page-data`;

  return this.http.get<MonitoringPageData>(url);
  }

  startCluster(clusterId?: string): Observable<ClusterActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/cluster/start`
      : `${this.apiBase}/cluster/start`;

    return this.http.post<ClusterActionResponse>(url, {});
  }

  stopCluster(clusterId?: string): Observable<ClusterActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/cluster/stop`
      : `${this.apiBase}/cluster/stop`;

    return this.http.post<ClusterActionResponse>(url, {});
  }

  restartCluster(clusterId?: string): Observable<ClusterActionResponse> {
    const url = clusterId
      ? `${this.apiBase}/${clusterId}/cluster/restart`
      : `${this.apiBase}/cluster/restart`;

    return this.http.post<ClusterActionResponse>(url, {});
  }
}