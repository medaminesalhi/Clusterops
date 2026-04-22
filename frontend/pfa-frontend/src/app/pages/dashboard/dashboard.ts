import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  DashboardService,
  DashboardSummaryResponse,
  RecentCluster
} from '../../core/services/dashboard.service';
import { SupportService } from '../../core/services/support.service';
import { DeploymentFilesService } from '../../core/services/deployment-files.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './dashboard.html',
  styleUrls: ['./dashboard.css']
})
export class DashboardComponent implements OnInit {
  private dashboardService = inject(DashboardService);
  private supportService = inject(SupportService);
  private deploymentFilesService = inject(DeploymentFilesService);

  loading = true;
  errorMessage = '';
  successMessage = '';
  sendingSupport = false;

  showAdminMessageModal = false;

  user = {
    firstName: '',
    lastName: '',
    email: '',
    role: '',
    status: '',
    createdAt: '',
    lastLogin: '',
    clustersCount: 0
  };

  adminMessage = {
    title: 'Message administrateur',
    content: 'Aucun message de l’administrateur pour le moment.',
    sentAt: ''
  };

  stats = [
    {
      label: 'Statut SSH',
      value: 'Non connecté',
      detail: 'Connexion au poste distant non initiée.',
      tone: 'neutral'
    },
    {
      label: 'Machine cible',
      value: 'Non vérifiée',
      detail: 'Les prérequis n’ont pas encore été analysés.',
      tone: 'warning'
    },
    {
      label: 'Infrastructure',
      value: '0 VM',
      detail: 'Aucune machine virtuelle définie.',
      tone: 'info'
    },
    {
      label: 'Déploiement',
      value: 'En attente',
      detail: 'Aucun cluster lancé pour le moment.',
      tone: 'accent'
    }
  ];

  workflow = [
    {
      step: '01',
      title: 'Connexion SSH',
      description: 'Connexion sécurisée à la machine distante.'
    },
    {
      step: '02',
      title: 'Vérification hôte',
      description: 'Analyse RAM, CPU, disque, Vagrant et VirtualBox.'
    },
    {
      step: '03',
      title: 'Infrastructure',
      description: 'Définition des VM et du réseau privé.'
    },
    {
      step: '04',
      title: 'Services Hadoop',
      description: 'Affectation des rôles sur les différents nœuds.'
    },
    {
      step: '05',
      title: 'Validation',
      description: 'Contrôle global des ressources et de la topologie.'
    },
    {
      step: '06',
      title: 'Déploiement',
      description: 'Exécution automatisée et suivi du cluster.'
    }
  ];

  clusters: Array<{
    id: string;
    deploymentId: string;
    name: string;
    createdAt: string;
    status: string;
    nodes: number;
    config: {
      mode: string;
      network: string;
      master: number;
      workers: number;
      os: string;
    };
  }> = [];

  supportForm = {
    subject: '',
    message: ''
  };

  ngOnInit(): void {
    this.loadDashboard();
  }

  loadDashboard(): void {
    this.loading = true;
    this.errorMessage = '';

    this.dashboardService.getSummary().subscribe({
      next: (response: DashboardSummaryResponse) => {
        this.user = {
          firstName: response.profile.firstName || '',
          lastName: response.profile.lastName || '',
          email: response.profile.email || '',
          role: response.profile.role || '',
          status: response.profile.status || '',
          createdAt: this.formatDate(response.profile.createdAt),
          lastLogin: this.formatDate(response.profile.lastLogin),
          clustersCount: response.profile.clustersCount || 0
        };

        this.adminMessage = {
          title: response.adminMessage?.title || 'Message administrateur',
          content: response.adminMessage?.content || 'Aucun message de l’administrateur pour le moment.',
          sentAt: this.formatDate(response.adminMessage?.sentAt || '')
        };

        this.stats = [
          {
            label: 'Statut SSH',
            value: response.stats.sshStatus || 'Non connecté',
            detail: 'Connexion au poste distant non initiée.',
            tone: 'neutral'
          },
          {
            label: 'Machine cible',
            value: response.stats.targetHost || 'Non vérifiée',
            detail: 'Les prérequis n’ont pas encore été analysés.',
            tone: 'warning'
          },
          {
            label: 'Infrastructure',
            value: response.stats.infrastructure || '0 VM',
            detail: 'Aucune machine virtuelle définie.',
            tone: 'info'
          },
          {
            label: 'Déploiement',
            value: response.stats.deployment || 'En attente',
            detail: 'Aucun cluster lancé pour le moment.',
            tone: 'accent'
          }
        ];

        this.clusters = (response.recentClusters || []).map((cluster: RecentCluster) => ({
          id: cluster.id,
          deploymentId: cluster.deploymentId || cluster.id,
          name: cluster.name,
          createdAt: this.formatDate(cluster.createdAt),
          status: this.mapClusterStatus(cluster.status),
          nodes: cluster.config?.vmCount || 0,
          config: {
            mode: cluster.config?.mode || '-',
            network: this.formatNetworkLabel(cluster.config?.network || '-'),
            master: cluster.config?.masters || 0,
            workers: cluster.config?.workers || 0,
            os: this.formatOsLabel(cluster.config?.os || '-')
          }
        }));

        this.loading = false;
      },
      error: (error) => {
        console.error('Erreur dashboard:', error);
        this.errorMessage = 'Impossible de charger les données du dashboard.';
        this.loading = false;
      }
    });
  }

