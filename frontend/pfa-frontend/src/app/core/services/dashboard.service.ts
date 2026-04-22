import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface DashboardProfile {
  firstName: string;
  lastName: string;
  email: string;
  role: string;
  status: string;
  createdAt: string;
  lastLogin: string;
  clustersCount: number;
}

export interface DashboardStat {
  sshStatus: string;
  targetHost: string;
  infrastructure: string;
  deployment: string;
}

export interface DashboardAdminMessage {
  title: string;
  content: string;
  sentAt: string | null;
}

export interface RecentCluster {
  id: string;
  deploymentId: string;
  name: string;
  status: string;
  createdAt: string;
  updatedAt: string;
  config: {
    mode: string;
    network: string;
    masters: number;
    workers: number;
    os: string;
    vmCount: number;
  };
}

export interface DashboardSummaryResponse {
  profile: DashboardProfile;
  adminMessage: DashboardAdminMessage;
  stats: DashboardStat;
  recentClusters: RecentCluster[];
}

@Injectable({
  providedIn: 'root'
})
export class DashboardService {
  private http = inject(HttpClient);
  private apiUrl = 'http://127.0.0.1:5000/api/dashboard';

  getSummary(): Observable<DashboardSummaryResponse> {
    return this.http.get<DashboardSummaryResponse>(`${this.apiUrl}/summary`);
  }
}