import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { AdminSidebarComponent } from '../../layout/admin-sidebar/admin-sidebar';
import {
  AdminClusterDetail,
  AdminClusterItem,
  AdminClustersApiService
} from '../../core/services/admin-clusters-api.service';

@Component({
  selector: 'app-admin-clusters',
  standalone: true,
  imports: [CommonModule, RouterModule, AdminSidebarComponent],
  templateUrl: './admin-clusters.html',
  styleUrls: ['./admin-clusters.css']
})
export class AdminClustersComponent implements OnInit {
  clusters: AdminClusterItem[] = [];
  isLoading = true;
  errorMessage = '';
  actionMessage = '';

  total = 0;
  running = 0;
  stopped = 0;
  error = 0;

  selectedCluster: AdminClusterDetail | null = null;
  isModalOpen = false;
  isDetailLoading = false;
  detailErrorMessage = '';

  constructor(private adminClustersApi: AdminClustersApiService) {}

  ngOnInit(): void {
    this.loadClusters();
  }

  loadClusters(): void {
    this.isLoading = true;
    this.errorMessage = '';
    this.actionMessage = '';

    this.adminClustersApi.getClusters().subscribe({
      next: (response) => {
        this.clusters = response.data.items;
        this.total = response.data.total;
        this.running = response.data.running;
        this.stopped = response.data.stopped;
        this.error = response.data.error;
        this.isLoading = false;
      },
      error: (err) => {
        console.error('Admin clusters load error', err);
        this.errorMessage = err?.error?.message || 'Impossible de charger les clusters.';
        this.isLoading = false;
      }
    });
  }

  openClusterDetails(cluster: AdminClusterItem): void {
    this.isModalOpen = true;
    this.isDetailLoading = true;
    this.detailErrorMessage = '';
    this.selectedCluster = null;

    this.adminClustersApi.getClusterDetails(cluster.id).subscribe({
      next: (response) => {
        this.selectedCluster = response.data;
        this.isDetailLoading = false;
      },
      error: (err) => {
        console.error('Cluster detail error', err);
        this.detailErrorMessage = err?.error?.message || 'Impossible de charger les détails du cluster.';
        this.isDetailLoading = false;
      }
    });
  }

  closeModal(): void {
    this.isModalOpen = false;
    this.selectedCluster = null;
    this.detailErrorMessage = '';
    this.isDetailLoading = false;
  }

  deleteCluster(cluster: AdminClusterItem): void {
    const confirmed = confirm(`Supprimer le cluster "${cluster.name}" ?`);
    if (!confirmed) return;

    this.actionMessage = '';
    this.errorMessage = '';

    this.adminClustersApi.deleteCluster(cluster.id).subscribe({
      next: (res) => {
        this.actionMessage = res?.message || 'Cluster supprimé.';
        this.loadClusters();
        if (this.selectedCluster?.id === cluster.id) {
          this.closeModal();
        }
      },
      error: (err) => {
        this.errorMessage = err?.error?.message || 'Erreur lors de la suppression du cluster.';
      }
    });
  }

  getStatusClass(status: string): string {
    const value = (status || '').toLowerCase();

    if (['running', 'active', 'success', 'approved'].includes(value)) return 'badge-success';
    if (['stopped', 'pending', 'warning'].includes(value)) return 'badge-warning';
    if (['error', 'failed', 'rejected', 'suspended'].includes(value)) return 'badge-error';

    return 'badge-neutral';
  }

  formatDate(value: string): string {
    if (!value) return '-';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleString();
  }

  getVmIp(vm: any): string {
    return vm?.privateIp || vm?.ip || vm?.ipAddress || '-';
  }

  getPlatformsLabel(platforms: any): string {
    if (!platforms || typeof platforms !== 'object') return '-';

    const entries = Object.entries(platforms)
      .filter(([_, value]) => !!value)
      .map(([key]) => key);

    return entries.length ? entries.join(', ') : '-';
  }

  asJson(value: any): string {
    if (!value) return '{}';
    return JSON.stringify(value, null, 2);
  }
}