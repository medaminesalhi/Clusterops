import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface SshPayload {
  ip: string;
  user: string;
  password: string;
}

export interface SshApiResponse {
  ok: boolean;
  stdout?: string;
  stderr?: string;
  code?: number;
  error?: string;
  suggestions?: string[];
}

@Injectable({
  providedIn: 'root'
})
export class SshService {
  private http = inject(HttpClient);
  private apiBase = 'http://127.0.0.1:5000/api';

  testConnection(payload: SshPayload): Observable<SshApiResponse> {
    return this.http.post<SshApiResponse>(`${this.apiBase}/ssh/test`, payload);
  }
}