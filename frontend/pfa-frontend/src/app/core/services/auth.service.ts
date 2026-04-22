import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, tap } from 'rxjs';

export interface LoginPayload {
  emailOrUsername: string;
  password: string;
}

export interface RegisterPayload {
  firstName: string;
  lastName: string;
  username: string;
  email: string;
  password: string;
}

export interface LoginSupportPayload {
  category: 'general' | 'password_reset';
  identifier: string;
  subject: string;
  message: string;
  requestedPassword?: string;
}

@Injectable({
  providedIn: 'root'
})
export class AuthService {
  private apiUrl = 'http://127.0.0.1:5000/api/auth';

  constructor(private http: HttpClient) {}

  login(payload: LoginPayload): Observable<any> {
    return this.http.post(`${this.apiUrl}/login`, payload).pipe(
      tap((response: any) => {
        const token = response?.accessToken || response?.access_token;

        if (token) {
          sessionStorage.setItem('accessToken', token);
        }

        if (response?.user) {
          sessionStorage.setItem('user', JSON.stringify(response.user));
        }
      })
    );
  }

  register(payload: RegisterPayload): Observable<any> {
    return this.http.post(`${this.apiUrl}/register`, payload);
  }

  sendLoginSupportRequest(payload: LoginSupportPayload): Observable<any> {
    return this.http.post(`${this.apiUrl}/support-request`, payload);
  }

  logout(): void {
    sessionStorage.removeItem('accessToken');
    sessionStorage.removeItem('user');

    sessionStorage.removeItem('pfa_ssh_session');
    sessionStorage.removeItem('pfa_host_session');
    sessionStorage.removeItem('pfa_infra_session');
    sessionStorage.removeItem('pfa_services_session');
    sessionStorage.removeItem('pfa_deployment_session');
    sessionStorage.removeItem('currentClusterId');
  }

  getToken(): string | null {
    return sessionStorage.getItem('accessToken');
  }

  getUser(): any | null {
    const raw = sessionStorage.getItem('user');
    return raw ? JSON.parse(raw) : null;
  }

  isLoggedIn(): boolean {
    return !!this.getToken();
  }

  isAdmin(): boolean {
    return this.getUser()?.role === 'admin';
  }
}