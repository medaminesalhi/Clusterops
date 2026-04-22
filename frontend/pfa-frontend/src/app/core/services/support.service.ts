import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface CreateTicketPayload {
  subject: string;
  message: string;
}

@Injectable({
  providedIn: 'root'
})
export class SupportService {
  private http = inject(HttpClient);
  private apiUrl = 'http://127.0.0.1:5000/api/support';

  createTicket(payload: CreateTicketPayload): Observable<any> {
    return this.http.post(`${this.apiUrl}/tickets`, payload);
  }
}