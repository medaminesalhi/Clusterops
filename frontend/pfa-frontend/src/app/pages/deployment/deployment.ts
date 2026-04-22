import { Component, OnDestroy, OnInit, computed, signal } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';

import { InfrastructureSessionService } from '../../core/services/infrastructure-session.service';
import {
  ServicesSessionService,
  SparkMode,
  KafkaMode,
  ServiceRole
} from '../../core/services/services-session.service';
import { SshSessionService } from '../../core/services/ssh-session.service';
import {
  DeploymentApiService,
  BackendComponent,
  BackendStep,
  DeploymentLogsResponse,
  DeploymentStatusResponse,
  StartDeploymentResponse
} from '../../core/services/deployment-api.service';
import {
  DeploymentSessionService,
  StoredDeploymentSession
} from '../../core/services/deployment-session.service';

type DeploymentStatus = 'idle' | 'running' | 'success' | 'error';
type StepStatus = 'pending' | 'running' | 'success' | 'error';

interface DeploymentStep {
  id: number;
  key: string;
  title: string;
  description: string;
  status: StepStatus;
  details: string;
}

interface ComponentStatus {
  label: string;
  status: StepStatus;
  value: string;
}

@Component({
  selector: 'app-deployment',
  standalone: true,
  imports: [CommonModule, RouterLink, DatePipe],
  templateUrl: './deployment.html',
  styleUrl: './deployment.css'
})
export class DeploymentComponent implements OnInit, OnDestroy {
  clusterName = '';
  hadoopMode = 'standard';
  sparkMode: SparkMode = 'standalone';
  kafkaMode: KafkaMode = 'combined';

  vmCount = 0;
  vmNames: string[] = [];

  hadoopEnabled = false;
  sparkEnabled = false;
  kafkaEnabled = false;

  deploymentId = signal<string | null>(null);
  currentClusterId: string | null = null;
  deploymentStatus = signal<DeploymentStatus>('idle');
  startedAt = signal<Date | null>(null);
  endedAt = signal<Date | null>(null);

  terminalOutput = signal('');
  finalMessage = signal('');
  finalError = signal('');

  private statusIntervalId: number | null = null;
  private logsIntervalId: number | null = null;
  private renderedLogCount = 0;

  steps = signal<DeploymentStep[]>([]);
  components = signal<ComponentStatus[]>([]);

  readonly sparkModeLabel = computed(() => {
    if (this.sparkMode === 'standalone') return 'Spark Standalone';
    if (this.sparkMode === 'yarn') return 'Spark on YARN';
    return 'Spark on Hadoop HA';
  });

  readonly kafkaModeLabel = computed(() => {
    return this.kafkaMode === 'combined' ? 'Kafka combiné' : 'Kafka séparé';
  });

  readonly servicesLabel = computed(() => {
    const labels: string[] = [];

    if (this.hadoopEnabled) {
      labels.push(this.hadoopMode === 'ha' ? 'Hadoop HA' : 'Hadoop Standard');
    }

    if (this.sparkEnabled) {
      labels.push(this.sparkModeLabel());
    }

    if (this.kafkaEnabled) {
      labels.push(this.kafkaModeLabel());
    }

    return labels.join(' + ') || 'Non défini';
  });

  readonly progressPercent = computed(() => {
    const steps = this.steps();
    if (!steps.length) return 0;
    const done = steps.filter(step => step.status === 'success').length;
    return Math.round((done / steps.length) * 100);
  });

  readonly currentStep = computed(() => {
    return this.steps().find(step => step.status === 'running') || null;
  });

  readonly successCount = computed(() => {
    return this.steps().filter(step => step.status === 'success').length;
  });

  readonly errorCount = computed(() => {
    return this.steps().filter(step => step.status === 'error').length;
  });

  constructor(
    private infrastructureSession: InfrastructureSessionService,
    private servicesSession: ServicesSessionService,
    private sshSession: SshSessionService,
    private deploymentApi: DeploymentApiService,
    private deploymentSession: DeploymentSessionService
  ) {}

