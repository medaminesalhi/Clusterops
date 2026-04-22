import { Component, OnInit, computed, signal } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { SshSessionService } from '../../core/services/ssh-session.service';
import { HostSessionService } from '../../core/services/host-session.service';
import {
  InfrastructureSessionService,
  InfrastructureDraft,
  VmDraft
} from '../../core/services/infrastructure-session.service';
import {
  ServicesSessionService,
  ServicesDraft,
  HadoopServiceRole,
  SparkMode,
  KafkaMode,
  KafkaServiceRole,
  ServiceRole
} from '../../core/services/services-session.service';
import {
  ValidationService,
  ValidationResponse
} from '../../core/services/validation_service';

type ValidationLevel = 'ok' | 'warning' | 'error';

interface ValidationItem {
  label: string;
  level: ValidationLevel;
  message: string;
  route?: string;
}

interface ServiceVmCard {
  id: number;
  name: string;
  privateIp: string;
  roles: string[];
  isMaster: boolean;
}

@Component({
  selector: 'app-validation',
  standalone: true,
  imports: [CommonModule, RouterLink, DatePipe],
  templateUrl: './validation.html',
  styleUrl: './validation.css'
})
export class ValidationComponent implements OnInit {
  sshData = signal<ReturnType<SshSessionService['load']> | null>(null);
  hostData = signal<ReturnType<HostSessionService['load']> | null>(null);
  infraData = signal<InfrastructureDraft | null>(null);
  servicesData = signal<ServicesDraft | null>(null);

  loading = signal(false);
  backendResponse = signal<ValidationResponse | null>(null);
  backendErrors = signal<string[]>([]);
  backendWarnings = signal<string[]>([]);

  readonly infrastructureTotals = computed(() => {
    const infra = this.infraData();
    if (!infra) {
      return {
        vmCount: 0,
        totalCpu: 0,
        totalRamMb: 0,
        totalRamGb: 0,
        totalDiskGb: 0
      };
    }

    const totalCpu = infra.vms.reduce((sum, vm) => sum + Number(vm.cpu || 0), 0);
    const totalRamMb = infra.vms.reduce((sum, vm) => sum + Number(vm.ram || 0), 0);
    const totalDiskGb = infra.vms.reduce((sum, vm) => sum + Number(vm.disk || 0), 0);

    return {
      vmCount: infra.vms.length,
      totalCpu,
      totalRamMb,
      totalRamGb: +(totalRamMb / 1024).toFixed(2),
      totalDiskGb
    };
  });

  readonly platformsSummary = computed(() => {
    const services = this.servicesData();
    if (!services) {
      return {
        hadoopEnabled: false,
        sparkEnabled: false,
        kafkaEnabled: false,
        sparkMode: 'standalone' as SparkMode,
        kafkaMode: 'combined' as KafkaMode
      };
    }

    const allRoles = services.assignments.flatMap(a => a.roles);

    const sparkEnabled =
      services.sparkMode === 'yarn' ||
      services.sparkMode === 'ha' ||
      allRoles.includes('spark-master') ||
      allRoles.includes('spark-worker');

    const hadoopEnabled = allRoles.some(role =>
      [
        'namenode',
        'active-namenode',
        'standby-namenode',
        'journalnode',
        'datanode',
        'resourcemanager',
        'nodemanager'
      ].includes(role)
    );

    const kafkaEnabled = allRoles.some(role =>
      [
        'kafka-node',
        'kafka-broker',
        'kafka-controller'
      ].includes(role)
    );

    return {
      hadoopEnabled,
      sparkEnabled,
      kafkaEnabled,
      sparkMode: services.sparkMode,
      kafkaMode: services.kafkaMode ?? 'combined'
    };
  });

