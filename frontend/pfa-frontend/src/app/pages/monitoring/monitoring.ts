import { CommonModule } from '@angular/common';
import { Component, OnInit, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { MonitoringApiService } from '../../core/services/monitoring-api.service';
import { MonitoringSessionService } from '../../core/services/monitoring-session.service';
import {
  MonitoringDiagnosticItem,
  MonitoringEndpoint,
  MonitoringHealthCard,
  MonitoringNode,
  MonitoringPageData,
  MonitoringServiceItem
} from '../../core/models/monitoring.models';

@Component({
  selector: 'app-monitoring',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './monitoring.html',
  styleUrls: ['./monitoring.css']
})
export class MonitoringComponent implements OnInit {
  private readonly monitoringApi = inject(MonitoringApiService);
  private readonly monitoringSession = inject(MonitoringSessionService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  data: MonitoringPageData | null = null;
  isLoading = false;
  errorMessage = '';

  actionLoading: 'start' | 'stop' | 'restart' | '' = '';
  actionMessage = '';
  actionError = '';

  showTerminal = false;
  terminalMode: 'versions' | 'diagnostics' = 'versions';
  terminalLines: string[] = [];

  clusterId: string | null = null;

  ngOnInit(): void {
    this.route.paramMap.subscribe((params) => {
      this.clusterId = params.get('clusterId');

      const cached = this.monitoringSession.getMonitoringData();

      if (cached && !this.clusterId) {
        this.data = cached;
        return;
      }

      this.loadMonitoringData();
    });
  }

  loadMonitoringData(): void {
    this.isLoading = true;
    this.errorMessage = '';

    this.monitoringApi.getMonitoringPageData(this.clusterId || undefined).subscribe({
      next: (response: MonitoringPageData) => {
        this.data = response;
        this.monitoringSession.setMonitoringData(response);
        this.isLoading = false;
      },
      error: (error: unknown) => {
      console.error('Monitoring load error', error);
      this.errorMessage =
        (error as any)?.error?.message ||
        'Connexion SSH requise. Veuillez d’abord valider la connexion SSH pour charger les données de healthcare.';
      this.isLoading = false;
    }
    });
  }

  refresh(): void {
    this.loadMonitoringData();
  }

  startCluster(): void {
    this.runClusterAction('start');
  }

  stopCluster(): void {
    this.runClusterAction('stop');
  }

  restartCluster(): void {
    this.runClusterAction('restart');
  }

  goToAdvancedMonitoring(): void {
    if (this.clusterId) {
      this.router.navigate(['/app/advanced-monitoring', this.clusterId]);
      return;
    }

    this.router.navigate(['/app/advanced-monitoring']);
  }

  private runClusterAction(action: 'start' | 'stop' | 'restart'): void {
    this.actionLoading = action;
    this.actionMessage = '';
    this.actionError = '';

    const request$ =
      action === 'start'
        ? this.monitoringApi.startCluster(this.clusterId || undefined)
        : action === 'stop'
          ? this.monitoringApi.stopCluster(this.clusterId || undefined)
          : this.monitoringApi.restartCluster(this.clusterId || undefined);

    request$.subscribe({
      next: (response) => {
        this.actionMessage = response.message || 'Action exécutée avec succès.';
        this.actionLoading = '';

        const rawLines = (response.data?.actions || []).flatMap((item) => {
          const lines: string[] = [];
          lines.push(`${item.step} :: exit=${item.code}`);

          if (item.stdout?.trim()) {
            lines.push(`stdout :: ${item.stdout.trim()}`);
          }

          if (item.stderr?.trim()) {
            lines.push(`stderr :: ${item.stderr.trim()}`);
          }

          return lines;
        });

        if (rawLines.length) {
          this.terminalMode = 'diagnostics';
          this.terminalLines = rawLines;
          this.showTerminal = true;
        }

        this.monitoringSession.clearMonitoringData?.();
        this.loadMonitoringData();
      },
      error: (error) => {
        console.error(`Cluster ${action} error`, error);
        this.actionLoading = '';
        this.actionError =
          (error as any)?.error?.message ||
          `Impossible d’exécuter l’action ${action} sur le cluster.`;
      }
    });
  }

  openTerminal(mode: 'versions' | 'diagnostics'): void {
    this.terminalMode = mode;
    this.terminalLines = this.buildTerminalLines(mode);
    this.showTerminal = true;
  }

  closeTerminal(): void {
    this.showTerminal = false;
  }

  private buildTerminalLines(mode: 'versions' | 'diagnostics'): string[] {
    if (!this.data) return [];

    if (mode === 'versions') {
      return this.data.services.map((service) => {
        const versionHint = service.message || 'Version / état non précisé';
        const portPart = service.port ? `port=${service.port}` : 'port=-';
        const runPart = service.running ? 'running=yes' : 'running=no';
        const installPart = service.installed ? 'installed=yes' : 'installed=no';

        return `${service.name} :: ${installPart} :: ${runPart} :: ${portPart} :: ${versionHint}`;
      });
    }

    return this.data.diagnostics.map((item) => {
      return `[${item.level.toUpperCase()}] ${item.source} :: ${item.message}`;
    });
  }

  openEndpoint(url: string): void {
    if (!url || url === '-') return;
    window.open(url, '_blank');
  }

  getHealthClass(status: string): string {
    return `health-${(status || '').toLowerCase()}`;
  }

  getProgressClass(value: number): string {
    if (value >= 80) {
      return 'danger';
    }
    if (value >= 60) {
      return 'warning';
    }
    return 'success';
  }

  getClusterStatusLabel(): string {
    if (!this.data) return 'Inconnu';

    const runningServices = this.data.metrics?.servicesRunning ?? 0;
    const nodesUp = this.data.metrics?.nodesUp ?? 0;

    if (nodesUp === 0) return 'Arrêté';
    if (nodesUp > 0 && runningServices === 0) return 'Dégradé';
    if (nodesUp > 0 && runningServices > 0) return 'Opérationnel';

    return 'Inconnu';
  }

  getClusterStatusClass(): string {
    const label = this.getClusterStatusLabel();

    if (label === 'Opérationnel') return 'status-success';
    if (label === 'Dégradé') return 'status-warning';
    if (label === 'Arrêté') return 'status-error';

    return 'status-neutral';
  }

  getMasterIp(): string {
    return this.data?.summary?.masterHost || '-';
  }

  getServicesLabel(): string {
    if (!this.data?.summary?.deployedServices?.length) {
      return '-';
    }
    return this.data.summary.deployedServices.join(' / ');
  }

  formatEndpointUrl(url: string | null | undefined): string {
    if (!url) return '-';

    const masterIp = this.getMasterIp();

    return url
      .replace('http://master', `http://${masterIp}`)
      .replace('https://master', `https://${masterIp}`)
      .replace('http://monitoring', `http://${masterIp}`)
      .replace('https://monitoring', `https://${masterIp}`);
  }

  getTerminalTitle(): string {
    return this.terminalMode === 'versions'
      ? 'Terminal · versions & état services'
      : 'Terminal · diagnostics récents';
  }

  trackById(_: number, item: MonitoringNode | MonitoringServiceItem | MonitoringEndpoint): string {
    return item.id;
  }

  trackByCard(_: number, item: MonitoringHealthCard): string {
    return item.title;
  }

  trackByDiagnostic(_: number, item: MonitoringDiagnosticItem): string {
    return `${item.source}-${item.timestamp}-${item.message}`;
  }
}