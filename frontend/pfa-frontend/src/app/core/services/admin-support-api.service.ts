import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface AdminSupportTicket {
  id: string;
  userId: string;
  userLabel: string;
  username: string;
  email: string;
  subject: string;
  message: string;
  status: string;
  priority: string;
  createdAt: string;
  updatedAt: string;
  adminReply: string;
}

export interface AdminNotificationItem {
  id: string;
  userId: string;
  userLabel: string;
  username: string;
  email: string;
  title: string;
  message: string;
  type: string;
  isRead: boolean;
  createdAt: string;
}

export interface AdminUserSelectItem {
  id: string;
  label: string;
  firstName: string;
  lastName: string;
  username: string;
  email: string;
  status: string;
  role: string;
}

export interface AdminSupportResponse {
  success: boolean;
  message: string;
  data: {
    tickets: AdminSupportTicket[];
    notifications: AdminNotificationItem[];
    stats: {
      totalTickets: number;
      openTickets: number;
      inProgressTickets: number;
      resolvedTickets: number;
      totalNotifications: number;
    };
  };
}

export interface AdminSupportTicketResponse {
  success: boolean;
  message: string;
  data: AdminSupportTicket;
}

export interface AdminUsersSelectResponse {
  success: boolean;
  message: string;
  data: AdminUserSelectItem[];
}

@Injectable({
  providedIn: 'root'
})
export class AdminSupportApiService {
  private apiUrl = 'http://127.0.0.1:5000/api/admin';

  constructor(private http: HttpClient) {}

  getSupportData(): Observable<AdminSupportResponse> {
    return this.http.get<AdminSupportResponse>(`${this.apiUrl}/support`);
  }

  getTicket(ticketId: string): Observable<AdminSupportTicketResponse> {
    return this.http.get<AdminSupportTicketResponse>(`${this.apiUrl}/support/tickets/${ticketId}`);
  }

  updateTicket(ticketId: string, payload: { status: string; adminReply: string }): Observable<any> {
    return this.http.put(`${this.apiUrl}/support/tickets/${ticketId}`, payload);
  }

  sendNotification(payload: {
    userId: string;
    title: string;
    message: string;
    type: string;
  }): Observable<any> {
    return this.http.post(`${this.apiUrl}/support/notifications`, payload);
  }

  getUsersSelect(): Observable<AdminUsersSelectResponse> {
    return this.http.get<AdminUsersSelectResponse>(`${this.apiUrl}/support/users-select`);
  }
}