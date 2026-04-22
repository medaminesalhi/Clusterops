import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface DeploymentFilesResponse {
  success: boolean;
  data: {
    deploymentId: string;
    files: {
      deploymentLog: {
        exists: boolean;
        downloadUrl: string;
      };
      traceLog: {
        exists: boolean;
        downloadUrl: string;
      };
    };
  };
}

@Injectable({
  providedIn: 'root'
})
export class DeploymentFilesService {
  private http = inject(HttpClient);
  private apiBase = 'http://127.0.0.1:5000/api/deployment-files';

  getFiles(deploymentId: string): Observable<DeploymentFilesResponse> {
    return this.http.get<DeploymentFilesResponse>(`${this.apiBase}/${deploymentId}`);
  }

  getDeploymentLogUrl(deploymentId: string): string {
    return `${this.apiBase}/${deploymentId}/deployment-log`;
  }

  getTraceLogUrl(deploymentId: string): string {
    return `${this.apiBase}/${deploymentId}/trace-log`;
  }
  downloadDeploymentLog(deploymentId: string) {
  return this.http.get(`${this.apiBase}/${deploymentId}/deployment-log`, {
    responseType: 'blob'
  });
  }

  downloadTraceLog(deploymentId: string) {
    return this.http.get(`${this.apiBase}/${deploymentId}/trace-log`, {
      responseType: 'blob'
    });
  }
}