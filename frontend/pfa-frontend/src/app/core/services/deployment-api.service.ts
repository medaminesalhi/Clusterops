import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface StartDeploymentResponse {
  success: boolean;
  message: string;
  deploymentId: string;
}

export interface BackendStep {
  key: string;
  label: string;
  status: 'pending' | 'running' | 'done' | 'error';
}

export interface BackendComponent {
  name: string;
  status: string;
}

export interface DeploymentStatusResponse {
  success: boolean;
  data: {
    deploymentId: string;
    status: 'pending' | 'running' | 'success' | 'error';
    currentStep: string;
    progress: number;
    error: string | null;
    startedAt: string | null;
    finishedAt: string | null;
    steps: BackendStep[];
    components: BackendComponent[];
  };
}

export interface DeploymentLogsResponse {
  success: boolean;
  data: Array<{
    timestamp: string;
    level: string;
    message: string;
  }>;
}

@Injectable({
  providedIn: 'root'
})
export class DeploymentApiService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = 'http://127.0.0.1:5000/api/deployment';

  startDeployment(payload: unknown): Observable<StartDeploymentResponse> {
    return this.http.post<StartDeploymentResponse>(
      `${this.apiBase}/start`,
      payload
    );
  }

  getDeploymentStatus(deploymentId: string): Observable<DeploymentStatusResponse> {
    return this.http.get<DeploymentStatusResponse>(
      `${this.apiBase}/${deploymentId}/status`
    );
  }

  getDeploymentLogs(deploymentId: string): Observable<DeploymentLogsResponse> {
    return this.http.get<DeploymentLogsResponse>(
      `${this.apiBase}/${deploymentId}/logs`
    );
  }
}