  readonly hadoopSummary = computed(() => {
    const services = this.servicesData();

    if (!services) {
      return {
        mode: 'standard',
        namenodes: [] as string[],
        datanodes: [] as string[],
        journalnodes: [] as string[],
        resourcemanagers: [] as string[],
        nodemanagers: [] as string[]
      };
    }

    const getNamesByRole = (role: HadoopServiceRole) =>
      services.assignments
        .filter(item => item.roles.includes(role))
        .map(item => item.vmName);

    if (services.hadoopMode === 'ha') {
      return {
        mode: services.hadoopMode,
        namenodes: [
          ...getNamesByRole('active-namenode'),
          ...getNamesByRole('standby-namenode')
        ],
        datanodes: getNamesByRole('datanode'),
        journalnodes: getNamesByRole('journalnode'),
        resourcemanagers: getNamesByRole('resourcemanager'),
        nodemanagers: getNamesByRole('nodemanager')
      };
    }

    return {
      mode: services.hadoopMode,
      namenodes: getNamesByRole('namenode'),
      datanodes: getNamesByRole('datanode'),
      journalnodes: [],
      resourcemanagers: getNamesByRole('resourcemanager'),
      nodemanagers: getNamesByRole('nodemanager')
    };
  });

  readonly sparkSummary = computed(() => {
    const services = this.servicesData();

    if (!services) {
      return {
        mode: 'standalone' as SparkMode,
        masters: [] as string[],
        workers: [] as string[],
        attachedVms: [] as string[]
      };
    }

    const attachedVms = this.infraData()?.vms.map(vm => vm.name) ?? [];

    if (services.sparkMode !== 'standalone') {
      return {
        mode: services.sparkMode,
        masters: [],
        workers: [],
        attachedVms
      };
    }

    return {
      mode: services.sparkMode,
      masters: services.assignments
        .filter(item => item.roles.includes('spark-master'))
        .map(item => item.vmName),
      workers: services.assignments
        .filter(item => item.roles.includes('spark-worker'))
        .map(item => item.vmName),
      attachedVms
    };
  });

  readonly kafkaSummary = computed(() => {
    const services = this.servicesData();

    if (!services) {
      return {
        mode: 'combined' as KafkaMode,
        nodes: [] as string[],
        brokers: [] as string[],
        controllers: [] as string[]
      };
    }

    return {
      mode: services.kafkaMode ?? 'combined',
      nodes: services.assignments
        .filter(item => item.roles.includes('kafka-node'))
        .map(item => item.vmName),
      brokers: services.assignments
        .filter(item => item.roles.includes('kafka-broker'))
        .map(item => item.vmName),
      controllers: services.assignments
        .filter(item => item.roles.includes('kafka-controller'))
        .map(item => item.vmName)
    };
  });

  readonly hadoopVmCards = computed(() => {
    const infra = this.infraData();
    const services = this.servicesData();

    if (!infra || !services) {
      return {
        masters: [] as ServiceVmCard[],
        workers: [] as ServiceVmCard[]
      };
    }

    const cards: ServiceVmCard[] = infra.vms.map((vm: VmDraft) => {
      const assignment = services.assignments.find(item => item.vmName === vm.name);

      const rawRoles = assignment?.roles || [];
      const roles = rawRoles
        .filter(role => this.isHadoopRole(role))
        .map(role => this.formatRole(role));

      const isMaster =
        services.hadoopMode === 'ha'
          ? rawRoles.includes('active-namenode') || rawRoles.includes('standby-namenode')
          : rawRoles.includes('namenode');

      return {
        id: vm.id,
        name: vm.name,
        privateIp: vm.privateIp,
        roles,
        isMaster
      };
    });

    return {
      masters: cards.filter(card => card.isMaster),
      workers: cards.filter(card => !card.isMaster && card.roles.length > 0)
    };
  });

  readonly sparkVmCards = computed(() => {
    const infra = this.infraData();
    const services = this.servicesData();

    if (!infra || !services || !this.platformsSummary().sparkEnabled) {
      return [] as ServiceVmCard[];
    }

    return infra.vms.map((vm: VmDraft) => {
      const assignment = services.assignments.find(item => item.vmName === vm.name);
      const rawRoles = assignment?.roles || [];

      let roles: string[] = [];

      if (services.sparkMode === 'standalone') {
        roles = rawRoles
          .filter(role => role === 'spark-master' || role === 'spark-worker')
          .map(role => this.formatRole(role));
      } else if (services.sparkMode === 'yarn') {
        roles = ['Spark on YARN'];
      } else {
        roles = ['Spark on Hadoop HA'];
      }

      const isMaster =
        services.sparkMode === 'standalone'
          ? rawRoles.includes('spark-master')
          : false;

      return {
        id: vm.id,
        name: vm.name,
        privateIp: vm.privateIp,
        roles,
        isMaster
      };
    });
  });

