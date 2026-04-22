import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { AdvancedMonitoringApiService } from '../../core/services/advanced-monitoring-api.service';
import {
  AdvancedMonitoringActionResponse,
  AdvancedMonitoringPageData
} from '../../core/models/advanced-monitoring.models';

type MonitoringVmForm = {
  name: string;
  hostname: string;
  ip: string;
  cpu: number;
  ramGb: number;
  diskGb: number;
  osProfile: string;
  box: string;
  networkMode: string;
};

type OptionalStackForm = {
  jmxExporter: boolean;
  alertmanager: boolean;
};

type AlertingForm = {
  enabled: boolean;
  slackEnabled: boolean;
  slackWebhook: string;
  slackChannel: string;
  emailEnabled: boolean;
  smtpHost: string;
  smtpPort: number;
  emailFrom: string;
  emailTo: string;
};

type PrometheusConfigForm = {
  scrapeInterval: string;
  evaluationInterval: string;
  retentionTime: string;
};

@Component({
  selector: 'app-advanced-monitoring',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './advanced-monitoring.html',
  styleUrl: './advanced-monitoring.css'
})
export class AdvancedMonitoringComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(AdvancedMonitoringApiService);

  clusterId = signal<string | null>(null);

  isLoading = false;
  actionLoading: 'deploy' | 'redeploy' | 'start' | 'stop' | '' = '';
  actionMessage = '';
  actionError = '';

  data = signal<AdvancedMonitoringPageData | null>(null);

  monitoringVm: MonitoringVmForm = {
    name: 'monitoring',
    hostname: 'monitoring',
    ip: '192.168.56.50',
    cpu: 2,
    ramGb: 2,
    diskGb: 20,
    osProfile: 'ubuntu-server',
    box: 'ubuntu/jammy64',
    networkMode: 'nat-private'
  };

  optionalStack: OptionalStackForm = {
    jmxExporter: true,
    alertmanager: true
  };

  alerting: AlertingForm = {
    enabled: true,
    slackEnabled: false,
    slackWebhook: '',
    slackChannel: '#cluster-alerts',
    emailEnabled: false,
    smtpHost: '',
    smtpPort: 587,
    emailFrom: '',
    emailTo: ''
  };

  prometheusConfig: PrometheusConfigForm = {
    scrapeInterval: '15s',
    evaluationInterval: '15s',
    retentionTime: '5d'
  };

  constructor() {
    this.route.paramMap.subscribe((params) => {
      this.clusterId.set(params.get('clusterId'));
      this.loadPageData();
    });
  }

  readonly clusterInfo = computed(() => this.data()?.clusterInfo || null);
  readonly monitoring = computed(() => this.data()?.monitoring || null);
  readonly liveMetrics = computed(() => this.data()?.liveMetrics || null);
  readonly uiState = computed(() => (this.data() as any)?.uiState || null);

  readonly deployLogs = computed<any[]>(() => {
    const d: any = this.data();
    return d?.logs || d?.monitoring?.deploymentLogs || [];
  });

  readonly deploySteps = computed<any[]>(() => {
    const d: any = this.data();
    return d?.steps || d?.monitoring?.deploymentSteps || [];
  });

  readonly urls = computed(() => this.monitoring()?.urls || null);

  // IMPORTANT : on ne devine plus à partir de monitoringVm.name/ip
  readonly isMonitoringVmKnown = computed(() => {
    const ui: any = this.uiState();
    return !!ui?.vmExists;
  });

  readonly shouldShowDeployForm = computed(() => {
    const ui: any = this.uiState();
    return ui?.showDeployForm !== false;
  });

  readonly shouldShowMonitoringDetails = computed(() => {
    const ui: any = this.uiState();
    return !!ui?.showMonitoringDetails;
  });

  readonly canDeploy = computed(() => {
    const ui: any = this.uiState();
    return !!ui?.canDeploy;
  });

  readonly canStart = computed(() => {
    const ui: any = this.uiState();
    return !!ui?.canStart;
  });

  readonly canStop = computed(() => {
    const ui: any = this.uiState();
    return !!ui?.canStop;
  });

  readonly vmStatus = computed(() => this.monitoring()?.vmStatus || 'not_created');

  readonly vmStatusLabel = computed(() => {
    const status = this.vmStatus();
    if (status === 'running') return 'VM en fonctionnement';
    if (status === 'stopped') return 'VM arrêtée';
    if (status === 'provisioning') return 'VM en cours de préparation';
    if (status === 'error') return 'Erreur VM';
    return 'VM non créée';
  });

  readonly vmStatusClass = computed(() => {
    const status = this.vmStatus();
    if (status === 'running') return 'status-success';
    if (status === 'stopped' || status === 'provisioning') return 'status-warning';
    if (status === 'error') return 'status-error';
    return 'status-neutral';
  });

  readonly deployStatusLabel = computed(() => {
    const status = this.monitoring()?.status || 'not_deployed';
    if (status === 'deployed') return 'Monitoring déployé';
    if (status === 'deploying' || status === 'provisioning') return 'Déploiement en cours';
    if (status === 'detected') return 'VM monitoring détectée';
    if (status === 'error') return 'Erreur de déploiement';
    return 'Non déployé';
  });

  readonly deployStatusClass = computed(() => {
    const status = this.monitoring()?.status || 'not_deployed';
    if (status === 'deployed' || status === 'detected') return 'status-success';
    if (status === 'deploying' || status === 'provisioning') return 'status-warning';
    if (status === 'error') return 'status-error';
    return 'status-neutral';
  });

  readonly currentStepLabel = computed(() => {
    const steps = this.deploySteps();
    if (!steps.length) return 'Aucune étape enregistrée';
    const running = steps.find((s: any) => s.status === 'running');
    if (running) return running.label || running.key || 'Étape en cours';
    const last = steps[steps.length - 1];
    return last?.label || last?.key || 'Dernière étape';
  });

  readonly summaryLines = computed(() => {
    const monitoring: any = this.monitoring();
    const clusterInfo = this.clusterInfo();

    if (!monitoring || !clusterInfo) return [];

    const lines: string[] = [];
    lines.push(`Cluster :: ${clusterInfo.clusterName}`);
    lines.push(`Cluster ID :: ${this.data()?.clusterId || this.clusterId() || 'non spécifié'}`);
    lines.push(`VM monitoring :: ${monitoring.monitoringVm?.name || '-'} (${monitoring.monitoringVm?.ip || '-'})`);
    lines.push(
      `Ressources :: ${monitoring.monitoringVm?.cpu || 0} vCPU • ${monitoring.monitoringVm?.ramGb || 0} Go RAM • ${monitoring.monitoringVm?.diskGb || 0} Go disque`
    );
    lines.push(`Réseau :: ${monitoring.monitoringVm?.networkMode || clusterInfo.networkMode || '-'}`);
    lines.push(`Prometheus :: ${monitoring.urls?.prometheus || 'non disponible'}`);
    lines.push(`Grafana :: ${monitoring.urls?.grafana || 'non disponible'}`);
    if (monitoring.urls?.alertmanager) {
      lines.push(`Alertmanager :: ${monitoring.urls.alertmanager}`);
    }
    lines.push(`Node Exporter targets :: ${monitoring.targets?.nodeExporter?.length || 0}`);
    lines.push(`JMX targets :: ${monitoring.targets?.jmx?.length || 0}`);
    lines.push(`Scrape interval :: ${monitoring.prometheus?.scrapeInterval || '-'}`);
    lines.push(`Retention :: ${monitoring.prometheus?.retentionTime || '-'}`);

    return lines;
  });

  getTotalTargets(): number {
    const monitoring: any = this.monitoring();
    const nodeTargets = monitoring?.targets?.nodeExporter?.length || 0;
    const jmxTargets = monitoring?.targets?.jmx?.length || 0;
    return nodeTargets + jmxTargets;
  }

  getStepClass(status: string | undefined): string {
    if (status === 'done' || status === 'success') return 'status-success';
    if (status === 'running' || status === 'deploying' || status === 'provisioning') return 'status-warning';
    if (status === 'error') return 'status-error';
    return 'status-neutral';
  }

  getLogClass(level: string | undefined): string {
    if (level === 'error') return 'log-error';
    if (level === 'warning') return 'log-warning';
    if (level === 'success') return 'log-success';
    return 'log-info';
  }

  loadPageData(): void {
    const clusterId = this.clusterId();

    this.isLoading = true;
    this.actionError = '';
    this.actionMessage = '';

    this.api.getPageData(clusterId || undefined).subscribe({
      next: (response: AdvancedMonitoringPageData) => {
        try {
          this.data.set(response);

          const monitoring: any = response?.monitoring;
          const ui: any = (response as any)?.uiState;
          const vmExists = !!ui?.vmExists;

          // On ne remplit le formulaire avec les données monitoring
          // que si la VM existe vraiment.
          if (monitoring && vmExists) {
            this.monitoringVm = {
              name: monitoring.monitoringVm?.name || 'monitoring',
              hostname: monitoring.monitoringVm?.hostname || 'monitoring',
              ip: monitoring.monitoringVm?.ip || monitoring.monitoringVm?.privateIp || '192.168.56.50',
              cpu: monitoring.monitoringVm?.cpu || 2,
              ramGb: monitoring.monitoringVm?.ramGb || 2,
              diskGb: monitoring.monitoringVm?.diskGb || 20,
              osProfile: monitoring.monitoringVm?.osProfile || 'ubuntu-server',
              box: monitoring.monitoringVm?.box || 'ubuntu/jammy64',
              networkMode: monitoring.monitoringVm?.networkMode || response?.clusterInfo?.networkMode || 'nat-private'
            };
          } else {
            // Pas de VM monitoring réelle -> valeurs de formulaire par défaut propres
            this.monitoringVm = {
              name: 'monitoring',
              hostname: 'monitoring',
              ip: '192.168.56.50',
              cpu: 2,
              ramGb: 2,
              diskGb: 20,
              osProfile: 'ubuntu-server',
              box: 'ubuntu/jammy64',
              networkMode: response?.clusterInfo?.networkMode || 'nat-private'
            };
          }

          if (monitoring) {
            this.optionalStack = {
              jmxExporter: monitoring.stack?.jmxExporter ?? true,
              alertmanager: monitoring.stack?.alertmanager ?? true
            };

            this.alerting = {
              enabled: monitoring.alerting?.enabled ?? true,
              slackEnabled: monitoring.alerting?.slackEnabled ?? false,
              slackWebhook: monitoring.alerting?.slackWebhook || '',
              slackChannel: monitoring.alerting?.slackChannel || '#cluster-alerts',
              emailEnabled: monitoring.alerting?.emailEnabled ?? false,
              smtpHost: monitoring.alerting?.smtpHost || '',
              smtpPort: monitoring.alerting?.smtpPort || 587,
              emailFrom: monitoring.alerting?.emailFrom || '',
              emailTo: monitoring.alerting?.emailTo || ''
            };

            this.prometheusConfig = {
              scrapeInterval: monitoring.prometheus?.scrapeInterval || '15s',
              evaluationInterval: monitoring.prometheus?.evaluationInterval || '15s',
              retentionTime: monitoring.prometheus?.retentionTime || '5d'
            };
          }
        } catch (e) {
          console.error('Mapping advanced monitoring error', e);
          this.actionError = 'Les données du monitoring avancé sont incomplètes.';
        } finally {
          this.isLoading = false;
        }
      },
      error: (error: any) => {
        console.error('Advanced monitoring load error', error);
        this.actionError =
          error?.error?.message ||
          'Impossible de charger les données du monitoring avancé.';
        this.isLoading = false;
      }
    });
  }

  private syncResponseData(response: any): void {
    if (!response) return;

    const current = this.data();
    if (!current) return;

    this.data.set({
      ...current,
      ...(response.clusterId ? { clusterId: response.clusterId } : {}),
      ...(response.monitoring ? { monitoring: response.monitoring } : {}),
      ...(response.uiState ? { uiState: response.uiState } : {}),
      ...(response.logs ? { logs: response.logs } : {}),
      ...(response.steps ? { steps: response.steps } : {})
    } as any);
  }

  deployMonitoring(): void {
    const clusterId = this.clusterId();

    this.actionLoading = 'deploy';
    this.actionError = '';
    this.actionMessage = '';

    const payload = {
      monitoringVm: this.monitoringVm,
      stack: {
        prometheus: true,
        grafana: true,
        nodeExporter: true,
        jmxExporter: this.optionalStack.jmxExporter,
        alertmanager: this.optionalStack.alertmanager
      },
      alerting: this.alerting,
      prometheus: this.prometheusConfig
    };

    this.api.deployMonitoring(payload, clusterId || undefined).subscribe({
      next: (response: AdvancedMonitoringActionResponse) => {
        this.syncResponseData(response as any);
        this.actionMessage = response.message || 'Déploiement monitoring lancé.';
        this.actionLoading = '';
        this.loadPageData();
      },
      error: (error: any) => {
        console.error('Deploy monitoring error', error);
        this.syncResponseData(error?.error);
        this.actionError =
          error?.error?.message || 'Impossible de déployer le monitoring.';
        this.actionLoading = '';
      }
    });
  }

  redeployMonitoring(): void {
    const clusterId = this.clusterId();

    this.actionLoading = 'redeploy';
    this.actionError = '';
    this.actionMessage = '';

    this.api.redeployMonitoring(clusterId || undefined).subscribe({
      next: (response: AdvancedMonitoringActionResponse) => {
        this.syncResponseData(response as any);
        this.actionMessage = response.message || 'Redéploiement monitoring lancé.';
        this.actionLoading = '';
        this.loadPageData();
      },
      error: (error: any) => {
        console.error('Redeploy monitoring error', error);
        this.syncResponseData(error?.error);
        this.actionError =
          error?.error?.message || 'Impossible de redéployer le monitoring.';
        this.actionLoading = '';
      }
    });
  }

  startMonitoringVm(): void {
    const clusterId = this.clusterId();

    this.actionLoading = 'start';
    this.actionError = '';
    this.actionMessage = '';

    this.api.startMonitoringVm(clusterId || undefined).subscribe({
      next: (response: AdvancedMonitoringActionResponse) => {
        this.syncResponseData(response as any);
        this.actionMessage = response.message || 'VM monitoring démarrée.';
        this.actionLoading = '';
        this.loadPageData();
      },
      error: (error: any) => {
        console.error('Start monitoring VM error', error);
        this.syncResponseData(error?.error);
        this.actionError =
          error?.error?.message || 'Impossible de démarrer la VM monitoring.';
        this.actionLoading = '';
      }
    });
  }

  stopMonitoringVm(): void {
    const clusterId = this.clusterId();

    this.actionLoading = 'stop';
    this.actionError = '';
    this.actionMessage = '';

    this.api.stopMonitoringVm(clusterId || undefined).subscribe({
      next: (response: AdvancedMonitoringActionResponse) => {
        this.syncResponseData(response as any);
        this.actionMessage = response.message || 'VM monitoring arrêtée.';
        this.actionLoading = '';
        this.loadPageData();
      },
      error: (error: any) => {
        console.error('Stop monitoring VM error', error);
        this.syncResponseData(error?.error);
        this.actionError =
          error?.error?.message || 'Impossible d’arrêter la VM monitoring.';
        this.actionLoading = '';
      }
    });
  }

  openUrl(url: string): void {
    if (!url) return;
    window.open(url, '_blank');
  }

  copyText(value: string): void {
    if (!value) return;
    navigator.clipboard?.writeText(value);
  }
}