import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { AdminSidebarComponent } from '../../layout/admin-sidebar/admin-sidebar';
import { AdminService, AdminUser } from '../../core/services/admin.service';

@Component({
  selector: 'app-admin-users',
  standalone: true,
  imports: [CommonModule, RouterModule, AdminSidebarComponent],
  templateUrl: './admin-users.html',
  styleUrls: ['./admin-users.css']
})
export class AdminUsersComponent implements OnInit {
  users: AdminUser[] = [];
  isLoading = true;
  errorMessage = '';
  actionMessage = '';

  constructor(private adminService: AdminService) {}

  ngOnInit(): void {
    this.loadUsers();
  }

  loadUsers(): void {
    this.isLoading = true;
    this.errorMessage = '';

    this.adminService.getUsers().subscribe({
      next: (users) => {
        this.users = users;
        this.isLoading = false;
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur de chargement des utilisateurs';
        this.isLoading = false;
      }
    });
  }

  get totalUsers(): number {
    return this.users.length;
  }

  get pendingUsers(): number {
    return this.users.filter(u => (u.status || '').toLowerCase() === 'pending').length;
  }

  get approvedUsers(): number {
    return this.users.filter(u => (u.status || '').toLowerCase() === 'approved').length;
  }

  get suspendedUsers(): number {
    return this.users.filter(u => (u.status || '').toLowerCase() === 'suspended').length;
  }

  approveUser(user: AdminUser): void {
    this.actionMessage = '';
    this.errorMessage = '';

    this.adminService.approveUser(user.id).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Compte approuvé';
        this.loadUsers();
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors de l’approbation';
      }
    });
  }

  rejectUser(user: AdminUser): void {
    this.actionMessage = '';
    this.errorMessage = '';

    this.adminService.rejectUser(user.id).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Compte refusé';
        this.loadUsers();
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors du refus';
      }
    });
  }

  suspendUser(user: AdminUser): void {
    this.actionMessage = '';
    this.errorMessage = '';

    this.adminService.suspendUser(user.id).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Compte suspendu';
        this.loadUsers();
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors de la suspension';
      }
    });
  }

  editUser(user: AdminUser): void {
    const newRole = prompt('Nouveau rôle (admin/user) :', user.role);
    const newStatus = prompt('Nouveau statut (pending/approved/rejected/suspended) :', user.status);

    if (!newRole || !newStatus) return;

    this.adminService.updateUser(user.id, {
      role: newRole,
      status: newStatus
    }).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Compte modifié';
        this.loadUsers();
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors de la modification';
      }
    });
  }

  resetPassword(user: AdminUser): void {
    const newPassword = prompt(`Nouveau mot de passe pour ${user.username} :`);
    if (!newPassword) return;

    this.adminService.resetPassword(user.id, newPassword).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Mot de passe réinitialisé';
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors du reset mot de passe';
      }
    });
  }

  getStatusClass(status: string): string {
    const value = (status || '').toLowerCase();

    if (['approved', 'active'].includes(value)) return 'badge-success';
    if (['pending'].includes(value)) return 'badge-warning';
    if (['rejected', 'suspended'].includes(value)) return 'badge-error';

    return 'badge-neutral';
  }

  formatDate(value: string | null | undefined): string {
  if (!value) return '-';

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;

  return date.toLocaleString();
}
}