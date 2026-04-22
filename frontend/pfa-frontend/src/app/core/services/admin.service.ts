import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface AdminUser {
  id: string;
  firstName: string;
  lastName: string;
  username: string;
  email: string;
  role: 'admin' | 'user';
  status: 'pending' | 'approved' | 'rejected' | 'suspended';
  createdAt: string;
  lastLogin: string | null;
}

@Injectable({
  providedIn: 'root'
})
export class AdminService {
  private apiUrl = 'http://127.0.0.1:5000/api/admin';

  constructor(private http: HttpClient) {}

  private getHeaders(): HttpHeaders {
    const token = sessionStorage.getItem('accessToken') || '';
    return new HttpHeaders({
      Authorization: `Bearer ${token}`
    });
  }

  getUsers(): Observable<AdminUser[]> {
    return this.http.get<AdminUser[]>(`${this.apiUrl}/users`, {
      headers: this.getHeaders()
    });
  }

  getPendingUsers(): Observable<AdminUser[]> {
    return this.http.get<AdminUser[]>(`${this.apiUrl}/users/pending`, {
      headers: this.getHeaders()
    });
  }

  approveUser(userId: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/users/${userId}/approve`, {}, {
      headers: this.getHeaders()
    });
  }

  rejectUser(userId: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/users/${userId}/reject`, {}, {
      headers: this.getHeaders()
    });
  }

  suspendUser(userId: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/users/${userId}/suspend`, {}, {
      headers: this.getHeaders()
    });
  }

  updateUser(userId: string, payload: any): Observable<any> {
    return this.http.put(`${this.apiUrl}/users/${userId}`, payload, {
      headers: this.getHeaders()
    });
  }

  resetPassword(userId: string, newPassword: string): Observable<any> {
    return this.http.post(`${this.apiUrl}/users/${userId}/reset-password`, {
      newPassword
    }, {
      headers: this.getHeaders()
    });
  }
}