  readonly kafkaVmCards = computed(() => {
    const infra = this.infraData();
    const services = this.servicesData();

    if (!infra || !services || !this.platformsSummary().kafkaEnabled) {
      return [] as ServiceVmCard[];
    }

    return infra.vms
      .map((vm: VmDraft) => {
        const assignment = services.assignments.find(item => item.vmName === vm.name);
        const rawRoles = assignment?.roles || [];

        const roles = rawRoles
          .filter(role => this.isKafkaRole(role))
          .map(role => this.formatRole(role));

        return {
          id: vm.id,
          name: vm.name,
          privateIp: vm.privateIp,
          roles,
          isMaster: rawRoles.includes('kafka-controller')
        };
      })
      .filter(vm => vm.roles.length > 0);
  });

  readonly localValidationItems = computed<ValidationItem[]>(() => {
    const items: ValidationItem[] = [];

    const ssh = this.sshData();
    const host = this.hostData();
    const infra = this.infraData();
    const services = this.servicesData();
    const totals = this.infrastructureTotals();
    const platforms = this.platformsSummary();

    if (!ssh) {
      items.push({
        label: 'Connexion SSH',
        level: 'error',
        message: 'Aucune session SSH trouvée.',
        route: '/app/ssh'
      });
    } else if (ssh.lastStatus !== 'ok') {
      items.push({
        label: 'Connexion SSH',
        level: 'error',
        message: 'La connexion SSH n’est pas validée.',
        route: '/app/ssh'
      });
    } else {
      items.push({
        label: 'Connexion SSH',
        level: 'ok',
        message: `Connexion validée vers ${ssh.ip} avec l’utilisateur ${ssh.user}.`,
        route: '/app/ssh'
      });
    }

    if (!host) {
      items.push({
        label: 'Vérification hôte',
        level: 'error',
        message: 'Aucune vérification hôte disponible.',
        route: '/app/host-check'
      });
    } else if (host.status !== 'ok' && host.status !== 'warning') {
      items.push({
        label: 'Vérification hôte',
        level: 'error',
        message: 'La machine hôte n’a pas été validée.',
        route: '/app/host-check'
      });
    } else {
      items.push({
        label: 'Vérification hôte',
        level: host.status === 'warning' ? 'warning' : 'ok',
        message:
          host.status === 'warning'
            ? 'La machine hôte est partiellement valide avec avertissements.'
            : 'La machine hôte est validée.',
        route: '/app/host-check'
      });
    }

    if (!infra) {
      items.push({
        label: 'Infrastructure',
        level: 'error',
        message: 'Aucune configuration d’infrastructure trouvée.',
        route: '/app/infrastructure'
      });
    } else {
      items.push({
        label: 'Nombre de VM',
        level: totals.vmCount >= 2 ? 'ok' : 'error',
        message:
          totals.vmCount >= 2
            ? `${totals.vmCount} VM définies.`
            : 'Au minimum 2 VM sont requises.',
        route: '/app/infrastructure'
      });

      const hostCpu = host?.cpuCores ?? null;
      const hostRam = host?.ramFreeGb ?? null;
      const hostDisk = host?.diskFreeGb ?? null;

      items.push({
        label: 'Budget CPU',
        level:
          hostCpu === null
            ? 'warning'
            : totals.totalCpu > hostCpu
              ? 'error'
              : totals.totalCpu / hostCpu >= 0.85
                ? 'warning'
                : 'ok',
        message:
          hostCpu === null
            ? 'CPU hôte indisponible.'
            : `${totals.totalCpu} demandés / ${hostCpu} disponibles.`,
        route: '/app/infrastructure'
      });

      items.push({
        label: 'Budget RAM',
        level:
          hostRam === null
            ? 'warning'
            : totals.totalRamGb > hostRam
              ? 'error'
              : totals.totalRamGb / hostRam >= 0.85
                ? 'warning'
                : 'ok',
        message:
          hostRam === null
            ? 'RAM hôte indisponible.'
            : `${totals.totalRamGb} GB demandés / ${hostRam} GB libres.`,
        route: '/app/infrastructure'
      });

      items.push({
        label: 'Budget disque',
        level:
          hostDisk === null
            ? 'warning'
            : totals.totalDiskGb > hostDisk
              ? 'error'
              : totals.totalDiskGb / hostDisk >= 0.85
                ? 'warning'
                : 'ok',
        message:
          hostDisk === null
            ? 'Disque hôte indisponible.'
            : `${totals.totalDiskGb} GB demandés / ${hostDisk} GB libres.`,
        route: '/app/infrastructure'
      });

      const names = infra.vms.map(vm => vm.name.trim().toLowerCase()).filter(Boolean);
      const uniqueNames = new Set(names);
      items.push({
        label: 'Noms des VM',
        level: names.length === uniqueNames.size && names.length === infra.vms.length ? 'ok' : 'error',
        message:
          names.length === uniqueNames.size && names.length === infra.vms.length
            ? 'Tous les noms de VM sont uniques.'
            : 'Les noms des VM doivent être uniques et non vides.',
        route: '/app/infrastructure'
      });

      const ips = infra.vms.map(vm => vm.privateIp.trim()).filter(Boolean);
      const uniqueIps = new Set(ips);
      items.push({
        label: 'Adresses IP privées',
        level: ips.length === uniqueIps.size && ips.length === infra.vms.length ? 'ok' : 'error',
        message:
          ips.length === uniqueIps.size && ips.length === infra.vms.length
            ? 'Toutes les IP privées sont uniques.'
            : 'Les IP privées doivent être uniques et non vides.',
        route: '/app/infrastructure'
      });
    }

    if (!services) {
      items.push({
        label: 'Services',
        level: 'error',
        message: 'Aucune configuration de services trouvée.',
        route: '/app/services'
      });
    } else {
      if (!platforms.hadoopEnabled && !platforms.sparkEnabled && !platforms.kafkaEnabled) {
        items.push({
          label: 'Plateformes Big Data',
          level: 'error',
          message: 'Aucune plateforme Big Data n’est configurée.',
          route: '/app/services'
        });
      }

      if (platforms.hadoopEnabled) {
        if (services.hadoopMode === 'ha') {
          const activeCount = services.assignments.filter(a => a.roles.includes('active-namenode')).length;
          const standbyCount = services.assignments.filter(a => a.roles.includes('standby-namenode')).length;
          const journalCount = services.assignments.filter(a => a.roles.includes('journalnode')).length;
          const dataCount = services.assignments.filter(a => a.roles.includes('datanode')).length;
          const rmCount = services.assignments.filter(a => a.roles.includes('resourcemanager')).length;
          const nmCount = services.assignments.filter(a => a.roles.includes('nodemanager')).length;

          items.push({
            label: 'Hadoop HA - NameNodes',
            level: activeCount === 1 && standbyCount === 1 ? 'ok' : 'error',
            message:
              activeCount === 1 && standbyCount === 1
                ? 'Active et Standby NameNode définis.'
                : 'Le mode HA exige 1 Active NameNode et 1 Standby NameNode.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop HA - JournalNodes',
            level: journalCount >= 3 ? 'ok' : 'error',
            message:
              journalCount >= 3
                ? `${journalCount} JournalNode(s) définis.`
                : 'Au moins 3 JournalNodes sont requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop HA - DataNodes',
            level: dataCount >= 1 ? 'ok' : 'error',
            message:
              dataCount >= 1
                ? `${dataCount} DataNode(s) définis.`
                : 'Au moins 1 DataNode est requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop HA - ResourceManager',
            level: rmCount === 1 ? 'ok' : 'error',
            message:
              rmCount === 1
                ? 'ResourceManager correctement défini.'
                : 'Le mode HA V1 exige exactement 1 ResourceManager.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop HA - NodeManagers',
            level: nmCount >= 1 ? 'ok' : 'error',
            message:
              nmCount >= 1
                ? `${nmCount} NodeManager(s) définis.`
                : 'Au moins 1 NodeManager est requis.',
            route: '/app/services'
          });
        } else {
          const nnCount = services.assignments.filter(a => a.roles.includes('namenode')).length;
          const dataCount = services.assignments.filter(a => a.roles.includes('datanode')).length;
          const rmCount = services.assignments.filter(a => a.roles.includes('resourcemanager')).length;
          const nmCount = services.assignments.filter(a => a.roles.includes('nodemanager')).length;

          items.push({
            label: 'Hadoop Standard - NameNode',
            level: nnCount === 1 ? 'ok' : 'error',
            message:
              nnCount === 1
                ? 'NameNode correctement défini.'
                : 'Le mode standard exige exactement 1 NameNode.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop Standard - DataNodes',
            level: dataCount >= 1 ? 'ok' : 'error',
            message:
              dataCount >= 1
                ? `${dataCount} DataNode(s) définis.`
                : 'Au moins 1 DataNode est requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop Standard - ResourceManager',
            level: rmCount === 1 ? 'ok' : 'error',
            message:
              rmCount === 1
                ? 'ResourceManager correctement défini.'
                : 'Le mode standard exige exactement 1 ResourceManager.',
            route: '/app/services'
          });

          items.push({
            label: 'Hadoop Standard - NodeManagers',
            level: nmCount >= 1 ? 'ok' : 'error',
            message:
              nmCount >= 1
                ? `${nmCount} NodeManager(s) définis.`
                : 'Au moins 1 NodeManager est requis.',
            route: '/app/services'
          });
        }
      }

      if (platforms.sparkEnabled) {
        if (services.sparkMode === 'standalone') {
          const masterCount = services.assignments.filter(a => a.roles.includes('spark-master')).length;
          const workerCount = services.assignments.filter(a => a.roles.includes('spark-worker')).length;

          items.push({
            label: 'Spark Standalone - Master',
            level: masterCount === 1 ? 'ok' : 'error',
            message:
              masterCount === 1
                ? 'Spark Master correctement défini.'
                : 'Spark Standalone exige exactement 1 Spark Master.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark Standalone - Workers',
            level: workerCount >= 1 ? 'ok' : 'error',
            message:
              workerCount >= 1
                ? `${workerCount} Spark Worker(s) définis.`
                : 'Au moins 1 Spark Worker est requis.',
            route: '/app/services'
          });
        }

        if (services.sparkMode === 'yarn') {
          const rmCount = services.assignments.filter(a => a.roles.includes('resourcemanager')).length;
          const nmCount = services.assignments.filter(a => a.roles.includes('nodemanager')).length;
          const hadoopEnabled = platforms.hadoopEnabled;

          items.push({
            label: 'Spark on YARN - Hadoop requis',
            level: hadoopEnabled ? 'ok' : 'error',
            message:
              hadoopEnabled
                ? 'Hadoop activé pour supporter Spark on YARN.'
                : 'Spark on YARN nécessite Hadoop activé.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark on YARN - ResourceManager',
            level: rmCount >= 1 ? 'ok' : 'error',
            message:
              rmCount >= 1
                ? `${rmCount} ResourceManager défini(s).`
                : 'Au moins 1 ResourceManager est requis pour Spark on YARN.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark on YARN - NodeManagers',
            level: nmCount >= 1 ? 'ok' : 'error',
            message:
              nmCount >= 1
                ? `${nmCount} NodeManager(s) définis.`
                : 'Au moins 1 NodeManager est requis pour Spark on YARN.',
            route: '/app/services'
          });
        }

        if (services.sparkMode === 'ha') {
          const activeCount = services.assignments.filter(a => a.roles.includes('active-namenode')).length;
          const standbyCount = services.assignments.filter(a => a.roles.includes('standby-namenode')).length;
          const journalCount = services.assignments.filter(a => a.roles.includes('journalnode')).length;
          const rmCount = services.assignments.filter(a => a.roles.includes('resourcemanager')).length;
          const nmCount = services.assignments.filter(a => a.roles.includes('nodemanager')).length;

          items.push({
            label: 'Spark on Hadoop HA - mode Hadoop',
            level: services.hadoopMode === 'ha' ? 'ok' : 'error',
            message:
              services.hadoopMode === 'ha'
                ? 'Hadoop HA correctement activé.'
                : 'Spark sur Hadoop HA nécessite Hadoop en mode HA.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark on Hadoop HA - NameNodes',
            level: activeCount === 1 && standbyCount === 1 ? 'ok' : 'error',
            message:
              activeCount === 1 && standbyCount === 1
                ? 'Active et Standby NameNode définis.'
                : 'Spark sur Hadoop HA exige 1 Active NameNode et 1 Standby NameNode.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark on Hadoop HA - JournalNodes',
            level: journalCount >= 3 ? 'ok' : 'error',
            message:
              journalCount >= 3
                ? `${journalCount} JournalNode(s) définis.`
                : 'Au moins 3 JournalNodes sont requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark on Hadoop HA - ResourceManager',
            level: rmCount >= 1 ? 'ok' : 'error',
            message:
              rmCount >= 1
                ? `${rmCount} ResourceManager défini(s).`
                : 'Au moins 1 ResourceManager est requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Spark on Hadoop HA - NodeManagers',
            level: nmCount >= 1 ? 'ok' : 'error',
            message:
              nmCount >= 1
                ? `${nmCount} NodeManager(s) définis.`
                : 'Au moins 1 NodeManager est requis.',
            route: '/app/services'
          });
        }
      }

      if (platforms.kafkaEnabled) {
        if ((services.kafkaMode ?? 'combined') === 'combined') {
          const nodeCount = services.assignments.filter(a => a.roles.includes('kafka-node')).length;

          items.push({
            label: 'Kafka combiné - Nodes',
            level: nodeCount >= 1 ? 'ok' : 'error',
            message:
              nodeCount >= 1
                ? `${nodeCount} Kafka Node(s) définis.`
                : 'Au moins 1 Kafka Node est requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Kafka combiné - recommandation',
            level: nodeCount >= 3 ? 'ok' : 'warning',
            message:
              nodeCount >= 3
                ? '3 nœuds Kafka ou plus définis.'
                : '3 nœuds Kafka sont recommandés pour un quorum KRaft plus robuste.',
            route: '/app/services'
          });
        } else {
          const brokerCount = services.assignments.filter(a => a.roles.includes('kafka-broker')).length;
          const controllerCount = services.assignments.filter(a => a.roles.includes('kafka-controller')).length;

          items.push({
            label: 'Kafka séparé - Brokers',
            level: brokerCount >= 1 ? 'ok' : 'error',
            message:
              brokerCount >= 1
                ? `${brokerCount} Kafka Broker(s) définis.`
                : 'Au moins 1 Kafka Broker est requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Kafka séparé - Controllers',
            level: controllerCount >= 1 ? 'ok' : 'error',
            message:
              controllerCount >= 1
                ? `${controllerCount} Kafka Controller(s) définis.`
                : 'Au moins 1 Kafka Controller est requis.',
            route: '/app/services'
          });

          items.push({
            label: 'Kafka séparé - recommandation controllers',
            level: controllerCount >= 3 ? 'ok' : 'warning',
            message:
              controllerCount >= 3
                ? '3 controllers Kafka ou plus définis.'
                : '3 controllers Kafka sont recommandés pour un quorum KRaft plus robuste.',
            route: '/app/services'
          });
        }
      }
    }

    return items;
  });

