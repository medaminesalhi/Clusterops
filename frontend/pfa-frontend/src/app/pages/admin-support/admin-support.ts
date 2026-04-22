import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { AdminSidebarComponent } from '../../layout/admin-sidebar/admin-sidebar';
import {
  AdminNotificationItem,
  AdminSupportApiService,
  AdminSupportTicket,
  AdminUserSelectItem
} from '../../core/services/admin-support-api.service';

@Component({
  selector: 'app-admin-support',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, AdminSidebarComponent],
  templateUrl: './admin-support.html',
  styleUrls: ['./admin-support.css']
})
export class AdminSupportComponent implements OnInit {
  tickets: AdminSupportTicket[] = [];
  notifications: AdminNotificationItem[] = [];
  usersSelect: AdminUserSelectItem[] = [];

  isLoading = true;
  usersLoading = false;
  errorMessage = '';
  actionMessage = '';

  totalTickets = 0;
  openTickets = 0;
  inProgressTickets = 0;
  resolvedTickets = 0;
  totalNotifications = 0;

  selectedTicket: AdminSupportTicket | null = null;
  isTicketModalOpen = false;
  isTicketLoading = false;
  ticketErrorMessage = '';

  replyForm = {
    status: 'open',
    adminReply: ''
  };

  notificationForm = {
    userId: '',
    title: '',
    message: '',
    type: 'info'
  };

  constructor(private adminSupportApi: AdminSupportApiService) {}

  ngOnInit(): void {
    this.loadSupportData();
    this.loadUsersSelect();
  }

  loadSupportData(): void {
    this.isLoading = true;
    this.errorMessage = '';
    this.actionMessage = '';

    this.adminSupportApi.getSupportData().subscribe({
      next: (response) => {
        this.tickets = response.data.tickets;
        this.notifications = response.data.notifications;

        this.totalTickets = response.data.stats.totalTickets;
        this.openTickets = response.data.stats.openTickets;
        this.inProgressTickets = response.data.stats.inProgressTickets;
        this.resolvedTickets = response.data.stats.resolvedTickets;
        this.totalNotifications = response.data.stats.totalNotifications;

        this.isLoading = false;
      },
      error: (err) => {
        console.error('Admin support load error', err);
        this.errorMessage = err?.error?.message || 'Impossible de charger le support admin.';
        this.isLoading = false;
      }
    });
  }

  loadUsersSelect(): void {
    this.usersLoading = true;

    this.adminSupportApi.getUsersSelect().subscribe({
      next: (response) => {
        this.usersSelect = response.data || [];
        this.usersLoading = false;
      },
      error: (err) => {
        console.error('Users select load error', err);
        this.usersSelect = [];
        this.usersLoading = false;
      }
    });
  }

  openTicket(ticket: AdminSupportTicket): void {
    this.isTicketModalOpen = true;
    this.isTicketLoading = true;
    this.ticketErrorMessage = '';
    this.selectedTicket = null;

    this.adminSupportApi.getTicket(ticket.id).subscribe({
      next: (response) => {
        this.selectedTicket = response.data;
        this.replyForm.status = response.data.status || 'open';
        this.replyForm.adminReply = response.data.adminReply || '';
        this.notificationForm.userId = response.data.userId || '';
        this.isTicketLoading = false;
      },
      error: (err) => {
        this.ticketErrorMessage = err?.error?.message || 'Impossible de charger le ticket.';
        this.isTicketLoading = false;
      }
    });
  }

  closeTicketModal(): void {
    this.isTicketModalOpen = false;
    this.selectedTicket = null;
    this.ticketErrorMessage = '';
    this.isTicketLoading = false;
    this.replyForm = {
      status: 'open',
      adminReply: ''
    };
  }

  saveTicket(): void {
    if (!this.selectedTicket) return;

    this.adminSupportApi.updateTicket(this.selectedTicket.id, this.replyForm).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Ticket mis à jour.';
        this.closeTicketModal();
        this.loadSupportData();
      },
      error: (err) => {
        this.ticketErrorMessage = err?.error?.message || 'Erreur lors de la mise à jour du ticket.';
      }
    });
  }

  sendNotification(): void {
    this.errorMessage = '';
    this.actionMessage = '';

    if (!this.notificationForm.userId || !this.notificationForm.title || !this.notificationForm.message) {
      this.errorMessage = 'Utilisateur, titre et message sont obligatoires.';
      return;
    }

    this.adminSupportApi.sendNotification(this.notificationForm).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Notification envoyée.';
        this.notificationForm = {
          userId: '',
          title: '',
          message: '',
          type: 'info'
        };
        this.loadSupportData();
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors de l’envoi de la notification.';
      }
    });
  }

  formatDate(value: string): string {
    if (!value) return '-';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleString();
  }

  getStatusClass(status: string): string {
    const value = (status || '').toLowerCase();

    if (['resolved', 'success'].includes(value)) return 'badge-success';
    if (['open', 'warning'].includes(value)) return 'badge-warning';
    if (['in_progress', 'pending', 'info'].includes(value)) return 'badge-info';

    return 'badge-neutral';
  }

  getNotificationTypeClass(type: string): string {
    const value = (type || '').toLowerCase();

    if (value === 'alert') return 'badge-error';
    if (value === 'warning') return 'badge-warning';
    return 'badge-info';
  }

  fillNotificationFromTicket(ticket: AdminSupportTicket): void {
    this.notificationForm.userId = ticket.userId;
    this.notificationForm.title = `Réponse support: ${ticket.subject}`;
  }
}