  ngOnInit(): void {
    const infra = this.infrastructureSession.load();
    const services = this.servicesSession.load();
    const storedDeployment = this.deploymentSession.load();

    if (infra) {
      this.clusterName = infra.clusterName;
      this.vmCount = infra.vms.length;
      this.vmNames = infra.vms.map(vm => vm.name);
    }

    if (services) {
      this.hadoopMode = services.hadoopMode;
      this.sparkMode = services.sparkMode;
      this.kafkaMode = services.kafkaMode ?? 'combined';

      const allRoles = services.assignments.flatMap(item => item.roles);

      this.hadoopEnabled = allRoles.some(role => this.isHadoopRole(role));

      this.sparkEnabled =
        services.sparkMode === 'yarn' ||
        services.sparkMode === 'ha' ||
        allRoles.includes('spark-master') ||
        allRoles.includes('spark-worker');

      this.kafkaEnabled = allRoles.some(role => this.isKafkaRole(role));
    }

    this.resetUiModel();
    this.appendLog('INFO', 'Console de déploiement prête.');

    if (storedDeployment?.deploymentId && storedDeployment.status === 'running') {
      this.restoreDeploymentSession(storedDeployment);
      this.appendLog(
        'INFO',
        `Reprise du suivi du déploiement ${storedDeployment.deploymentId}...`
      );
      this.startPolling(storedDeployment.deploymentId);
    } else {
      this.appendLog('INFO', 'En attente du lancement du déploiement.');
    }
  }

  ngOnDestroy(): void {
    this.clearPolling();
  }

  startDeployment(): void {
    if (this.deploymentStatus() === 'running') {
      return;
    }

    const ssh = this.sshSession.load();
    const infrastructure = this.infrastructureSession.load();
    const services = this.servicesSession.load();

    if (!ssh || !infrastructure || !services) {
      this.deploymentStatus.set('error');
      this.finalError.set(
        'Données de session incomplètes. Vérifiez SSH, infrastructure et services.'
      );
      this.appendLog('ERROR', 'Impossible de lancer le déploiement : données manquantes.');
      return;
    }

    this.resetDeploymentState(true);

    this.deploymentStatus.set('running');
    this.startedAt.set(new Date());
    this.endedAt.set(null);
    this.finalMessage.set('');
    this.finalError.set('');
    this.renderedLogCount = 0;

    this.appendLog(
      'INFO',
      `Initialisation du déploiement du cluster ${this.clusterName || 'non défini'}...`
    );
    this.appendLog('INFO', `Services ciblés: ${this.servicesLabel()}`);

    if (this.hadoopEnabled) {
      this.appendLog(
        'INFO',
        `Mode Hadoop: ${this.hadoopMode === 'ha' ? 'HA' : 'Standard'}`
      );
    }

    if (this.sparkEnabled) {
      this.appendLog('INFO', `Mode Spark: ${this.sparkModeLabel()}`);
    }

    if (this.kafkaEnabled) {
      this.appendLog('INFO', `Mode Kafka: ${this.kafkaModeLabel()}`);
    }

    this.appendLog('INFO', `VM ciblées: ${this.vmNames.join(', ') || 'Aucune'}`);
    this.appendLog('INFO', 'Appel du backend de déploiement...');

    const payload = this.buildDeploymentPayload(ssh, infrastructure, services);

    this.deploymentApi.startDeployment(payload).subscribe({
      next: (response: StartDeploymentResponse) => {
        if (!response?.success || !response.deploymentId) {
          this.deploymentStatus.set('error');
          this.finalError.set('Réponse invalide du backend lors du démarrage.');
          this.appendLog('ERROR', 'Réponse backend invalide.');
          this.saveDeploymentSession();
          return;
        }

        this.deploymentId.set(response.deploymentId);
        this.currentClusterId = (response as any).clusterId || null;
        this.appendLog('SUCCESS', `Déploiement démarré. ID = ${response.deploymentId}`);
        this.saveDeploymentSession();
        this.startPolling(response.deploymentId);
      },
      error: (error: unknown) => {
        const typed = error as {
          error?: { message?: string; error?: string };
        };

        const message =
          typed?.error?.message ||
          typed?.error?.error ||
          'Erreur inconnue lors du démarrage du déploiement.';

        this.deploymentStatus.set('error');
        this.finalError.set(message);
        this.endedAt.set(new Date());
        this.appendLog('ERROR', message);
        this.saveDeploymentSession();
      }
    });
  }

  resetDeploymentState(keepLogs = false): void {
    this.clearPolling();
    this.resetUiModel();

    this.deploymentId.set(null);
    this.deploymentStatus.set('idle');
    this.startedAt.set(null);
    this.endedAt.set(null);
    this.finalMessage.set('');
    this.finalError.set('');
    this.renderedLogCount = 0;

    this.deploymentSession.clear();

    if (!keepLogs) {
      this.terminalOutput.set('');
      this.appendLog('INFO', 'État du déploiement réinitialisé.');
    }
  }