  readonly validationItems = computed<ValidationItem[]>(() => {
    const backend = this.backendResponse();
    if (backend?.validationItems?.length) {
      return backend.validationItems;
    }
    return this.localValidationItems();
  });

  readonly errorCount = computed(() =>
    this.validationItems().filter(item => item.level === 'error').length
  );

  readonly warningCount = computed(() =>
    this.validationItems().filter(item => item.level === 'warning').length
  );

  readonly isReadyToDeploy = computed(() => {
    const backend = this.backendResponse();
    if (backend) {
      return backend.readyToDeploy && backend.ok;
    }
    return this.errorCount() === 0;
  });

  readonly globalStatus = computed<'ready' | 'warning' | 'blocked'>(() => {
    if (this.errorCount() > 0) return 'blocked';
    if (this.warningCount() > 0) return 'warning';
    return 'ready';
  });

  constructor(
    private sshSessionService: SshSessionService,
    private hostSessionService: HostSessionService,
    private infrastructureSessionService: InfrastructureSessionService,
    private servicesSessionService: ServicesSessionService,
    private validationService: ValidationService,
    private router: Router
  ) {}

  ngOnInit(): void {
    this.sshData.set(this.sshSessionService.load());
    this.hostData.set(this.hostSessionService.load());
    this.infraData.set(this.infrastructureSessionService.load());
    this.servicesData.set(this.servicesSessionService.load());
    this.runFinalValidation();
  }

