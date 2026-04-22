import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { AdminSidebarComponent } from '../../layout/admin-sidebar/admin-sidebar';
import { AdminDashboardApiService } from '../../core/services/admin-dashboard-api.service';
import {
  AdminDashboardData,
  AdminRecentActivityItem,
  AdminRecentClusterItem,
  AdminRecentDeploymentItem,
  AdminRecentTicketItem
} from '../../core/models/admin-dashboard.models';

@Component({
  selector: 'app-admin-dashboard',
  standalone: true,
  imports: [CommonModule, RouterModule, AdminSidebarComponent],
  templateUrl: './admin-dashboard.html',
  styleUrls: ['./admin-dashboard.css']
})
export class AdminDashboardComponent implements OnInit {
  dashboard: AdminDashboardData | null = null;
  isLoading = true;
  errorMessage = '';

  constructor(private adminDashboardApiService: AdminDashboardApiService) {}

  ngOnInit(): void {
    this.loadDashboard();
  }

  loadDashboard(): void {
    this.isLoading = true;
    this.errorMessage = '';

    this.adminDashboardApiService.getDashboard().subscribe({
      next: (response) => {
        this.dashboard = response.data;
        this.isLoading = false;
      },
      error: (err) => {
        console.error('Admin dashboard load error', err);
        this.errorMessage = err?.error?.message || 'Impossible de charger le dashboard admin.';
        this.isLoading = false;
      }
    });
  }

  getStatusClass(status: string): string {
    const value = (status || '').toLowerCase();

    if (['success', 'approved', 'active', 'deployed', 'running', 'resolved'].includes(value)) {
      return 'badge-success';
    }

    if (['pending', 'warning', 'open', 'draft', 'in_progress'].includes(value)) {
      return 'badge-warning';
    }

    if (['error', 'failed', 'rejected', 'suspended', 'blocked', 'alert'].includes(value)) {
      return 'badge-error';
    }

    return 'badge-neutral';
  }

  formatDate(value: string | null | undefined): string {
    if (!value) return '-';

    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;

    return date.toLocaleString();
  }

  trackActivity(_: number, item: AdminRecentActivityItem): string {
    return `${item.type}-${item.timestamp}-${item.title}`;
  }

  trackCluster(_: number, item: AdminRecentClusterItem): string {
    return item.id;
  }

  trackDeployment(_: number, item: AdminRecentDeploymentItem): string {
    return item.deploymentId;
  }

  trackTicket(_: number, item: AdminRecentTicketItem): string {
    return item.id;
  }

  get totalUsers(): number {
    return this.dashboard?.summary?.users?.total ?? 0;
  }

  get pendingUsers(): number {
    return this.dashboard?.summary?.users?.pending ?? 0;
  }

  get totalClusters(): number {
    return this.dashboard?.summary?.clusters?.total ?? 0;
  }

  get monitoringEnabled(): number {
    return this.dashboard?.summary?.clusters?.monitoringEnabled ?? 0;
  }

  get runningDeployments(): number {
    return this.dashboard?.summary?.deployments?.running ?? 0;
  }

  get openSupport(): number {
    return this.dashboard?.summary?.support?.open ?? 0;
  }
}