// src/app/core/services/admin-clusters-api.service.ts

import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface AdminClusterItem {
  id: string;
  name: string;
  ownerId: string;
  ownerLabel: string;
  status: string;
  vmCount: number;
  serviceAssignmentsCount: number;
  networkMode: string;
  privateNetworkPrefix: string;
  monitoringEnabled: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface AdminClusterDetailVm {
  id?: string | number;
  name: string;
  hostname?: string;
  cpu?: number;
  ram?: number;
  disk?: number;
  privateIp?: string;
  ip?: string;
  ipAddress?: string;
}

export interface AdminClusterDetailAssignment {
  vmName: string;
  roles: string[];
}

export interface AdminClusterDetail {
  id: string;
  name: string;
  ownerId: string;
  ownerLabel: string;
  status: string;
  createdAt: string;
  updatedAt: string;
  ssh: {
    ip: string;
    user: string;
    password: string;
  };
  infrastructure: {
    clusterName: string;
    networkMode: string;
    privateNetworkPrefix: string;
    box: string;
    osProfile: string;
    vms: AdminClusterDetailVm[];
  };
  services: {
    platforms: any;
    hadoopMode: string;
    sparkMode: string;
    kafkaMode: string;
    assignments: AdminClusterDetailAssignment[];
  };
  monitoringAdvanced: {
    enabled: boolean;
    status: string;
    vmStatus: string;
    urls: any;
    monitoringVm: any;
  };
}

export interface AdminClusterListResponse {
  success: boolean;
  message: string;
  data: {
    items: AdminClusterItem[];
    total: number;
    running: number;
    stopped: number;
    error: number;
  };
}

export interface AdminClusterDetailResponse {
  success: boolean;
  message: string;
  data: AdminClusterDetail;
}

@Injectable({
  providedIn: 'root'
})
export class AdminClustersApiService {
  private apiUrl = 'http://127.0.0.1:5000/api/admin';

  constructor(private http: HttpClient) {}

  getClusters(): Observable<AdminClusterListResponse> {
    return this.http.get<AdminClusterListResponse>(`${this.apiUrl}/clusters`);
  }

  getClusterDetails(clusterId: string): Observable<AdminClusterDetailResponse> {
    return this.http.get<AdminClusterDetailResponse>(`${this.apiUrl}/clusters/${clusterId}`);
  }

  deleteCluster(clusterId: string): Observable<any> {
    return this.http.delete(`${this.apiUrl}/clusters/${clusterId}`);
  }
}