  sendSupportMessage(): void {
    this.errorMessage = '';
    this.successMessage = '';

    if (!this.supportForm.subject.trim() || !this.supportForm.message.trim()) {
      this.errorMessage = 'Veuillez remplir le sujet et le message.';
      return;
    }

    this.sendingSupport = true;

    this.supportService.createTicket(this.supportForm).subscribe({
      next: () => {
        this.successMessage = 'Votre message a bien été envoyé à l’administrateur.';
        this.supportForm = {
          subject: '',
          message: ''
        };
        this.sendingSupport = false;
      },
      error: (error) => {
        console.error('Erreur support:', error);
        this.errorMessage = error?.error?.message || 'Échec de l’envoi du message.';
        this.sendingSupport = false;
      }
    });
  }

  openAdminMessageModal(): void {
    this.showAdminMessageModal = true;
  }

  closeAdminMessageModal(): void {
    this.showAdminMessageModal = false;
  }
  getAccountStatusLabel(): string {
  return this.user.status === 'approved' ? 'Compte validé' : 'Compte en attente';
}
  hasAdminMessage(): boolean {
    return !!this.adminMessage.content && this.adminMessage.content !== 'Aucun message de l’administrateur pour le moment.';
  }
  getAccountStatusClass(): string {
    return this.user.status === 'approved' ? 'account-status valid' : 'account-status pending';
  }
  
  downloadDeploymentLog(deploymentId: string): void {
    this.deploymentFilesService.downloadDeploymentLog(deploymentId).subscribe({
      next: (blob) => this.downloadFile(blob, `${deploymentId}.log`),
      error: (error) => {
        console.error('Erreur téléchargement log:', error);
        this.errorMessage = 'Impossible de télécharger le fichier de log.';
      }
    });
  }

  downloadTraceLog(deploymentId: string): void {
    this.deploymentFilesService.downloadTraceLog(deploymentId).subscribe({
      next: (blob) => this.downloadFile(blob, `${deploymentId}_commands.log`),
      error: (error) => {
        console.error('Erreur téléchargement trace:', error);
        this.errorMessage = 'Impossible de télécharger le fichier de trace.';
      }
    });
  }

  private downloadFile(blob: Blob, filename: string): void {
    const url = window.URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    window.URL.revokeObjectURL(url);
  }

  getInitials(): string {
    return `${this.user.firstName.charAt(0)}${this.user.lastName.charAt(0)}`.toUpperCase();
  }

  getRoleLabel(): string {
    if (this.user.role === 'admin') return 'Administrateur';
    if (this.user.role === 'user') return 'Utilisateur';
    return this.user.role || '-';
  }

  private formatDate(value: string | null | undefined): string {
    if (!value) return '-';

    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;

    return date.toLocaleString('fr-FR', {
      year: 'numeric',
      month: 'long',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    });
  }

  private mapClusterStatus(status: string): string {
    if (status === 'draft') return 'Brouillon';
    if (status === 'deployed') return 'Déployé';
    if (status === 'stopped') return 'Arrêté';
    if (status === 'success') return 'Succès';
    if (status === 'running') return 'En cours';
    if (status === 'error') return 'Erreur';
    return status || '-';
  }

  private formatNetworkLabel(value: string): string {
    if (value === 'private_network') return 'Private Network';
    if (value === 'nat') return 'NAT';
    if (value === 'nat-private') return 'NAT + Private';
    return value;
  }

  private formatOsLabel(value: string): string {
    if (value === 'jammy') return 'Ubuntu Jammy';
    if (value === 'ubuntu-server') return 'Ubuntu Server';
    return value;
  }
}