import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { AdminDashboardApiResponse } from '../models/admin-dashboard.models';

@Injectable({
  providedIn: 'root'
})
export class AdminDashboardApiService {
  private apiUrl = 'http://127.0.0.1:5000/api/admin';

  constructor(private http: HttpClient) {}

  getDashboard(): Observable<AdminDashboardApiResponse> {
    return this.http.get<AdminDashboardApiResponse>(`${this.apiUrl}/dashboard`);
  }
}