  clearTerminal(): void {
    this.terminalOutput.set('');
    this.appendLog('INFO', 'Terminal vidé.');
  }

  copyLogs(): void {
    navigator.clipboard.writeText(this.terminalOutput());
    this.appendLog('INFO', 'Logs copiés dans le presse-papiers.');
  }

  stepBadgeClass(status: StepStatus): string {
    return status;
  }

  componentBadgeClass(status: StepStatus): string {
    return status;
  }

  statusLabel(): string {
    switch (this.deploymentStatus()) {
      case 'running':
        return 'Déploiement en cours';
      case 'success':
        return 'Déploiement réussi';
      case 'error':
        return 'Déploiement échoué';
      default:
        return 'Prêt au lancement';
    }
  }

  statusClass(): string {
    return this.deploymentStatus();
  }

  private resetUiModel(): void {
    this.steps.set(this.buildInitialSteps());
    this.components.set(this.buildInitialComponents());
  }

  private buildInitialSteps(): DeploymentStep[] {
    return [
      {
        id: 1,
        key: 'prepare',
        title: 'Préparation du déploiement',
        description: 'Préparation du dossier distant et initialisation du workflow.',
        status: 'pending',
        details: 'En attente'
      },
      {
        id: 2,
        key: 'generate',
        title: 'Génération des fichiers',
        description: 'Génération du Vagrantfile et des artefacts de déploiement.',
        status: 'pending',
        details: 'En attente'
      },
      {
        id: 3,
        key: 'vagrant',
        title: 'Création des machines virtuelles',
        description: 'Création et démarrage des VM via Vagrant.',
        status: 'pending',
        details: 'En attente'
      },
      {
        id: 4,
        key: 'bootstrap_master_ansible',
        title: 'Bootstrap Ansible dans master',
        description: 'Préparation de master comme nœud de contrôle Ansible.',
        status: 'pending',
        details: 'En attente'
      },
      {
        id: 5,
        key: 'ansible_deploy',
        title: 'Déploiement Ansible depuis master',
        description: this.buildDeployDescription(),
        status: 'pending',
        details: 'En attente'
      },
      {
        id: 6,
        key: 'verify',
        title: 'Vérification finale',
        description: 'Contrôle final du cluster.',
        status: 'pending',
        details: 'En attente'
      }
    ];
  }

  private buildInitialComponents(): ComponentStatus[] {
    const items: ComponentStatus[] = [
      { label: 'Configuration', status: 'pending', value: 'En attente' },
      { label: 'Vagrantfile', status: 'pending', value: 'Non généré' },
      { label: 'Machines virtuelles', status: 'pending', value: 'Non créées' },
      { label: 'Ansible dans master', status: 'pending', value: 'Non préparé' },
      { label: 'Inventory Ansible', status: 'pending', value: 'Non généré' },
      { label: 'Variables Ansible', status: 'pending', value: 'Non générées' },
      { label: 'Java', status: 'pending', value: 'Non installé' }
    ];

    if (this.hadoopEnabled) {
      items.push(
        { label: 'Hadoop', status: 'pending', value: 'Non installé' },
        { label: 'HDFS', status: 'pending', value: 'Non démarré' },
        { label: 'YARN', status: 'pending', value: 'Non démarré' }
      );
    }

    if (this.sparkEnabled) {
      items.push({ label: 'Spark', status: 'pending', value: 'Non installé' });

      if (this.sparkMode === 'standalone') {
        items.push(
          { label: 'Spark Master', status: 'pending', value: 'Non démarré' },
          { label: 'Spark Workers', status: 'pending', value: 'Non démarrés' }
        );
      } else if (this.sparkMode === 'yarn') {
        items.push({ label: 'Spark on YARN', status: 'pending', value: 'Non configuré' });
      } else {
        items.push({ label: 'Spark on Hadoop HA', status: 'pending', value: 'Non configuré' });
      }
    }

    if (this.kafkaEnabled) {
      items.push({ label: 'Kafka', status: 'pending', value: 'Non installé' });

      if (this.kafkaMode === 'combined') {
        items.push({ label: 'Kafka Nodes', status: 'pending', value: 'Non démarrés' });
      } else {
        items.push(
          { label: 'Kafka Brokers', status: 'pending', value: 'Non démarrés' },
          { label: 'Kafka Controllers', status: 'pending', value: 'Non démarrés' }
        );
      }
    }

    return items;
  }