  validationBadgeClass(level: ValidationLevel): string {
    if (level === 'ok') return 'ok';
    if (level === 'warning') return 'warning';
    return 'error';
  }

  statusLabel(): string {
    if (this.globalStatus() === 'ready') return 'Prêt pour le déploiement';
    if (this.globalStatus() === 'warning') return 'Prêt avec avertissements';
    return 'Déploiement bloqué';
  }

  statusClass(): string {
    return this.globalStatus();
  }

  servicesLabel(): string {
    if (!this.servicesData()) {
      return 'Non défini';
    }

    const labels = [
      this.platformsSummary().hadoopEnabled ? 'Hadoop' : '',
      this.platformsSummary().sparkEnabled ? 'Spark' : '',
      this.platformsSummary().kafkaEnabled ? 'Kafka' : ''
    ].filter(label => !!label);

    return labels.join(' + ') || 'Non défini';
  }

  goToDeployment(): void {
    if (!this.isReadyToDeploy()) {
      return;
    }

    this.router.navigate(['/app/deployment']);
  }

  retryValidation(): void {
    this.runFinalValidation();
  }

  private runFinalValidation(): void {
    const ssh = this.sshData();
    const host = this.hostData();
    const infra = this.infraData();
    const services = this.servicesData();

    if (!infra || !services) {
      return;
    }

    const payload = {
      ssh,
      host,
      infrastructure: infra,
      services
    };

    this.loading.set(true);
    this.backendErrors.set([]);
    this.backendWarnings.set([]);

    this.validationService
      .validate(payload)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: response => {
          this.backendResponse.set(response);
          this.backendErrors.set(response.errors || []);
          this.backendWarnings.set(response.warnings || []);
        },
        error: () => {
          this.backendResponse.set(null);
          this.backendErrors.set([
            'Impossible de joindre le backend de validation finale.'
          ]);
          this.backendWarnings.set([
            'La page utilise la validation locale en attendant.'
          ]);
        }
      });
  }

  private isHadoopRole(role: ServiceRole): role is HadoopServiceRole {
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

  private isKafkaRole(role: ServiceRole): role is KafkaServiceRole {
    return [
      'kafka-node',
      'kafka-broker',
      'kafka-controller'
    ].includes(role);
  }

  private formatRole(role: string): string {
    switch (role) {
      case 'namenode':
        return 'NameNode';
      case 'active-namenode':
        return 'Active NameNode';
      case 'standby-namenode':
        return 'Standby NameNode';
      case 'journalnode':
        return 'JournalNode';
      case 'datanode':
        return 'DataNode';
      case 'resourcemanager':
        return 'ResourceManager';
      case 'nodemanager':
        return 'NodeManager';
      case 'spark-master':
        return 'Spark Master';
      case 'spark-worker':
        return 'Spark Worker';
      case 'kafka-node':
        return 'Kafka Node';
      case 'kafka-broker':
        return 'Kafka Broker';
      case 'kafka-controller':
        return 'Kafka Controller';
      default:
        return role;
    }
  }
}