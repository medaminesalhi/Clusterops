import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface HostCheckPayload {
  ip: string;
  user: string;
  password: string;
}

export interface HostCheckResponse {
  ok: boolean;
  stdout?: string;
  stderr?: string;
  code?: number;
  error?: string;
  suggestions?: string[];

  checks?: {
    vagrant?: {
      ok: boolean;
      version?: string;
      message?: string;
    };
    virtualbox?: {
      ok: boolean;
      version?: string;
      message?: string;
    };
    ram?: {
      total_gb?: number;
      free_gb?: number;
      ok: boolean;
      message?: string;
    };
    cpu?: {
      cores?: number;
      ok: boolean;
      message?: string;
    };
    disk?: {
      free_gb?: number;
      ok: boolean;
      message?: string;
    };
  };
}

@Injectable({
  providedIn: 'root'
})
export class HostCheckService {
  private http = inject(HttpClient);
  private apiBase = 'http://127.0.0.1:5000/api';

  checkHost(payload: HostCheckPayload): Observable<HostCheckResponse> {
    return this.http.post<HostCheckResponse>(`${this.apiBase}/host/check`, payload);
  }
}