  private buildDeployDescription(): string {
    const parts: string[] = [];

    if (this.hadoopEnabled) {
      parts.push(
        this.hadoopMode === 'ha'
          ? 'Hadoop HA'
          : 'Hadoop'
      );
    }

    if (this.sparkEnabled) {
      if (this.sparkMode === 'standalone') {
        parts.push('Spark Standalone');
      } else if (this.sparkMode === 'yarn') {
        parts.push('Spark on YARN');
      } else {
        parts.push('Spark sur Hadoop HA');
      }
    }

    if (this.kafkaEnabled) {
      parts.push(this.kafkaMode === 'combined' ? 'Kafka combiné' : 'Kafka séparé');
    }

    if (!parts.length) {
      return 'Installation et configuration des services du cluster.';
    }

    return `Installation, configuration et activation de ${parts.join(', ')}.`;
  }

  private startPolling(deploymentId: string): void {
    this.clearPolling();
    this.fetchStatus(deploymentId);
    this.fetchLogs(deploymentId);

    this.statusIntervalId = window.setInterval(() => {
      this.fetchStatus(deploymentId);
    }, 2000);

    this.logsIntervalId = window.setInterval(() => {
      this.fetchLogs(deploymentId);
    }, 1500);
  }

  private clearPolling(): void {
    if (this.statusIntervalId !== null) {
      window.clearInterval(this.statusIntervalId);
      this.statusIntervalId = null;
    }

    if (this.logsIntervalId !== null) {
      window.clearInterval(this.logsIntervalId);
      this.logsIntervalId = null;
    }
  }

  private fetchStatus(deploymentId: string): void {
    this.deploymentApi.getDeploymentStatus(deploymentId).subscribe({
      next: (response: DeploymentStatusResponse) => {
        if (!response?.success || !response.data) {
          return;
        }

        const data = response.data;

        if (data.startedAt) {
          this.startedAt.set(new Date(data.startedAt));
        }

        if (data.finishedAt) {
          this.endedAt.set(new Date(data.finishedAt));
        }

        this.deploymentId.set(data.deploymentId);
        this.mapBackendStatusToUi(data.status, data.error);
        this.applyBackendSteps(data.steps, data.currentStep);
        this.applyBackendComponents(data.components);

        if (data.status === 'success') {
          this.finalMessage.set('Déploiement terminé avec succès.');
          this.appendLog('SUCCESS', 'Le backend indique que le déploiement est terminé.');
          this.saveDeploymentSession();
          this.clearPolling();
        }

        if (data.status === 'error') {
          this.finalError.set(data.error || 'Le déploiement a échoué.');
          this.appendLog('ERROR', data.error || 'Le backend a signalé une erreur de déploiement.');
          this.saveDeploymentSession();
          this.clearPolling();
        }

        if (data.status === 'pending' || data.status === 'running') {
          this.saveDeploymentSession();
        }
      },
      error: () => {
        this.appendLog('ERROR', 'Impossible de récupérer le statut du déploiement.');
      }
    });
  }

  private fetchLogs(deploymentId: string): void {
    this.deploymentApi.getDeploymentLogs(deploymentId).subscribe({
      next: (response: DeploymentLogsResponse) => {
        if (!response?.success || !Array.isArray(response.data)) {
          return;
        }

        const newLogs = response.data.slice(this.renderedLogCount);

        newLogs.forEach((log: { timestamp: string; level: string; message: string }) => {
          this.appendBackendLog(log.timestamp, log.level, log.message);
        });

        this.renderedLogCount = response.data.length;
      },
      error: () => {
        this.appendLog('ERROR', 'Impossible de récupérer les logs du déploiement.');
      }
    });
  }

  private applyBackendSteps(backendSteps: BackendStep[], currentStepLabel: string): void {
    const mapped = this.steps().map(localStep => {
      const found = backendSteps.find(step => step.key === localStep.key);

      if (!found) {
        return localStep;
      }

      const mappedStatus = this.mapStepStatus(found.status);

      return {
        ...localStep,
        status: mappedStatus,
        details:
          mappedStatus === 'running'
            ? 'Exécution en cours'
            : mappedStatus === 'success'
              ? 'Terminée'
              : mappedStatus === 'error'
                ? 'Échec'
                : 'En attente'
      };
    });

    this.steps.set(mapped);

    if (currentStepLabel) {
      this.steps.update(list =>
        list.map(step => {
          if (step.status === 'running') {
            return {
              ...step,
              details: currentStepLabel
            };
          }
          return step;
        })
      );
    }
  }

  private applyBackendComponents(backendComponents: BackendComponent[]): void {
    this.components.update(list =>
      list.map(component => {
        const found = backendComponents.find(item => item.name === component.label);

        if (!found) {
          return component;
        }

        return {
          ...component,
          status: this.mapComponentStatus(found.status),
          value: this.mapComponentValue(component.label, found.status)
        };
      })
    );
  }

  private mapBackendStatusToUi(
    backendStatus: 'pending' | 'running' | 'success' | 'error',
    error: string | null
  ): void {
    if (backendStatus === 'pending' || backendStatus === 'running') {
      this.deploymentStatus.set('running');
      return;
    }

    if (backendStatus === 'success') {
      this.deploymentStatus.set('success');
      return;
    }

    this.deploymentStatus.set('error');
    if (error) {
      this.finalError.set(error);
    }
  }

  private mapStepStatus(status: 'pending' | 'running' | 'done' | 'error'): StepStatus {
    switch (status) {
      case 'done':
        return 'success';
      case 'running':
        return 'running';
      case 'error':
        return 'error';
      default:
        return 'pending';
    }
  }

  private mapComponentStatus(status: string): StepStatus {
    switch (status) {
      case 'ready':
      case 'installed':
      case 'configured':
      case 'running':
        return 'success';
      case 'processing':
        return 'running';
      case 'error':
        return 'error';
      default:
        return 'pending';
    }
  }

  private mapComponentValue(label: string, status: string): string {
    const valuesByLabel: Record<string, Record<string, string>> = {
      'Configuration': {
        pending: 'En attente',
        processing: 'Préparation...',
        ready: 'Prête',
        error: 'Erreur'
      },
      'Vagrantfile': {
        pending: 'Non généré',
        processing: 'Génération...',
        ready: 'Généré',
        error: 'Erreur'
      },
      'Machines virtuelles': {
        pending: 'Non créées',
        processing: 'Création...',
        ready: 'Créées',
        error: 'Erreur'
      },
      'Ansible dans master': {
        pending: 'Non préparé',
        processing: 'Bootstrap...',
        ready: 'Prêt',
        error: 'Erreur'
      },
      'Inventory Ansible': {
        pending: 'Non généré',
        processing: 'Génération...',
        ready: 'Généré',
        error: 'Erreur'
      },
      'Variables Ansible': {
        pending: 'Non générées',
        processing: 'Génération...',
        ready: 'Générées',
        error: 'Erreur'
      },
      'Java': {
        pending: 'Non installé',
        processing: 'Installation...',
        installed: 'Installé',
        error: 'Erreur'
      },
      'Hadoop': {
        pending: 'Non installé',
        processing: 'Installation...',
        installed: 'Installé',
        configured: 'Configuré',
        running: 'Démarré',
        error: 'Erreur'
      },
      'HDFS': {
        pending: 'Non démarré',
        processing: 'Activation...',
        running: 'Démarré',
        error: 'Erreur'
      },
      'YARN': {
        pending: 'Non démarré',
        processing: 'Activation...',
        running: 'Démarré',
        error: 'Erreur'
      },
      'Spark': {
        pending: 'Non installé',
        processing: 'Installation...',
        installed: 'Installé',
        configured: 'Configuré',
        running: 'Actif',
        error: 'Erreur'
      },
      'Spark Master': {
        pending: 'Non démarré',
        processing: 'Activation...',
        running: 'Démarré',
        error: 'Erreur'
      },
      'Spark Workers': {
        pending: 'Non démarrés',
        processing: 'Activation...',
        running: 'Démarrés',
        error: 'Erreur'
      },
      'Spark on YARN': {
        pending: 'Non configuré',
        processing: 'Configuration...',
        configured: 'Configuré',
        running: 'Actif',
        error: 'Erreur'
      },
      'Spark on Hadoop HA': {
        pending: 'Non configuré',
        processing: 'Configuration...',
        configured: 'Configuré',
        running: 'Actif',
        error: 'Erreur'
      },
      'Kafka': {
        pending: 'Non installé',
        processing: 'Installation...',
        installed: 'Installé',
        configured: 'Configuré',
        running: 'Actif',
        error: 'Erreur'
      },
      'Kafka Nodes': {
        pending: 'Non démarrés',
        processing: 'Activation...',
        running: 'Démarrés',
        configured: 'Configurés',
        error: 'Erreur'
      },
      'Kafka Brokers': {
        pending: 'Non démarrés',
        processing: 'Activation...',
        running: 'Démarrés',
        configured: 'Configurés',
        error: 'Erreur'
      },
      'Kafka Controllers': {
        pending: 'Non démarrés',
        processing: 'Activation...',
        running: 'Démarrés',
        configured: 'Configurés',
        error: 'Erreur'
      }
    };

    return valuesByLabel[label]?.[status] || status;
  }

  private appendLog(type: string, message: string): void {
    const time = new Date().toLocaleTimeString();
    const line = `[${time}] ${type.padEnd(7, ' ')} ${message}\n`;
    this.terminalOutput.update(prev => prev + line);
  }

  private appendBackendLog(timestamp: string, level: string, message: string): void {
    const time = timestamp
      ? new Date(timestamp).toLocaleTimeString()
      : new Date().toLocaleTimeString();
    const normalizedLevel = this.normalizeLogLevel(level);
    const line = `[${time}] ${normalizedLevel.padEnd(7, ' ')} ${message}\n`;
    this.terminalOutput.update(prev => prev + line);
  }

  private normalizeLogLevel(level: string): string {
    const normalized = (level || '').toUpperCase();

    if (normalized === 'ERROR') return 'ERROR';
    if (normalized === 'INFO') return 'INFO';
    if (normalized === 'SUCCESS') return 'SUCCESS';
    if (normalized === 'WARNING') return 'WARN';

    return 'INFO';
  }

  private buildDeploymentPayload(
    ssh: {
      ip: string;
      user: string;
      password: string;
    },
    infrastructure: {
      clusterName: string;
      networkMode: string;
      osProfile: string;
      box: string;
      privateNetworkPrefix?: string;
      vms: Array<{
        id: number;
        name: string;
        cpu: number;
        ram: number;
        disk: number;
        privateIp: string;
      }>;
    },
    services: {
      hadoopMode: string;
      sparkMode: SparkMode;
      kafkaMode?: KafkaMode;
      assignments: Array<{
        vmName: string;
        roles: ServiceRole[];
      }>;
    }
  ) {
    return {
      ssh: {
        ip: ssh.ip,
        user: ssh.user,
        password: ssh.password
      },
      infrastructure: {
        clusterName: infrastructure.clusterName,
        networkMode:
          infrastructure.networkMode === 'nat-private'
            ? 'private_network'
            : infrastructure.networkMode,
        osProfile: infrastructure.osProfile,
        box: infrastructure.box,
        privateNetworkPrefix: infrastructure.privateNetworkPrefix,
        vms: (infrastructure.vms || []).map(vm => ({
          id: vm.id,
          name: vm.name,
          hostname: vm.name,
          cpu: vm.cpu,
          ram: vm.ram,
          disk: vm.disk,
          ipAddress: vm.privateIp
        }))
      },
      services: {
        ...services,
        kafkaMode: services.kafkaMode ?? 'combined',
        platforms: {
          hadoop: this.hadoopEnabled,
          spark: this.sparkEnabled,
          kafka: this.kafkaEnabled
        }
      }
    };
  }

  private saveDeploymentSession(): void {
    const data: StoredDeploymentSession = {
      deploymentId: this.deploymentId(),
      status: this.deploymentStatus(),
      startedAt: this.startedAt()?.toISOString() ?? null,
      endedAt: this.endedAt()?.toISOString() ?? null,
      finalMessage: this.finalMessage(),
      finalError: this.finalError(),
      sparkMode: this.sparkMode,
      kafkaMode: this.kafkaMode
    };

    this.deploymentSession.save(data);
  }

  private restoreDeploymentSession(session: StoredDeploymentSession): void {
    this.deploymentId.set(session.deploymentId);
    this.deploymentStatus.set(session.status);
    this.startedAt.set(session.startedAt ? new Date(session.startedAt) : null);
    this.endedAt.set(session.endedAt ? new Date(session.endedAt) : null);
    this.finalMessage.set(session.finalMessage || '');
    this.finalError.set(session.finalError || '');
    if (session.sparkMode) {
      this.sparkMode = session.sparkMode;
    }
    if (session.kafkaMode) {
      this.kafkaMode = session.kafkaMode;
    }
  }

  private isHadoopRole(role: ServiceRole): boolean {
    return [
      'namenode',
      'active-namenode',
      'standby-namenode',
      'journalnode',
      'datanode',
      'resourcemanager',
      'nodemanager'
    ].includes(role);
  }

  private isKafkaRole(role: ServiceRole): boolean {
    return [
      'kafka-node',
      'kafka-broker',
      'kafka-controller'
    ].includes(role);
  }
}